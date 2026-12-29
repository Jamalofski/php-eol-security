# php-eol-security — unofficial security builds of end-of-life PHP

Once a PHP branch reaches end of life, the PHP team stops publishing releases and
Windows binaries for it, even when a fix exists. This repository builds Windows
binaries of end-of-life branches with the security fixes listed in
[PATCHES.md](PATCHES.md).

**These are not official PHP Group binaries.**

## Versions

`<last official release>-pl<N>`, for example `8.1.34-pl1`, `8.1.34-pl2`…,
named "PHP 8.1.34 Patch Level 1", "Patch Level 2"…

- `pl` (patch level) is understood by `version_compare()` and Composer:
  `8.1.34 < 8.1.34-pl1 < 8.1.34-pl2 < 8.1.35`.
- Each patch level includes the fixes of the previous ones.
- Release tags are `php-<version>`; zips keep the official naming
  (`php-8.1.34-pl1-Win32-vs16-x64.zip`, `php-8.1.34-pl1-nts-Win32-vs16-x64.zip`…).
- Which zip: Thread Safe (`php-<version>-Win32-…`) for Apache with mod_php, as only it
  contains the Apache module; NTS (`php-<version>-nts-Win32-…`) for IIS, nginx or the
  command line. Take x64 or x86 to match your server. The devel packs are only for
  building extensions.

