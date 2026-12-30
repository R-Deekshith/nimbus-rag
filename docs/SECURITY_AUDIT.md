# Nimbus RAG — Security Audit

**Audit date:** 30 December 2026
**Launch target:** Local single-operator macOS / Apple Silicon Docker Compose
**Public multi-user deployment:** Blocked; not authorized or supported by the current architecture.

## Executive result

Application dependencies and source-secret checks pass, and the Docker frontend image has no Trivy vulnerability findings. The backend image still contains Debian Trixie OS-package advisories. Those findings are not hidden or waived as “clean”: a local-only, time-limited exception is recorded below because the affected high-risk functions are not part of Nimbus's enabled request paths and the container is now non-root, capability-free, read-only at the root filesystem, and reachable only through a loopback-published Nginx frontend.

This is a controlled local single-operator posture, not a clean OS-image scan, a SaaS security assessment, or permission to publish the backend image to an external registry.

## Pillow CVE-2026-137940

- Official advisory: https://github.com/advisories/GHSA-rr9w-vmjp-9cg9
- Nimbus previously used Pillow only through the pytesseract bridge in scanned-PDF OCR; application code did not call ImageMath.
- Pillow and pytesseract have been removed from requirements.txt, requirements-prod.in, requirements-lock.txt and requirements-prod-lock.txt.
- OCR now calls PyMuPDF's Page.get_textpage_ocr with the system Tesseract executable and installed language data. The runtime OCR path does not invoke Pillow, pytesseract, ImageMath or a subprocess OCR bridge.
- A regression test prevents reintroduction of Pillow/pytesseract or the old subprocess bridge into the OCR implementation.
- The scanned Vendor_Agreement_Scanned.pdf was OCR-processed on macOS and inside the hardened Docker image; both extracted “Kaveri Logistics” and the 45-day payment term.
- Conclusion: CVE-2026-137940 is no longer present in Nimbus's Python dependency graph. This is dependency removal, not an upstream Pillow patch. Reassess before any future Pillow reintroduction.

## Python and JavaScript dependencies

- Development requirements-lock.txt: pip-audit, OSV service, full pinned/hash-locked list, dependency resolution disabled for lock-file-only audit — no known vulnerabilities found.
- Production requirements-prod-lock.txt: same audit method — no known vulnerabilities found.
- Bootstrap requirements-bootstrap-lock.txt: pip 26.3.1 is pinned and hash-verified; the same OSV audit reported no known vulnerabilities.
- Frontend: npm audit --omit=dev — zero production dependency vulnerabilities.
- Environment: pip check — no broken requirements.
- The container uses setuptools 84.2.1 at runtime. Trivy also emitted a stale base-layer setuptools 70.3.0 record marked “fixed”; direct runtime inspection via importlib.metadata and pip show confirmed that 84.2.1 is the installed package.

OSV dependency results describe the scanned Python lock contents, not the operating-system packages in the Docker base image. The separate Trivy result below must be read alongside those results.

## Docker image vulnerability scan

Scanner: Trivy image vulnerability scanner, current database refreshed 30 December 2026. Images were built on Apple Silicon / aarch64 from immutable base-image digests, upgraded OS package indexes, a hash-locked Python production file and npm ci.

| Image | Detected OS | Package records | Distinct CVEs | HIGH/CRITICAL result |
|---|---|---:|---:|---|
| Backend | Debian 13.8 (Trixie) | 524 | 338 | 95 HIGH package records plus 1 CRITICAL package record |
| Frontend | Alpine 3.24.4 | 0 | 0 | 0 findings |

The backend's 95 HIGH package records comprise 93 records marked affected across 40 distinct HIGH CVEs, one fix-deferred HIGH record, and one stale/fixed setuptools record. There is one CRITICAL affected CVE, CVE-2026-6653 in Debian's libxml2 package. The all-severity report also includes MEDIUM, LOW and UNKNOWN advisory records. Trivy is therefore **not clean for the backend image**.

Debian's own tracker marks several of these Trixie findings as “no-dsa (Minor issue)” or “postponed”; that distribution decision does not make the CVEs disappear. Examples and the exact local reachability assessment are listed below. The frontend image is clean in this scan.

## Residual OS findings — local-only exception

