# Nimbus RAG — Security Audit

**Audit date:** 31 December 2026
**Launch target:** Local single-operator macOS / Apple Silicon Docker Compose
**Public multi-user deployment:** Blocked; not authorized or supported by the current architecture.

> **Historical snapshot notice:** The Debian Trixie image findings and Debian package matrix below describe the backend image used on 30 December 2026. They were superseded on 31 December 2026 by the Wolfi backend migration recorded in the final addendum at the bottom of this document. Do not use the historical Debian findings as the current backend scan result.

## Executive result — historical Debian image assessment (30 December 2026)

Application dependency and source-secret checks pass, and the Docker frontend image has no Trivy vulnerability findings. The backend image still contains Debian Trixie OS-package advisories. They are not hidden or waived as clean. Runtime controls reduce exposure in the tested local-only deployment, but the user has not accepted the residual CRITICAL/HIGH risk. This risk requires the user's explicit decision before release or a recording that represents the project as release-ready.

This is a controlled local single-operator posture, not a clean OS-image scan, a SaaS security assessment, or permission to publish the backend image to an external registry.

## Pillow CVE-2026-137940

- Official advisory: https://github.com/advisories/GHSA-rr9w-vmjp-9cg9
- Nimbus previously used Pillow only through the pytesseract bridge in scanned-PDF OCR; application code did not call ImageMath.
- Pillow and pytesseract have been removed from requirements.txt, requirements-prod.in, requirements-lock.txt and requirements-prod-lock.txt.
- OCR now calls PyMuPDF's Page.get_textpage_ocr with the system Tesseract executable and installed language data. The runtime OCR path does not invoke Pillow, pytesseract, ImageMath or a subprocess OCR bridge.
- A regression test prevents reintroduction of Pillow/pytesseract or the old subprocess bridge into the OCR implementation.
- The scanned Vendor_Agreement_Scanned.pdf was OCR-processed on macOS and inside the hardened Docker image; both extracted “Kaveri Logistics” and the 45-day payment term. The current implementation uses a bounded spawned OCR worker, process-group timeout/termination and temporary-directory cleanup.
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

## Historical Debian OS findings — local-only risk assessment (30 December 2026)

| Finding group | Affected function described by advisory | Nimbus reachability assessment and controls |
|---|---|---|
| libxml2: CVE-2026-6653 (Trivy CRITICAL), CVE-2026-74860 and related XML parser entries | Crafted XML parsing / XML Python binding paths | Debian marks CVE-2026-6653 Trixie “no-dsa (Minor issue)”. Nimbus has no application XML parser imports or user-provided XML/archive ingestion path. DOCX parsing uses the lxml wheel, whose inspected runtime/compiled libxml version is 2.14.6, not the system libxml 2.12.7 package. The system libxml is a transitive library in the Tesseract/libarchive dependency tree; Nimbus OCR sends a PyMuPDF-produced page image to Tesseract, not an XML document. Residual transitive-library risk remains; no user risk acceptance has been recorded. |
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

- Final staged/tracked source Gitleaks scan: 100 files, zero findings.
- Final Git history Gitleaks scan: nine commits, zero findings.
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

## Remaining security boundaries — historical Debian release gate (30 December 2026)

- The backend Trivy OS-package scan is not clean: 40 distinct HIGH CVEs and one CRITICAL CVE remain marked affected in current package metadata. A local-only exception has not been accepted by the user. Re-check Debian Trixie/Tesseract updates before any release; do not infer acceptance from technical mitigations.
- Before public deployment, remove or upgrade the affected OS packages and obtain a fresh Trivy scan with no unresolved applicable HIGH/CRITICAL findings. Do not publish the current backend image to a public container registry.
- No multi-user identity, authorization, per-user Drive OAuth, tenant isolation or query-time per-user Drive ACL enforcement exists.
- No public internet exposure, TLS termination, public rate limiting, managed database, production secret manager or operational incident-response service has been configured.

## Release decision — historical Debian image state (30 December 2026)

**Local technical operation:** The existing localhost Docker application and a separately built OCR-hardening test image were exercised successfully. This is functionality evidence, not user acceptance of residual security risk.

**Local release / recording representing release readiness:** BLOCKED pending the user's explicit decision on the one CRITICAL and 95 HIGH backend-image records, and completion of disposable Google Drive UI change-detection acceptance.

**Public multi-user deployment or public backend image publication:** BLOCKED. Do not publish the current Debian backend image. Resolve or independently justify every applicable CRITICAL/HIGH issue first.

## Historical execution verification — 30 December 2026

