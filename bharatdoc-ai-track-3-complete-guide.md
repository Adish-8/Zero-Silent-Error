# BharatDoc AI: Track 3 (Zero Silent Errors) — Complete Hackathon Blueprint

**Tagline:** Trustworthy Indian paperwork automation, from document intake to evidence-backed decisions.

---

## 1. Track Selection: Why Track 3 Wins Top-1

Among the four tracks, **Track 3: Zero Silent Errors** is the easiest to implement cleanly while achieving a top-1 hackathon score:

| Track | Difficulty | Infra Need | Why It Ranks High / Low |
| :--- | :--- | :--- | :--- |
| **Track 1: Paperwork on Autopilot** | Easy (No-code) | Playground only | Fastest to build, but low technical moat. Hard to win without exceptionally hard edge cases. |
| **Track 2: Read, then Retrieve** | Medium | HF model + Vector DB | Crowded RAG space; requires extensive chunking/embedding ablations to stand out. |
| **Track 3: Zero Silent Errors (Recommended)** | **Medium–Easy** | **Single GPU / API + Python** | **Strongest quantitative moat:** clear Accepted-Answer Precision vs. Human-Review Share curve, blur recovery, and prompt-injection defense. |
| **Track 4: Built for Bharat** | Hard | Self-hosted GPU + quantisation | High effort: latency/cost benchmarking, quantisation accuracy trade-offs, and 30+ doc user feedback. |

**Recommendation:** Pick **Track 3 (Zero Silent Errors)** using the unified flagship use case: **Indian Family Pension Claim Verification**.

---

## 2. Idea Phase: Three-State Decision Contract

In government pension offices, a single silent error causes far more damage than routing a case to a clerk. Every extracted field and every claim bundle receives exactly one status:

* **`ACCEPT`** — All required documents are present, deterministic rules pass, dual-pass extraction agrees, confidence exceeds the calibrated threshold, and no prompt-injection flags are triggered.
* **`SEND FOR REVIEW`** — Minor conflict, blurred/skewed region, moderate confidence, cross-document mismatch, or suspected manipulation. Routed to a human reviewer with highlighted evidence and failed rule IDs.
* **`ABSTAIN`** — Missing critical document (e.g., Death Certificate or PPO), completely unreadable scan, or insufficient evidence.

### Core Document Bundle (Configurable)

1. **Family Pension Claim Form** (claimant name, relationship, declaration signature, date)
2. **Death Certificate** (deceased name, date of death, registration number, issuing authority)
3. **Pension Payment Order (PPO)** (PPO number, pensioner name, authorized amount)
4. **Identity Proof** (synthetic Aadhaar/PAN, name, DOB/age, ID number)
5. **Bank Passbook / Cancelled Cheque** (account holder name, account number, IFSC code)

---

## 3. Prototype Phase: 4-Stage Build Plan

1. **Phase 1 — Data & Baseline:** Create 30+ synthetic family pension bundles (clean, missing PPO, blurred, skewed, mismatched names/dates, handwritten, prompt-injected). Write ground-truth JSON **before** running any model. Run vanilla Patram 1.5 as the baseline.
2. **Phase 2 — Reliability Engine:** Add Pydantic v2 schema validation, OpenCV blur/skew quality gates, dual-prompt consistency checks, cropped region re-reading for low-confidence fields, and deterministic cross-document rules.
3. **Phase 3 — UI & Security:** Build a React + TypeScript reviewer dashboard with side-by-side PDF viewing and evidence highlights. Add prompt-injection defense and automated CI/CD security scans.
4. **Phase 4 — Evaluation & Pitch:** Compute Accepted-Answer Precision vs. Coverage (% accepted), document honest failure examples, verify clean-room reproducibility, record a 3-minute demo video, and write the 2-page report.

---

## 4. System Architecture

```text
[User / Clerk UI (React + TS)]
          │  HTTPS (TLS 1.3) + Auth (JWT / RBAC)
          ▼
[API Gateway & Orchestrator (FastAPI)]
  ├─ 1. File Validator (MIME magic bytes, size/page cap, ClamAV scan)
  ├─ 2. Store Original (S3 / MinIO, encrypted at rest, SHA-256 hash)
  └─ 3. Enqueue Job (Redis + Celery, idempotency key, DLQ)
          │
          ▼
[Worker Pipeline]
  ├─ A. Pre-process (OpenCV blur variance, deskew, page rasterize)
  ├─ B. Patram 1.5 Serving (Isolated container, no outbound network)
  │     ├─ Pass 1: Structured JSON extraction (whole page)
  │     └─ Pass 2: Verification prompt / cropped ROI re-read
  ├─ C. Prompt-Injection Guard (Regex + delimiter isolation + audit)
  ├─ D. Deterministic Rule Engine (Formats, date logic, cross-doc diff)
  └─ E. Calibrated Gate -> ACCEPT | SEND FOR REVIEW | ABSTAIN
          │
          ▼
[PostgreSQL + Audit Log] <-> [Human Review Queue UI]
```