| Finding group | Affected function described by advisory | Nimbus reachability assessment and controls |
|---|---|---|
| libxml2: CVE-2026-6653 (Trivy CRITICAL), CVE-2026-74860 and related XML parser entries | Crafted XML parsing / XML Python binding paths | Debian marks CVE-2026-6653 Trixie “no-dsa (Minor issue)”. Nimbus has no application XML parser imports or user-provided XML/archive ingestion path. DOCX parsing uses the lxml wheel, whose inspected runtime/compiled libxml version is 2.14.6, not the system libxml 2.12.7 package. The system libxml is a transitive library in the Tesseract/libarchive dependency tree; Nimbus OCR sends a PyMuPDF-produced page image to Tesseract, not an XML document. Residual transitive-library risk remains and is why the exception is local-only. |
| Tesseract: CVE-2026-73066, CVE-2026-88047, CVE-2026-88048, CVE-2026-88051, CVE-2026-88052, CVE-2026-88053 | Crafted .traineddata model deserialization / malformed LSTM model components | Debian lists Trixie Tesseract 5.5.0 as vulnerable with no-DSA/minor-issue notes; upstream fixes include newer Tesseract releases. Nimbus uses only the image's built-in English traineddata. The model directory and traineddata file are root-owned and read-only; users cannot upload or replace model files through the app. PDFs are rasterized by PyMuPDF before OCR. The system traineddata is not supplied by an end user. |
| Expat: CVE-2026-113351, CVE-2026-115506, CVE-2026-117610, CVE-2026-118370, CVE-2026-137992 | XML_ParserReset, external entity and malformed XML parser paths | No application source imports xml, pyexpat, ElementTree or lxml directly for XML parsing. DOCX extraction uses the lxml wheel and its bundled libxml 2.14.6. No arbitrary XML input route is exposed. |
| SQLite: CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, CVE-2026-119586, CVE-2026-154739 and CVE-2026-154740 | FTS5 indexes, session changesets, .recover or crafted SQL state | Nimbus creates only its documents/chunks/sync tables and conventional indexes; source review found no FTS virtual table, MATCH query, session/changeset use, .recover invocation or extension loading. External request values are supplied as bound SQL parameters. The local SQLite file is owned by the single operator and is not an untrusted database-upload endpoint. |
| libcurl: CVE-2026-12064 and CVE-2026-8458 | SFTP/SCP host verification with schemeless proto-default URLs; Negotiate-authenticated connection reuse | Nimbus's Drive connector uses Google HTTPS APIs with OAuth. It does not use SFTP/SCP, --proto-default, HTTP Negotiate or differing Negotiate service names. No user-supplied curl command or URL scheme is executed by the app. |
| Kerberos: CVE-2026-137717, CVE-2026-144713, CVE-2026-144715 | KDC AS-REQ exhaustion and Kerberos principal/auth_to_local processing | Nimbus uses Google OAuth over HTTPS; it does not run a KDC or configure Kerberos authentication. No Kerberos service is published. |
| glibc: CVE-2026-146838 | CP1255 / yi_US locale buffer conversion | Container locale is C.UTF-8; yi_US is not installed or selected. |
| libtiff: CVE-2026-52490 | tiffcrop CLI process_command_opts | The tiffcrop executable is not installed or invoked. Nimbus PDF rendering uses PyMuPDF; the scanner entry concerns the tiffcrop command-line code path. |
| X11/Xrender: CVE-2026-88806, CVE-2026-88807 | Malicious X server replies to XkbGetMap / RenderQueryPictFormats | The container has no DISPLAY or X11 socket mount and no X server connection. OCR is headless. |
| util-linux / mount: CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410 | Privileged mount-helper hooks, nsenter and mount namespace operations | The application process runs as UID 999 with zero effective Linux capabilities. Compose explicitly drops all capabilities, enables no-new-privileges, uses a read-only root filesystem and does not run privileged. The app does not invoke mount helpers or nsenter. |
| dpkg: CVE-2026-91094 | Quilt source-package unpack and symlink-based restore operation | Package installation is build-time only. The runtime process is UID 999, has no capabilities and a read-only container root; it does not unpack Debian source packages or execute dpkg. |
| ncurses: CVE-2025-69720 | infocmp command-line tool | The Nimbus runtime does not invoke infocmp or process attacker-controlled terminal database entries. |
| ACL: CVE-2026-54369 | Privileged pathname-based libacl functions and symlink traversal | The Nimbus application does not make ACL calls. It runs unprivileged without effective capabilities and with a read-only root filesystem. |

These are reachability mitigations for this exact local product configuration, not proof that the underlying libraries are fixed. A new feature, a new input type, a different container mount, a new OCR model, or exposing the API can invalidate the assessment.

### Debian tracker / upstream references