- Rebuilt local test image: nimbus-rag-backend:final-candidate, based on pinned Python 3.12 slim Trixie digest sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76.
- Latest Trivy result: backend Debian 13.8, 95 HIGH package records (93 affected, one fix-deferred, one stale/fixed) and one CRITICAL affected record. There are 42 distinct HIGH CVE IDs and one distinct CRITICAL CVE ID. CRITICAL CVE-2026-6653 is libxml2 2.12.7+dfsg+really2.9.14-2.1+deb13u3; no fixed Trixie version is reported. CVE-2026-73066 affects Trixie Tesseract 5.5.0; newer suites list 5.5.4-1. No testing/unstable repository was mixed into the Dockerfile.
- Complete package JSON is held locally at .local-backups/execution-20261230/scans/trivy-backend-final-candidate.json; do not commit scan artifacts or local runtime data.
- Frontend image Trivy result: zero findings in the current scan.
- Gitleaks final staged/tracked source scan: zero findings across 100 files; Gitleaks final history scan: zero findings across all nine commits.
- pip-audit using OSV: no known vulnerabilities in development, production or bootstrap hash locks. npm audit --omit=dev: zero. Bandit: zero findings. pip check: clean.
- The latest backend suite is 70/70 passed (five SWIG deprecation warnings); Ruff, compileall and Bandit passed. Frontend TypeScript, ESLint, Vitest 11/11, production build and npm production audit passed. Deterministic Playwright is 6/6 passed; five opt-in live tests were skipped.
- OCR defaults: 25 MiB / 100 pages, DPI 72–300, 45-second worker timeout (configurable to 300 seconds), process-group termination, worker-only temporary storage and explicit missing-binary/language-data errors. Six Docker OCR smoke checks passed, including scanned Kaveri and native-text PDF in a non-root, read-only container. Native Mac OCR test also passed.
- Google Drive PDFs are rejected by declared size metadata before download and rechecked after bounded chunks when metadata is missing or inaccurate.
- Pillow and pytesseract remain absent from runtime dependency manifests and imports. The upstream Pillow advisory is not fixed by Nimbus removing the dependency; re-audit if reintroduced.
- This residual CRITICAL/HIGH risk has **not** been accepted by the user. Local runtime controls are mitigation only. Do not publish the backend image or represent this as release-ready until the user makes the risk decision and applicable remediation/verification is completed.

### Complete Trivy CVE inventory and Debian package assessment

The groups below enumerate all distinct CVE IDs in trivy-backend-final-candidate.json (42 HIGH IDs and one CRITICAL ID). Installed package versions are those reported by Trivy. Debian status is the 30 December 2026 lookup. Forky/Sid versions are not treated as drop-in Trixie upgrades without a separately validated migration.

