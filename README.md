# ONLYOFFICE Docs — Installation Tests

Automated installation testing of ONLYOFFICE Docs packages via GitHub Actions.

📊 **[Test Results Dashboard](https://d2a3vv866b8brc.cloudfront.net/)** — detailed results for all dev builds

## Weekly schedule

Everything is scheduled on **Wednesday**. Jobs = GitHub-hosted runners the slot occupies at once
(matrix entries), so the peak is 18 at 11:00 UTC.

| UTC | UTC+3 | Workflow | Jobs |
|-----|--------|----------|------|
| 11:00 | 14:00 Wed | dev-DEB | 2 |
| 11:00 | 14:00 Wed | dev-RPM | 2 |
| 11:00 | 14:00 Wed | dev-OS | 14 |
| 13:00 | 16:00 Wed | dev-Docker-DEB | 2 |
| 13:00 | 16:00 Wed | dev-SRV-storage | 1 |
| 13:00 | 16:00 Wed | dev-SRV-dependances | 1 |
| 13:00 | 16:00 Wed | dev-TLS-dependencies | 1 |
| 13:00 | 16:00 Wed | dev-SRV-features | 1 |
| 13:00 | 16:00 Wed | dev-Docker-variables | 5 |
| 14:00 | 17:00 Wed | dev-DB-check | 11 |
| 15:00 | 18:00 Wed | dev-APPS-install | 20 |

Concurrency limit for GitHub-hosted Linux runners is per account plan — 20 on Free, 40 on Pro,
60 on Team, 500 on Enterprise. Jobs over the limit are queued, not dropped. The 11:00 slot uses
18 of them, and its runs are long enough to still be busy at 13:00 (18 + 11 = 29), so on the Free
plan part of the 13:00 slot waits in the queue.

## Develop **<!-- onlyoffice-version-start -->v10.0.5-55<!-- onlyoffice-version-end -->**

Pre-release builds from S3 dev repo.

### Package installation (18 runners at the same time)
- Install from **helpcenter guide** and run all tests (Scheduled every Wednesday at 14:00 UTC+3)

| Test | x64/arm64 |
|------|-----------|
| dev-DEB (Ubuntu 24.04) | [![dev-DEB-x64-arm64](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-DEB-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-DEB-x64-arm64.yml) |
| dev-RPM (CentOS 9) | [![dev-RPM-x64-arm64](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-RPM-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-RPM-x64-arm64.yml) |
| dev-OS (Ubuntu 26.04, Debian 12/13, CentOS 10, RHEL 8/9/10) | [![dev-OS](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-OS-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-OS-x64-arm64.yml) |


### Docker installation (7 runners at the same time)
- Install dev Docker image and run all tests; check the image environment variables (Scheduled every Wednesday at 16:00 UTC+3)

| Test | x64/arm64 |
|------|-----------|
| dev-Docker-DEB (Ubuntu 24.04) | [![dev-Docker-DEB](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-Docker-DEB-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-Docker-DEB-x64-arm64.yml) |
| dev-Docker-variables (environment variables, x64) | [![dev-Docker-variables](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-Docker-variables.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-Docker-variables.yml) |


### Server checks (4 runners at the same time)
- dev Docker image with server tests (Scheduled every Wednesday at 16:00 UTC+3)

| Test | Status |
|------|--------|
| dev-SRV-storage (S3, MinIO, Azure) | [![dev-SRV-storage](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-SRV-storage.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-SRV-storage.yml) |
| dev-SRV-dependances (Virtual Path, ActiveMQ, Redis) | [![dev-SRV-dependances](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-SRV-dependances.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-SRV-dependances.yml) |
| dev-TLS-dependencies | [![dev-TLS-dependencies](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-TLS-dependencies.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-TLS-dependencies.yml) |
| dev-SRV-features (Service Worker) | [![dev-SRV-features](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-SRV-features.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-SRV-features.yml) |


### Backend tests (11 runners at the same time)
- dev Docker images with differnet DB's (Scheduled every Wednesday at 17:00 UTC+3)

| Test | Status |
|------|--------|
| dev-DB-check (MySQL, PostgreSQL, MSSQL, Oracle, Dameng, MariaDB) | [![dev-DB-check](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-DB-check.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-DB-check.yml) |


### ONLYOFFICE Apps install (up to 20 runners, Wednesday 18:00 UTC+3)
- Install dev Docs, check the `/welcome` "Install apps" modal, install ONLYOFFICE Apps (4testing) on top of it and open a document from Apps in this Docs. Scheduled every Wednesday at 18:00 UTC+3 (all cases); can also be triggered manually via `workflow_dispatch` (`cases`: `all` or case numbers, e.g. `1,7`). Each job terminates its EC2 instance (with its disk) and deletes its DNS record at the end; `cleanup=true` removes what cancelled runs left behind.

| Test | Status |
|------|--------|
| dev-APPS-install | [![dev-APPS-install](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-APPS-install.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-APPS-install.yml) |
| dev-APPS-published-install | [![dev-APPS-published-install](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-APPS-published-install.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/dev-APPS-published-install.yml) |

`dev-APPS-published-install` (manual only, no schedule) — the same 20 cases and checks as `release-APPS-install`, but Docs is the **dev** build (as in `dev-APPS-install`: dev packages from S3 / `4testing-` images, OneClickInstall-Docs from `ONLYOFFICE_ONECLICK_BRANCH`) and Apps is the **published** one: the command from the `/welcome` pop-up as it stands, no `-gb` branch, no 4testing repos. Docs and Apps are not always released together; this shows what a user gets who puts the published Apps on a new Docs. Results go to the dev dashboard, section «Apps install (published Apps on dev Docs)» (`results/dev-published-apps-<case>.json`). Restoring Docs on uninstall is a soft check (⚠️), as in release.

Cases 1–12: within each method every architecture gets all three Docs ports; CE is kept to a few cases (3, 10, 15), the rest are DE/EE. Ports 8888 and 7070 stand in for "any custom port": package install of Apps moves Docs from 80 and 8888 to 8083 and leaves 8083 and 7070 alone (8080 is among the ports Apps needs itself).

| # | Method | OS | Arch | Docs edition | Docs port | Docs HTTPS |
|---|--------|----|------|--------------|-----------|------------|
| 1 | package | Ubuntu 24.04 | x64 | EE | 80 | — |
| 2 | package | Debian 13 | x64 | DE | 8083 | — |
| 3 | package | RHEL 9 | x64 | CE | 8888 | — |
| 4 | package | Ubuntu 26.04 | arm64 | DE | 80 | — |
| 5 | package | CentOS 10 | arm64 | DE | 8083 | — |
| 6 | package | RHEL 10 | arm64 | EE | 7070 | — |
| 7 | docker | CentOS 9 | x64 | EE | 8083 | — |
| 8 | docker | Debian 12 | x64 | DE | 8888 | — |
| 9 | docker | RHEL 10 | x64 | EE | 80 | — |
| 10 | docker | Ubuntu 26.04 | arm64 | CE | 8083 | — |
| 11 | docker | RHEL 9 | arm64 | EE | 80 | — |
| 12 | docker | Ubuntu 24.04 | arm64 | DE | 8888 | — |
| 13 | package | RHEL 9 | arm64 | EE | 80 + 443 | self-signed |
| 14 | package | Debian 13 | x64 | DE | 80 + 443 | wildcard `*.div.qa-onlyoffice.net` |
| 15 | docker | Debian 12 | x64 | CE | 80 + 443 | wildcard `*.div.qa-onlyoffice.net` |
| 16 | docker | Ubuntu 24.04 | arm64 | DE | 80 + 443 | Let's Encrypt |
| 17 | package | RHEL 10 | x64 | DE | 80 + 443 | Let's Encrypt |
| 18 | docker | Debian 13 | arm64 | EE | 80 + 443 | self-signed |
| 19 | package | Debian 12 | arm64 | EE | 7070 | — (DE license added to Docs before Apps) |
| 20 | package | CentOS 9 | x64 | CE | 8888 | — (Docs installed by hand per the helpcenter manual, SELinux enforcing; in release the package comes from the public repo) |

Wildcard cases (14, 15) run `apps-ssl-setup -f <domain>` after the installer; in Docker the step first waits until the `onlyoffice-apps` container is healthy, because recreating it during the first-start DB migration breaks Apps for good (`Table 'account_links' already exists`, restart loop, no published ports).

Cases 13–18: Docs already serves HTTPS on 443 for `div-apps-<case>-<run>.qa-onlyoffice.net` (`.div.qa-onlyoffice.net` for the wildcard cases; an A record created in Route53 for the run) and Apps must take the certificate over: Apps serves 443 with the same certificate, redirects HTTP to HTTPS and moves Docs to plain HTTP behind itself. The Let's Encrypt cases also check that renewal is handed over to Apps.

Case 19: the Apps DE license (`APPS_LICENSE_DE`) is put into Docs right after its install; Apps EE is then installed on top and its wizard must not ask for a license (`LICENSE_REQUIRED=false`).

If Docs does not answer `/healthcheck` after install (10 min), the `Wait for Docs healthcheck` step prints diagnostics from the instance in a log group: listening ports, local healthcheck, nginx status/log, DS services, SELinux AVC and `http_port_t`, firewall.


## Release

Official public repos. Triggered manually via `workflow_dispatch`.

DEB/RPM/Docker-DEB run the same checks as the dev workflows (no upgrade cycle): healthcheck, version (`check-ds-version.sh` with `ONLYOFFICE_RELEASE_VERSION` = `X.Y.Z` — the build is taken from the package, info.json must match it), DS services, Node.js in DS binaries (`check-ds-node.sh`, must equal `ONLYOFFICE_NODEJS_VERSION`), the full puppeteer `--suite daily` (API + WOPI; `report.html` is uploaded as an artifact `puppeteer-release-<deb|rpm|docker-deb>-<arch>-<edition>`), DS log errors (info only). Docker-DEB also checks the Docker Hub tags (`latest`, `X.Y`, `X.Y.Z`, `X.Y.Z.BUILD` point to one image).

### Package installation

| Test | x64/arm64 |
|------|-----------|
| release-DEB (Ubuntu 24.04) | [![release-DEB](https://github.com/igwyd/Instalation-tests/actions/workflows/release-DEB-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/release-DEB-x64-arm64.yml) |
| release-RPM (CentOS 9) | [![release-RPM](https://github.com/igwyd/Instalation-tests/actions/workflows/release-RPM-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/release-RPM-x64-arm64.yml) |

### Docker

| Test | x64/arm64 |
|------|-----------|
| release-Docker-DEB | [![release-Docker-DEB](https://github.com/igwyd/Instalation-tests/actions/workflows/release-Docker-DEB-x64-arm64.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/release-Docker-DEB-x64-arm64.yml) |

### ONLYOFFICE Apps install (up to 20 runners, manual)
- The release flow as a user does it: Docs from the published per-edition script (`docs-enterprise-install.sh`, `docs-developer-install.sh`, `docs-install.sh` for CE; official release packages / images, `--docsport`), then the command from the `/welcome` "Install apps" pop-up is run as written — no test branch, no 4testing repos or images. Checks are the same as in dev-APPS-install, including the HTTPS takeover (Route53 records `rapps-<case>-<run>`, same certificates), and results go to the release dashboard. Cases 1–20 are the same as in the dev table above, except for the package uninstall: it fails the job only when Apps is not removed properly (exit code, packages, OpenResty, nginx, JWT); Docs not put back as it was (original port, `ds.conf` byte for byte, certificate on 443) is a ⚠️ on the dashboard, because restoring Docs is a feature of Apps 4.1.0 and the published 4.0.2 does not have it. Special cases: case 19 — a DE license put into Docs before Apps — is expected to fail on Debian arm64 until Apps supports it, and stays for the future; case 20 — Docs is installed by hand per the helpcenter manual from the public onlyoffice-repo, SELinux must stay enforcing and Apps must label the moved Docs port `http_port_t`, bug 84646). The CE release may lag behind DE/EE (by decision): for CE the smoke checks that Apps talks to the CE version actually installed, and the dashboard column «Docs installed» shows the installed version — green when it is `ONLYOFFICE_RELEASE_VERSION`, yellow for a lagging CE, red for DE/EE with another version (dev shows the version too, against `VERSION.BUILD`). The column «Apps install» shows the installed Apps version next to the installer result (dev and release, step `Record Apps version`): packages — version of the `onlyoffice-apps*` packages, docker — tag of the Apps image. «Apps install» is one column for the whole install: ✅ only when the installer exited with 0, Apps is really on the server (`onlyoffice-apps*` packages / the Apps image; a published installer may exit 0 without installing anything, e.g. on arm64) and its API `/api/2.0/settings` answers; the old separate «Apps up» column is gone, each part is in the cell tooltip. «Docs alive» shows the Docs version after Apps with the same colors as «Docs installed» (green — tested version, yellow — lagging CE, red — other version of DE/EE; ❌ — Docs does not answer). It also covers the former «Same Docs» column: Apps must have adopted the same Docs (JWT secret unchanged, for docker the same image), otherwise the cell is red. Hovering a column header shows a table «Check · What is verified» for that column; the cell popups of «Apps install», «Docs alive» and «Edition» are tables too (expected · actual · result). The «Edition» popup (check · expected · actual · result: packageType of Docs before/after Apps, the Apps edition on the Payments page or, for CE, that the wizard does not ask for a license, `.env` `INSTALLATION_TYPE` for docker, the license added to Docs beforehand). Triggered manually (`cases`, `cleanup`). Docs healthcheck failure prints the same diagnostics as in dev (ports, nginx, DS services, SELinux, firewall).

| Test | Status |
|------|--------|
| release-APPS-install | [![release-APPS-install](https://github.com/igwyd/Instalation-tests/actions/workflows/release-APPS-install.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/release-APPS-install.yml) |

## Other

| Test | Status |
|------|--------|
| Compile from source (github) | [![compile-github](https://github.com/igwyd/Instalation-tests/actions/workflows/Compile-github.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/Compile-github.yml) |
| Compile from source (gitea) | [![compile-gitea](https://github.com/igwyd/Instalation-tests/actions/workflows/Compile-gitea.yml/badge.svg?branch=main)](https://github.com/igwyd/Instalation-tests/actions/workflows/Compile-gitea.yml) |
