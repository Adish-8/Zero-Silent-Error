# Security Rules (SSDLC | CVE / CVSS / CVF)

## File & OCR Security

* Validate MIME magic bytes (extension par trust mat karo), enforce size/page/decompression caps.
* Scan uploads with ClamAV; strip unsafe PDF scripts.
* Treat OCR text as untrusted data. Isolate Patram container (no outbound internet, no DB/secret access).

## API & Data Security

* Auth: JWT/OIDC + MFA for reviewers/admins.
* Authz: Default-deny RBAC + case ownership check on EVERY route (prevent IDOR/BOLA).
* SQL: Parameterized queries only (no f-strings in SQL).
* Logs: Redact Aadhaar, PAN, PPO, bank A/C, tokens. Zero secrets in git.

## CVE & CVSS Release Policy

* **Critical (9.0–10.0):** BLOCK release. Never waive actively exploited (CISA KEV).
* **High (7.0–8.9):** BLOCK by default unless time-bound exception + compensating control.
* **Medium (4.0–6.9):** Fix within SLA based on reachability & exposure.
* **Low (0.1–3.9):** Normal maintenance backlog.

## CVF Lifecycle & CI/CD Gates

* Flow: `Detect → Triage → Prioritize → Patch/Mitigate → Test → Rescan → Verify → Close`.
* Required checks: `CodeQL/Semgrep` (SAST), `Trivy/OSV` (SCA + SBOM), `Gitleaks` (secrets), `Trivy image` (non-root, pinned digest), `OWASP ZAP` (DAST/API).