| Package group (installed version) | Trivy CVE IDs | Debian tracker / fixed-version assessment |
|---|---|---|
| libxml2 2.12.7+dfsg+really2.9.14-2.1+deb13u3 | CRITICAL CVE-2026-6653; HIGH CVE-2026-74860, CVE-2026-86138, CVE-2026-86140, CVE-2026-86142, CVE-2026-86143, CVE-2026-86144 | Trixie vulnerable for queried issues; Forky/Sid 2.15.4+dfsg-1. Some Trixie issues are marked no-DSA/minor and intended for a point release; that is not a fixed installed package. |
| Tesseract 5.5.0-1+b1 | CVE-2026-73066, CVE-2026-88047, CVE-2026-88048, CVE-2026-88051, CVE-2026-88052, CVE-2026-88053 | Trixie vulnerable/no-DSA; newer Debian suites carry 5.5.4-1 (upstream fixes in 5.5.3 line). Preserve OCR; do not remove it merely to reduce scan findings. |
| Expat 2.9.0-1~deb13u1 | CVE-2026-113351, CVE-2026-115506, CVE-2026-117610, CVE-2026-118370, CVE-2026-137992 | Trixie vulnerable. Forky/Sid 2.11.0-2 fixes the first four queried issues; CVE-2026-137992 is still shown vulnerable through 2.11.0 in the tracker. |
| SQLite 3.46.1-7+deb13u2 | CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, CVE-2026-119586, CVE-2026-154739, CVE-2026-154740 | Trivy marks the installed library package affected. SQLite upstream says CVE-2026-119379 is fixed from 3.54.0; CVE-2026-154739/154740 had no fixed version reported as of 3.55.0. CVE-2026-119586 is explicitly described upstream as not a bug in the core SQLite library: it concerns unsafe use of the CLI .recover dot-command, not Nimbus' Python SQLite API. Other SQLite CVEs remain in Trivy results and need re-checking against refreshed Debian/SQLite advisories. |
| curl/libcurl 8.14.1-2+deb13u7 | CVE-2026-12064, CVE-2026-8458 | Trixie vulnerable/no-DSA for specific curl invocation patterns; Forky/Sid 8.24.0-1 listed fixed. Reachability depends on those curl options/auth patterns; package remains in image. |
| Kerberos 1.21.3-5+deb13u2 | CVE-2026-137717, CVE-2026-144713, CVE-2026-144715 | Trixie and Forky 1.22.3-1 remain vulnerable in tracker; upstream fix target is MIT krb5 1.22.4. No fixed Debian package version was listed. |
| glibc 2.41-12+deb13u6 | CVE-2026-146838 | Trixie vulnerable/no-DSA; Forky 2.44-6 / Sid 2.44-7 fixed. Core runtime library; release blocker pending supported Trixie update or validated base migration. |
| systemd 257.13-1~deb13u1 | CVE-2026-16742 | Trixie vulnerable/no-DSA; Forky 262.2-1 fixed. Container does not run systemd as PID 1; underlying package finding is not fixed. |
| util-linux 2.41.5-0+deb13u1 (split packages) | CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410 | Trixie vulnerable/no-DSA; Forky/Sid 2.42.4-1 fixed. Behaviors concern specific mount/nsenter options; backend runs non-root with dropped capabilities but package findings remain. |
| libtiff 4.7.0-3+deb13u3 | CVE-2026-52490 | Trixie vulnerable/no-DSA (minor); Forky/Sid 4.7.2-1 fixed. Keep in scope for the OCR/image parsing stack. |
| ACL 2.3.2-2+b1 | CVE-2026-54369 | Trixie vulnerable; Forky/Sid 2.4.0-2 fixed. Advisory requires symlink control by a privileged caller; backend non-root reduces, but does not erase, container/host risk. |
| ncurses 6.5+20250216-2 | CVE-2025-69720 | Trixie vulnerable/no-DSA (minor CLI infocmp issue); Forky/Sid 6.6+20260608-2 fixed. |
| libX11 2:1.8.12-1; libXrender 1:0.9.12-1 | CVE-2026-88806, CVE-2026-88807 | Trixie vulnerable/no-DSA; Forky/Sid libX11 1.8.14-1 and libXrender 1:0.9.13-1 fixed. Advisories require a malicious X server and connected X client; container is headless with no X server configured. |
| dpkg 1.22.22 | CVE-2026-91094 | Trixie vulnerable/no-DSA; Forky/Sid 1.23.12 fixed. Described path is quilt source-package extraction; dpkg is not used by the running request path. |
| Perl 5.40.1-6+deb13u1 | CVE-2026-9538 | Debian marks Trixie issue postponed while upstream regressions are sorted; Forky/Sid Perl 5.44.0 fixed. Trivy classifies this record fix_deferred. |
| setuptools 70.3.0 | CVE-2025-47273 | Trivy record is fixed, with fixed version 78.1.1; counted in 95 HIGH records but not an affected current CVE in final image assessment. |

The matrix deliberately separates (1) package metadata status, (2) Debian source tracker status, and (3) Nimbus request-path reachability. A no-DSA or postponed entry means Debian has not shipped a Trixie security update; it must not be described as fixed. A CLI or X-server advisory that does not match the Nimbus request path is a reachability observation, not a blanket declaration of non-applicability. The current backend image remains not cleared for release or public publication until a supported base/package solution, fresh Trivy evidence and the user's explicit decision are available.