- libxml2 CVE-2026-6653: https://security-tracker.debian.org/tracker/CVE-2026-6653
- Tesseract CVE-2026-73066: https://security-tracker.debian.org/tracker/CVE-2026-73066
- Tesseract postponed stable-update items: https://tracker.debian.org/action-items/3157298
- Expat CVE-2026-113351: https://bugs.debian.org/1151840
- SQLite CVE-2026-119373: https://security-tracker.debian.org/tracker/CVE-2026-119373
- curl CVE-2026-12064: https://security-tracker.debian.org/tracker/CVE-2026-12064
- curl CVE-2026-8458: https://curl.se/docs/CVE-2026-8458.html
- Kerberos CVE-2026-137717: https://security-tracker.debian.org/tracker/CVE-2026-137717
- glibc CVE-2026-146838: https://security-tracker.debian.org/tracker/CVE-2026-146838
- libtiff CVE-2026-52490: https://security-tracker.debian.org/tracker/CVE-2026-52490
- libX11 CVE-2026-88806: https://security-tracker.debian.org/tracker/CVE-2026-88806
- libXrender CVE-2026-88807: https://security-tracker.debian.org/tracker/CVE-2026-88807
- util-linux CVE-2026-76642: https://security-tracker.debian.org/tracker/CVE-2026-76642
- ncurses CVE-2025-69720: https://security-tracker.debian.org/tracker/CVE-2025-69720
- libacl CVE-2026-54369: https://security-tracker.debian.org/tracker/CVE-2026-54369
- dpkg CVE-2026-91094: https://security-tracker.debian.org/tracker/CVE-2026-91094

## Code and repository scanning

- Current source/configuration/documentation Gitleaks scan: 91 files, zero findings.
- Full Git history Gitleaks scan: seven commits, zero findings after review of two historical false-positive fingerprints. Both matches were literal YOUR_APP_API_KEY placeholders in README curl examples, not usable credentials; the exact fingerprints are in .gitleaksignore.
- Bandit recursive Python scan: zero findings.
- Frontend browser bundle: no API key, OAuth token, client secret or restricted-access key is exposed. Development key injection is server-side through the Vite proxy; Docker key injection is server-side through Nginx.
- Git ignores .env, .env.docker, .secrets contents, runtime data, local backups, virtual environments, model caches, Playwright artifacts and demo video formats.

## Docker privilege boundary

The final Docker backend runs as UID 999 (nimbus), not root. Its effective Linux capability mask is zero. Docker Compose explicitly sets:
- privileged: false
- cap_drop: ALL
- no-new-privileges: true
- read_only: true for the container root filesystem
- a bounded /tmp tmpfs with noexec,nosuid,nodev
- pids_limit: 256
- persistent writable mounts only for application data, the embedding-model cache and the refreshable OAuth token
- the original host .secrets mount is read-only

The frontend is published only on 127.0.0.1:5175. The backend port is only exposed to the private Compose network; it is not host-published. Ollama remains on the host and is not published by Compose. Nginx injects the local API key server-side; it is not in browser JavaScript or browser storage.

The Docker OAuth scope is exactly https://www.googleapis.com/auth/drive.readonly. The initial host token is copied once into a separate persistent named token volume with mode 0600 so refreshes do not write back to the read-only host credential mount.

## Remaining security boundaries and expiry of exception

- The backend Trivy OS-package scan is not clean: 40 HIGH CVEs and one CRITICAL CVE remain in affected status in Debian Trixie package metadata. The local-only exception is time-limited and must be reviewed at the next Debian Trixie point/security update, Tesseract upgrade, base-image update, or release—whichever occurs first.
- Before public deployment, remove or upgrade the affected OS packages and obtain a fresh Trivy scan with no unresolved applicable HIGH/CRITICAL findings. Do not publish the current backend image to a public container registry.
- No multi-user identity, authorization, per-user Drive OAuth, tenant isolation or query-time per-user Drive ACL enforcement exists.
- No public internet exposure, TLS termination, public rate limiting, managed database, production secret manager or operational incident-response service has been configured.

## Release decision

**Local single-operator launch:** PASS WITH DOCUMENTED, TIME-LIMITED OS-PACKAGE EXCEPTION, conditional on loopback-only use and the exact container controls above. The backend image still has HIGH/CRITICAL Trivy records; do not call its scan clean.

**Public multi-user deployment or public backend image publication:** BLOCKED until the architecture and outstanding OS-package advisories are resolved and independently verified.