Current patch levels. Each one carries the php-src security fixes backported since the
end of life of the branch by Remi Collet and Ondřej Surý, listed in
[PATCHES.md](PATCHES.md). Binaries are attached to the
[releases](https://github.com/Jamalofski/php-eol-security/releases).

| Branch | Version | Toolchain |
|---|---|---|
| 8.1 | **PHP 8.1.34 Patch Level 4** (`8.1.34-pl4`) | `vs16` (MSVC v142, Visual C++ 2019) |
| 8.0 | **PHP 8.0.30 Patch Level 4** (`8.0.30-pl4`) | `vs16` (MSVC v142, Visual C++ 2019) |
| 7.4 | **PHP 7.4.33 Patch Level 4** (`7.4.33-pl4`) | `vc15` (MSVC v141, Visual C++ 2017) |
| 7.3 | **PHP 7.3.33 Patch Level 2** (`7.3.33-pl2`) | `VC15` (MSVC v141, Visual C++ 2017) |
| 7.2 | **PHP 7.2.34 Patch Level 2** (`7.2.34-pl2`) | `VC15` (MSVC v141, Visual C++ 2017) |
| 5.6 | **PHP 5.6.40 Patch Level 1** (`5.6.40-pl1`) | `VC11` (MSVC v110, Visual C++ 2012) |

PHP 5.6 needs the
[Visual C++ 2012 Update 4 redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist#visual-studio-2012-vc-110-update-4-no-longer-supported)
(`msvcr110.dll`), as the official 5.6 builds, and `OPENSSL_CONF` set to the
`extras\ssl\openssl.cnf` of the zip, or `openssl_pkey_new()` and `openssl_csr_new()` fail.

## Known issues

- The thread-safe (TS) builds of 8.0, 7.4, 7.3, 7.2 and 5.6 can crash at startup when
  `phar.cache_list` is set
  ([remicollet/php-src-security#53](https://github.com/remicollet/php-src-security/issues/53)).
  It comes from the GHSA-68fq-fh7h-f8gr backport, in 8.0.30-pl3, 7.4.33-pl3, 7.3.33-pl1,
  7.2.34-pl1, 5.6.40-pl1 and later: it looks for a `.pubkey` file through a stat cache that
  these versions only initialize with the first request. Until the next patch levels, leave
  `phar.cache_list` empty (the default) or use the non-thread-safe (NTS) builds. 8.1 is not
  affected.
- A `SoapClient` of 5.6.40-pl1 crashes
  ([php/php-src#25628](https://github.com/php/php-src/issues/25628)) when loading a WSDL
  that imports a schema with a DOCTYPE, such as the W3C XMLDSIG schema. It comes from the
  GHSA-4646-p932-gw34 fix, as in the official releases of 2026-11-19 and the previous
  patch levels of the other branches; php-src fixed it on 2026-11-30
  ([php/php-src@7d0baa8](https://github.com/php/php-src/commit/7d0baa8ae035620eee1b1f6187b3668cbfa3ac62)).
  The fix is in 8.1.34-pl4, 8.0.30-pl4, 7.4.33-pl4, 7.3.33-pl2 and 7.2.34-pl2, and will be
  in the next 5.6 patch level once Remi Collet's branch has it.

## How it is built

| | |
|---|---|
| Sources | the last official release of the branch plus the php-src security fixes backported since by Remi Collet and Ondřej Surý in [remicollet/php-src-security](https://github.com/remicollet/php-src-security) and checked commit by commit against php-src (see below); pinned per branch in [versions.json](versions.json). The only change made here is the version string, and for 5.6 the packaging commands of `win32\build\Makefile` |
| Build Provider | `Jamal TANTAOUI (unofficial EOL security build) - https://github.com/Jamalofski/php-eol-security` (8.0 and later; PHP 7 and 5.6 have no such entry) |
| Toolchain | the one of the official builds of the branch (table above), on `windows-2022` |
| Build scripts | the official [php/php-windows-builder](https://github.com/php/php-windows-builder) (pinned commit): same configure flags and PGO as the official releases of the branch; for PHP 7, the workflow adds back OCI8 and PDO_OCI, which the PHP 7 releases shipped and the builder no longer enables. The builder starts at 7.1: PHP 5.6 is built by [`php56-vc11.yml`](.github/workflows/php56-vc11.yml) as its official releases were, with Visual C++ 2012 installed from Microsoft's images, the PHP 5.x SDK and `nmake snap` |
| Oracle SDK | OCI8 and PDO_OCI are built against the current Oracle Instant Client SDK, as the official builder does; for 5.6, against SDKs pinned by SHA-256 (23.26 for x64, 21.23 for x86, Oracle's last 32-bit client) |
| Dependencies | official packages from downloads.php.net for the branch. The package series of 7.3 and 7.2 stopped in 2020-2021 (OpenSSL 1.1.1l and 1.1.1g, curl 7.70.0 and 7.67.0, zlib 1.2.11): their builds take the newer vc15 packages of 7.4 for OpenSSL (1.1.1s, the last vc15 build published), curl, nghttp2, libssh2, libxml2 and zlib (`deps_overrides` in [versions.json](versions.json)), and the build checks the versions the binaries load. 5.6 takes the vc11 package of its official builds, tied to OpenSSL 1.0: OpenSSL 1.1.1w, zlib and the libraries that use OpenSSL (curl, libssh2, libpq, OpenLDAP, net-snmp) are rebuilt with Visual C++ 2012 from sources pinned by SHA-256, and the build checks the versions the binaries load |
| SBOM | each binary zip comes with its CycloneDX SBOM (`.cdx.json`), produced by the official builder, for 5.6 by [`sbom56.py`](.github/scripts/sbom56.py) |
| Variants | x64 / x86, TS / NTS |

ABI and CRT are those of the official builds of the branch: existing extension
DLLs load as before.

Everything is in [`.github/workflows/build.yml`](.github/workflows/build.yml), and
[`php56-vc11.yml`](.github/workflows/php56-vc11.yml) for 5.6. Each
release links the run that produced it; GitHub keeps run logs for 90 days.

## Verification of the sources

Before every build, [`verify_backports.py`](.github/scripts/verify_backports.py) checks
that the pinned sources are the official release plus official php-src commits, and the
build stops otherwise:

- the base commit must have the tree of the official release tag;
- every later commit is compared, with `git patch-id`, to the php/php-src commit it was
  taken from (its "cherry picked from commit" line, or the same author and subject). That
  commit must be on a branch or tag of php/php-src: GitHub also serves the commits of its
  forks under php/php-src, so a line naming a commit of another backport branch is
  followed to the official one;
- a commit passes when it is identical to it; when it differs only in files that are not
  part of the binaries (NEWS, tests); or when it adds and removes the same lines in the
  same functions, the older code around the change being the only difference;
- any other commit, adapted to the older branch or without an official counterpart, needs
  a review recorded in [`verification/reviews.json`](verification/reviews.json).

The reports in [`verification/`](verification/) list every commit with its official
counterpart and result, and show what each reviewed commit changes.

## Verify

```
php -v                                # PHP 8.1.34-pl4 ...
php -i | findstr "Build Provider"     # Jamal TANTAOUI (unofficial EOL security build) ... (8.0+)
```

Check the zips against `SHA256SUMS` attached to the release. Each zip also has a
signed build provenance attestation, which ties it to the workflow run and the
commit that built it:

```
gh attestation verify php-8.1.34-pl4-nts-Win32-vs16-x64.zip --repo Jamalofski/php-eol-security
```

## Upstream watch

Every Monday, [`watch-upstream.yml`](.github/workflows/watch-upstream.yml) opens an
issue labelled `upstream-watch` when:

- the backport branch a patch level is built from gets new commits;
- the official `PHP-x.y` branch, or an official `PHP-x.y-*` fix branch, gets new commits,
  or a new fix branch appears;
- Remi's other PHP 5.6 branch, `PHP-5.6-security-backports` (OpenSSL 1.0 API), gets
  new commits;
- php-src publishes new security advisories.

## Limits

- Only the fixes listed in [PATCHES.md](PATCHES.md). Bundled libraries stay at the
  versions of the branch (OpenSSL 1.1.1, itself end-of-life, among others), apart from
  those rebuilt for 5.6.
- No build of PHP 7.1, 7.0 or 5.5 and older.
- Migrating to a supported PHP version remains the real fix.
- Provided as is, without warranty.

## License

This product includes PHP software, freely available from
<http://www.php.net/software/>. PHP is distributed under the PHP License,
version 3.01. Each zip ships it as `license.txt`, with the licenses of the code PHP
bundles in `readme-redist-bins.txt`, as the official zips do.

This repository's own scripts, workflows and documents are under the
[MIT license](LICENSE); the builds stay under the PHP License and the licenses of the
code they bundle.
