#!/usr/bin/env python3
"""CycloneDX SBOM of a PHP 5.6 binary zip, built by .github/workflows/php56-vc11.yml.

php-windows-builder writes the SBOM of the other branches; it does not build 5.6. This
script writes the same document: PHP itself and the libraries bundled in its sources
(the component list of php-windows-builder's config/sbom.json, as it stands for 7.1,
adapted to the 5.6 tree), plus what the official SBOM leaves out: the libraries this
build compiles (from the archives and commits pinned in the workflow, *_URL, *_SHA256,
*_REF and *_VERSION variables) and the official vc11 dependency pack the others come from.

Usage: sbom56.py ZIP SRC_DIR REPO SHA   (ARCH, TS and RELEASE_URL from the environment)
Writes ZIP.cdx.json.
"""

import hashlib
import json
import os
import re
import sys
import uuid
import zipfile
from datetime import datetime, timezone

# Libraries bundled in the PHP 5.6 sources. Version patterns as in php-windows-builder;
# no version: "snapshot-" and the start of the digest of the files, as the official SBOM.
BUNDLED = [
    ('Berkeley uuencode', 'ext/standard/uuencode.c', 'BSD-4-Clause-UC', 'berkeley-uuencode', None),
    # 1.2: the $2y$ prefix, not yet $2b$ (1.3, PHP 7)
    ('crypt_blowfish', 'ext/standard/crypt_blowfish.c', 'bcrypt-Solar-Designer', 'crypt_blowfish', '1.2'),
    ('FreeSec libcrypt', 'ext/standard/crypt_freesec.c', 'BSD-3-Clause', 'freesec-libcrypt', None),
    ('Henry Spencer regex', 'ext/ereg/regex', 'Spencer-94', 'henry-spencer-regex', None),
    ('libarchive tar format_octal', 'ext/phar/tar.c', 'BSD-2-Clause', 'libarchive-format-octal', None),
    ('libbcmath', 'ext/bcmath/libbcmath', 'LGPL-2.1-only', 'libbcmath',
     (['README', 'ChangeLog'], r'(?:bundled into PHP with version|version number now at)\s+(?P<v>[0-9]+(?:\.[0-9]+)+)')),
    ('libgd', 'ext/gd/libgd', 'GD', 'libgd', (['gd.h'], r'(?m)^#define GD_VERSION_STRING "(?P<v>[^"]+)"')),
    ('libmagic', 'ext/fileinfo/libmagic', 'BSD-2-Clause', 'libmagic',
     (['magic.h'], r'(?m)^#define MAGIC_VERSION\s+(?P<major>[0-9]+)(?P<minor>[0-9]{2})\b')),
    ('libmbfl', 'ext/mbstring/libmbfl', 'LGPL-2.1-only', 'libmbfl',
     (['mbfl/mbfilter.h'], r'(?s)#define MBFL_VERSION_MAJOR\s+(?P<major>[0-9]+).*?#define MBFL_VERSION_MINOR\s+'
                           r'(?P<minor>[0-9]+).*?#define MBFL_VERSION_TEENY\s+(?P<teeny>[0-9]+)')),
    ('libxmlrpc', 'ext/xmlrpc/libxmlrpc', 'BSD-3-Clause', 'xmlrpc-epi',
     (['xmlrpc.h'], r'#define XMLRPC_LIB_VERSION "(?P<v>[^"]+)"')),
    ('libzip', 'ext/zip/lib', 'BSD-3-Clause', 'libzip', (['zipconf.h'], r'(?m)^#define LIBZIP_VERSION "(?P<v>[^"]+)"')),
    ('libzip zip_dirent', 'ext/phar/zip.c', 'BSD-3-Clause', 'libzip-zip-dirent', None),
    ('MTRand', 'ext/standard/rand.c', 'BSD-3-Clause', 'mtrand', ([''], r'Richard J\. Wagner\s+v(?P<v>[0-9.]+)')),
    ('Oniguruma', 'ext/mbstring/oniguruma', 'BSD-2-Clause', 'oniguruma',
     (['oniguruma.h'], r'(?s)#define ONIGURUMA_VERSION_MAJOR\s+(?P<major>[0-9]+).*?#define ONIGURUMA_VERSION_MINOR\s+'
                       r'(?P<minor>[0-9]+).*?#define ONIGURUMA_VERSION_TEENY\s+(?P<teeny>[0-9]+)')),
    ('pcrelib', 'ext/pcre/pcrelib', 'BSD-3-Clause', 'pcre',
     (['pcre.h'], r'(?s)#define PCRE_MAJOR\s+(?P<major>[0-9]+).*?#define PCRE_MINOR\s+(?P<minor>[0-9]+)')),
    ('SQLite', 'ext/sqlite3/libsqlite', 'blessing', 'sqlite', (['sqlite3.h'], r'(?m)^#define SQLITE_VERSION\s+"(?P<v>[^"]+)"')),
    ('snprintf', 'main/snprintf.c', 'ISC AND Apache-1.0', 'snprintf', None),
    ('strlcat', 'main/strlcat.c', 'BSD-3-Clause', 'strlcat', None),
    ('strlcpy', 'main/strlcpy.c', 'BSD-3-Clause', 'strlcpy', None),
    ('strnatcmp', 'ext/standard/strnatcmp.c', 'Zlib', 'strnatcmp', None),
    ('Tcl scanf implementation', 'ext/standard/scanf.c', 'TCL', 'tcl-scanf',
     ([''], r'Original code is from TCL(?P<v>[0-9.]+[0-9])')),
    ('timelib', 'ext/date/lib', 'MIT', 'timelib', (['timelib.h'], r'(?m)^#define TIMELIB_ASCII_VERSION "(?P<v>[^"]+)"')),
]

