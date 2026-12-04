# php-eol-security

Unofficial Windows builds of end-of-life PHP (5.6, 7.2, 7.3, 7.4, 8.0, 8.1), built from Remi
Collet's backport branches (remicollet/php-src-security) with the official php-windows-builder,
5.6 aside (below). Every commit of those branches is verified against php/php-src before each
build. Nothing is built from the fork (Jamalofski/php-src-security), which only carries pull
requests to Remi, not even while one waits: fixes missing from his branches are his and Ondřej
Surý's to port.

## Git, CI and delivery

- Trunk-based: commit on `main`, no pull request unless asked. A session branch is deleted
  once merged.
- A go on a change means commit, merge on `main` and push, in one step. Without a go:
  commit, then ask for the go in one question.
- A release is a separate, explicit go: run the Build workflow with `release=true`.
- Builds run only through `workflow_dispatch`; nothing runs on push.

## A new patch level

1. The weekly watch (`watch-upstream.yml`) opens an `upstream-watch` issue when Remi's
   branches, the official `PHP-x.y` branches or the php-src advisories move.
2. Pin the new commits in `versions.json` (`php_src_sha`, `patch_level`, `upstream_refs`).
3. Run `GITHUB_TOKEN=$(gh auth token) python .github/scripts/verify_backports.py <branch>`
   locally. Review every commit it reports and record the review in
   `verification/reviews.json`; rerun until it passes, and commit the reports.
4. Update `PATCHES.md` (fixes from the NEWS of the branch, with their commits) and the table
   of `README.md`. Release notes, `PATCHES.md` and the README say what a patch level
   contains, never the fixes it lacks (Jamal, 2026-12-04).
5. Run a validation build (`release=false`), then the release on Jamal's go. Check each
   release: assets against `SHA256SUMS`, one attestation per zip, one CycloneDX SBOM per
   binary zip, no debug or test pack.

7.3 and 7.2 take the vc15 packages of 7.4 for the libraries listed in `deps_overrides`
(versions.json): their own dependency series stopped in 2020-2021. The build checks the
library versions the binaries load.

## PHP 5.6

- php-windows-builder starts at 7.1: `.github/workflows/php56-vc11.yml` (reusable, called by
  `build.yml` and by `php56-trial.yml`) installs Visual C++ 2012 (VC11) from Microsoft's ISOs,
  as the official 5.6 releases, with the 5.x PHP SDK and the vc11 dependency pack. OpenSSL
  1.1.1w, zlib, libssh2, curl, libpq, OpenLDAP and net-snmp are rebuilt with VC11 (the pack is
  tied to OpenSSL 1.0). Every archive is pinned by SHA-256, nothing is cached.
- The zips come from `nmake snap` (official layout, `extras\ssl\openssl.cnf`, `extras\mibs`),
  are checked (version, compiler, loaded library versions, imports) and get their SBOM from
  `.github/scripts/sbom56.py`.
- Source: Remi's `PHP-5.6-security-backports-openssl11`, with our fixes of
  remicollet/php-src-security#47 and #48. Remi backports only critical or important fixes to
  5.6: five fixes of 7.2 are not in it (GHSA-9f67-6fw4-hpfp, GHSA-m8rr-4c36-8gq4,
  GHSA-v8xr-gpvj-cx9g, GHSA-pcmh-g36c-qc44, CVE-2026-9672), and we do not port them (Jamal,
  2026-12-04).
- A build takes about 25 minutes per variant: try one variant with `php56-trial.yml`
  (`package: true`) before a full build.

Published binaries must keep their provenance attestations, checksums, SBOM and immutable
releases; actions stay pinned by commit SHA.