Official tracker references consulted (30 December 2026): [libxml2 CVE-2026-86140](https://security-tracker.debian.org/tracker/CVE-2026-86140), [libxml2 CVE-2026-86142](https://security-tracker.debian.org/tracker/CVE-2026-86142), [Tesseract source tracker](https://security-tracker.debian.org/tracker/source-package/tesseract), [Expat source tracker](https://security-tracker.debian.org/tracker/source-package/expat), [curl CVE-2026-12064](https://security-tracker.debian.org/tracker/CVE-2026-12064), [Kerberos source tracker](https://security-tracker.debian.org/tracker/source-package/krb5), [glibc CVE-2026-146838](https://security-tracker.debian.org/tracker/CVE-2026-146838), [systemd source tracker](https://security-tracker.debian.org/tracker/source-package/systemd), [util-linux source tracker](https://security-tracker.debian.org/tracker/source-package/util-linux), [libtiff CVE-2026-52490](https://security-tracker.debian.org/tracker/CVE-2026-52490), [ACL CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369), [ncurses CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720), [libX11 CVE-2026-88806](https://security-tracker.debian.org/tracker/CVE-2026-88806), [libXrender CVE-2026-88807](https://security-tracker.debian.org/tracker/CVE-2026-88807), [dpkg CVE-2026-91094](https://security-tracker.debian.org/tracker/CVE-2026-91094), [Perl CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538), and [SQLite upstream CVE listing](https://www.sqlite.org/cves.html).


## Latest execution verification — 31 December 2026 (authoritative current backend)

The Debian 13.8 backend image described in the historical snapshot above was replaced by a backend built from the digest-pinned Chainguard Wolfi base:

- Base: cgr.dev/chainguard/wolfi-base@sha256:dc17cfca41dcfd5aad6efab3e3c74708112ceef2f53f08fb09c9e5db8cb55127 (Linux aarch64).
- Runtime packages are explicitly pinned: Python 3.12.16, Tesseract 5.5.2, English tessdata, libgomp and CA certificates. The bootstrap pip wheel is removed after pip is bootstrapped. Application dependencies remain installed from the hash-locked production and bootstrap lock files.
- The runtime has a real nimbus account (UID/GID 999), not only a numeric UID. Direct inspection reports Python 3.12.16, setuptools 84.2.1, SQLite 3.55.0 and OpenSSL 4.0.5.
- The exact repository Dockerfile built successfully as nimbus-rag-backend:project-dockerfile-test (image ID sha256:dd920a0fba8ec1789a9b8cfa3a7e2fcf4ad6b228f8e9331954896a8585f9ee3b, Linux arm64). Its build context excludes environment files, credentials, local data, tests, sample data, docs and the untracked RAG_Key_Concepts.pdf.
- Trivy on that exact image, with the current 31 December 2026 database, reported one HIGH metadata record: CVE-2025-47273 for setuptools 70.3.0, with fixed version 78.1.1 and status fixed. This is a stale/fixed component record; direct runtime inspection confirms the installed setuptools is 84.2.1. The scan with --ignore-status fixed reported zero CRITICAL/HIGH findings across both Wolfi OS and Python package targets. Do not summarize the unfiltered output as zero findings; the sole record is retained transparently as fixed metadata.
- The exact repository-built image was run as nimbus with a read-only root filesystem, all Linux capabilities dropped, no-new-privileges, and a bounded /tmp tmpfs. The API became healthy. pip check passed; PyTorch CPU, NumPy, FAISS, PyMuPDF, FastAPI and scikit-learn imported; Tesseract 5.5.2 exposed the eng language data.
- Exact-tag API checks: unauthenticated /documents returned 401; authenticated /documents and /sync-history returned 200; the sample corpus contained 16 documents, 9 indexed documents and 44 chunks. A Kaveri Logistics question returned the 45-day-from-invoice payment term and 2% weekly late-delivery penalty with Vendor_Agreement_Scanned.pdf, page 1, as its source. Restricted compensation was not returned by default; an explicit restricted-content request returned 403.
- Exact-tag OCR check processed the actual scanned Vendor_Agreement_Scanned.pdf under the same non-root/read-only/capability-restricted runtime. It used pymupdf+tesseract-ocr, extracted “Kaveri Logistics” and “45 days”, and passed.
- The isolated API test used a separate disposable copy of the clean-clone SQLite/FAISS volume and a read-only model-cache mount. Google OAuth credentials were deliberately absent, so health correctly reported degraded with live Google Drive sync unavailable. No live Drive sync ran and no Drive source file was modified. Existing Compose deployment containers were not replaced.
- The Wolfi migration resolves the previously outstanding Debian backend OS-package CRITICAL/HIGH findings for the current built image. No user acceptance of the old Debian residual risk is needed for this superseded image; the current evidence is the fresh Trivy scan above.

### Current security and release boundary

- Current backend OS/Python scan: zero unresolved/actionable CRITICAL/HIGH findings. One fixed setuptools SBOM record is present in the unfiltered output and documented above.
- Runtime hardening: UID 999 named user, zero Linux capabilities, no-new-privileges, read-only root, bounded temporary storage, persistent writable data/model/OAuth mounts only.
- Still outstanding: real Google Drive UI add/update/rename/delete acceptance in a user-designated disposable folder; independent PR review and required CI/check results.
- The application remains a local single-operator product. No per-user identity, tenant isolation or per-user Drive ACL enforcement has been added. Do not expose the current Compose service to a LAN or internet or describe it as a multi-user service.
- PR #1 remains Draft on feature/nimbus-fullstack-ui. main was not changed; no merge, tag or GitHub Release was created during this verification.