# Libraries this build compiles, from the variables of the workflow
BUILT = [
    # name, variable prefix, version pattern in the URL (None: *_VERSION), license, CPE vendor:product
    ('OpenSSL', 'OPENSSL', r'openssl-(?P<v>[0-9][0-9a-z.]+)\.tar\.gz$', 'OpenSSL', 'openssl:openssl'),
    ('zlib', 'ZLIB', r'zlib-(?P<v>[0-9.]+)\.tar\.gz$', 'Zlib', 'zlib:zlib'),
    ('libssh2', 'LIBSSH2', r'libssh2-(?P<v>[0-9.]+)\.tar\.gz$', 'BSD-3-Clause', 'libssh2:libssh2'),
    ('curl', 'CURL', r'curl-(?P<v>[0-9.]+)\.tar\.gz$', 'curl', 'haxx:libcurl'),
    ('libpq', 'POSTGRESQL', r'postgresql-(?P<v>[0-9.]+)\.tar\.gz$', 'PostgreSQL', 'postgresql:postgresql'),
    ('OpenLDAP', 'OPENLDAP', None, 'OLDAP-2.8', 'openldap:openldap'),
    ('net-snmp', 'NETSNMP', None, 'Net-SNMP', 'net-snmp:net-snmp'),
]
# DLLs of the zip that come from these builds, not from the dependency pack
BUILT_DLLS = re.compile(r'^(libcrypto-1_1.*|libssl-1_1.*|libssh2|libpq)\.dll$', re.I)


def digest_path(path):
    """SHA-256 of a file, or of the sorted list of the files of a directory with their digests."""
    if os.path.isfile(path):
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    lines = []
    for root, _, files in os.walk(path):
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, path).replace(os.sep, '/')
            lines.append(f'{rel}\0{digest_path(full)}\n')
    return hashlib.sha256(''.join(sorted(lines)).encode()).hexdigest()


def license_entry(spdx):
    return [{'expression': spdx}] if ' ' in spdx else [{'license': {'id': spdx}}]


def bundled_components(src, level):
    for name, path, spdx, purl_name, source in BUNDLED:
        full = os.path.join(src, path)
        if not os.path.exists(full):
            sys.exit(f'{name}: {path} not found in the sources')
        digest = digest_path(full)
        if source is None:
            version = 'snapshot-' + digest[:12]
            purl = f'pkg:generic/{purl_name}'
        else:
            if isinstance(source, str):
                version = source
            else:
                files, pattern = source
                match = None
                for f in files:
                    p = os.path.join(full, f) if f else full
                    if os.path.isfile(p):
                        with open(p, encoding='latin-1') as h:
                            match = re.search(pattern, h.read())
                        if match:
                            break
                if not match:
                    sys.exit(f'{name}: no version found in {path}')
                groups = match.groupdict()
                version = groups['v'] if 'v' in groups else '.'.join(
                    str(int(groups[g])) for g in ('major', 'minor', 'teeny') if g in groups)
            purl = f'pkg:generic/{purl_name}@{version}'
        yield {
            'type': 'library', 'bom-ref': purl, 'name': name, 'version': version, 'purl': purl,
            'licenses': license_entry(spdx),
            'hashes': [{'alg': 'SHA-256', 'content': digest}],
            'properties': [{'name': 'php:component-origin', 'value': 'bundled'},
                           {'name': 'php:source-artifact', 'value': f'php-{level} source tree'},
                           {'name': 'php:component-path', 'value': path}],
        }