---

## 5. Tech Stack (Frontend & Backend)

* **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, PDF.js / HTML Canvas overlay.
* **Backend API:** FastAPI, Pydantic v2, Python 3.11.
* **Document AI:** Patram 1.5 (Hugging Face / vLLM in an isolated container).
* **Image Quality:** OpenCV, Pillow, PyMuPDF.
* **Data & Storage:** PostgreSQL 16 (+ pgvector for optional retrieval), MinIO (S3-compatible object storage).
* **Async Processing:** Redis + Celery with retries, timeouts, idempotency keys, and dead-letter queues.
* **Observability:** Prometheus, Grafana, Structlog (with PII redaction).

---

## 6. Deterministic Rules & Guardrails

| Rule ID | Check Description | Deterministic Condition | On Failure |
| :--- | :--- | :--- | :--- |
| `R-001` | Mandatory Documents | Claim Form, Death Certificate, PPO, ID Proof, and Bank Passbook present. | `ABSTAIN` |
| `R-002` | Image Readability | Laplacian blur variance >= 80 and skew angle <= 15° on critical pages. | `SEND FOR REVIEW` |
| `R-003` | Chronology Logic | `death_date <= claim_date` and `dob < death_date`; no future dates. | `SEND FOR REVIEW` |
| `R-004` | Cross-Doc Name Match | Normalized fuzzy similarity (RapidFuzz) >= 90% across Death Cert, PPO, Claim Form. | `SEND FOR REVIEW` |
| `R-005` | Bank & IFSC Format | IFSC matches `^[A-Z]{4}0[A-Z0-9]{6}$`; account number matches passbook. | `SEND FOR REVIEW` |
| `R-006` | Dual-Pass Agreement | Exact match between Pass 1 and Pass 2 for PPO number, amount, and account number. | `SEND FOR REVIEW` |
| `R-007` | Prompt Injection Check | No instruction overrides detected in OCR text (e.g., "ignore rules", "approve"). | `SEND FOR REVIEW` |

### Prompt-Injection Guardrails

* Wrap all extracted OCR text inside `<document_data>...</document_data>` delimiters.
* Never give Patram access to tools, secrets, database credentials, or approval APIs.
* Scan OCR output for injection phrases and automatically route flagged cases to human review.
* Reject any output that fails strict Pydantic JSON schema validation.

---

## 7. Security, CVE, CVSS & CVF Governance

### CVE & CVSS Release Policy

* **Critical (CVSS 9.0–10.0):** Block release/deployment. Fix or remove immediately; never waive actively exploited vulnerabilities (e.g., CISA KEV).
* **High (CVSS 7.0–8.9):** Block production release by default. Remediate or obtain time-bound exception with compensating controls.
* **Medium (CVSS 4.0–6.9):** Track and remediate within risk SLA based on exposure and reachability.
* **Low (CVSS 0.1–3.9):** Track and remediate during normal maintenance.

### CVF (Common Vulnerability Framework) Lifecycle

`Detect → Triage → Prioritize → Patch/Mitigate → Test → Rescan → Verify → Close`

### Automated CI/CD Security Gates

* **SAST:** CodeQL or Semgrep (fail on Critical/High).
* **SCA + SBOM:** Trivy / OSV-Scanner on lockfiles + CycloneDX/SPDX SBOM artifact.
* **Secrets:** Gitleaks on all commits and artifacts.
* **Container:** Minimal pinned base images, non-root user, read-only filesystem, Trivy image scan.
* **DAST / API:** OWASP ZAP baseline scan + automated IDOR/BOLA cross-user authorization tests.

---

## 8. What Teams Usually Forget in Production-Grade Apps

1. **File upload abuse protection:** MIME magic-byte checks, decompression-bomb limits, ClamAV malware scans, and PDF script stripping.
2. **Case-level authorization (IDOR/BOLA):** Enforce ownership checks on every endpoint and document download.
3. **PII redaction in logs:** Mask Aadhaar, PAN, PPO, and bank account numbers before logging.
4. **Idempotency & DLQs:** Prevent duplicate claim creation on network retries.
5. **Versioned rules & audit logs:** Record `model_version`, `prompt_version`, and `rule_version` on every decision.
6. **Clean train/val/test separation:** Never tune confidence thresholds on the final test set.