def built_components():
    for name, prefix, pattern, spdx, cpe in BUILT:
        if pattern:
            url, sha = os.environ[prefix + '_URL'], os.environ[prefix + '_SHA256']
            match = re.search(pattern, url)
            if not match:
                sys.exit(f'{name}: no version in {url}')
            version = match['v']
            # The digest of the source archive, not of a binary: on the reference only
            source = {'type': 'distribution', 'url': url, 'hashes': [{'alg': 'SHA-256', 'content': sha}]}
        else:
            # winlibs repositories (the PHP team's recipes), at a pinned commit
            version, repo, ref = (os.environ[prefix + k] for k in ('_VERSION', '_REPO', '_REF'))
            source = {'type': 'vcs', 'url': f'https://github.com/{repo}', 'comment': f'commit {ref}'}
        purl = f'pkg:generic/{name.lower()}@{version}'
        yield {
            'type': 'library', 'bom-ref': purl, 'name': name, 'version': version, 'purl': purl,
            'cpe': f'cpe:2.3:a:{cpe}:{version}:*:*:*:*:*:*:*',
            'licenses': license_entry(spdx),
            'externalReferences': [source],
            'properties': [{'name': 'php:component-origin', 'value': 'built from source with Visual C++ 2012'}],
        }


def pack_component(zip_path):
    url, sha = os.environ['PHP_DEPS_URL'], os.environ['PHP_DEPS_SHA256']
    name = url.rsplit('/', 1)[-1]
    with zipfile.ZipFile(zip_path) as z:
        dlls = sorted(n for n in z.namelist() if '/' not in n and n.lower().endswith('.dll')
                      and not n.lower().startswith('php') and not BUILT_DLLS.match(n))
    purl = f'pkg:generic/{name.removesuffix(".7z")}'
    return {
        'type': 'library', 'bom-ref': purl, 'name': 'PHP 5.6 vc11 dependency pack', 'version': name.removesuffix('.7z'),
        'purl': purl,
        'description': 'Official dependency pack of the PHP 5.6 Windows builds (downloads.php.net), for the '
                       'libraries this build does not compile. DLLs of the zip from it: ' + ', '.join(dlls),
        'hashes': [{'alg': 'SHA-256', 'content': sha}],
        'externalReferences': [{'type': 'distribution', 'url': url, 'hashes': [{'alg': 'SHA-256', 'content': sha}]}],
        'properties': [{'name': 'php:component-origin', 'value': 'dependency pack'}],
    }


def main():
    zip_path, src, repo, sha = sys.argv[1:5]
    arch, ts, release_url = os.environ['ARCH'], os.environ['TS'], os.environ['RELEASE_URL']
    zip_name = os.path.basename(zip_path)
    level = re.match(r'php-([0-9.]+(?:-pl[0-9]+)?)-', zip_name)[1]
    with open(zip_path, 'rb') as f:
        zip_digest = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(src, 'LICENSE'), encoding='latin-1') as f:
        license_text = f.read()
    if 'The PHP License, version 3.01' not in license_text:
        sys.exit('Could not determine the PHP source license')
    copyright_line = re.search(r'Copyright \(c\) [^\n]+', license_text)[0].strip()

    php_ref = f'pkg:generic/php@{level}'
    download = f'{release_url}/{zip_name}'
    components = list(bundled_components(src, level)) + list(built_components()) + [pack_component(zip_path)]
    bom = {
        'bomFormat': 'CycloneDX',
        'specVersion': '1.6',
        'serialNumber': f'urn:uuid:{uuid.uuid4()}',
        'version': 1,
        'metadata': {
            'timestamp': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'tools': {'components': [{'type': 'application', 'name': 'php-eol-security sbom56.py'}]},
            'component': {
                'type': 'application', 'bom-ref': php_ref, 'name': 'php', 'version': level, 'purl': php_ref,
                'cpe': f'cpe:2.3:a:php:php:{level}:*:*:*:*:*:*:*',
                'supplier': {'name': 'PHP Group'},
                'licenses': [{'license': {'id': 'PHP-3.01'}}],
                'properties': [
                    {'name': 'php:artifact-file-name', 'value': zip_name},
                    {'name': 'php:artifact-download-location', 'value': download},
                    {'name': 'php:artifact-architecture', 'value': arch},
                    {'name': 'php:artifact-thread-safety', 'value': ts},
                    {'name': 'php:artifact-compiler', 'value': 'VC11'},
                    {'name': 'php:source-repository', 'value': f'https://github.com/{repo}'},
                    {'name': 'php:source-commit', 'value': sha},
                ],
                'copyright': copyright_line,
                'hashes': [{'alg': 'SHA-256', 'content': zip_digest}],
                'externalReferences': [
                    {'type': 'distribution', 'url': download},
                    {'type': 'vcs', 'url': f'https://github.com/{repo}', 'comment': f'commit {sha}'},
                ],
            },
        },
        'components': components,
        'dependencies': [{'ref': php_ref, 'dependsOn': [c['bom-ref'] for c in components]}],
    }
    out = zip_path + '.cdx.json'
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(bom, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print(f'{out}: {len(components)} components')
    for c in components:
        print(f"  {c['name']} {c['version']}")


if __name__ == '__main__':
    main()
