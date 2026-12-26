# Backend Rules (FastAPI + Python 3.11)

## Architecture

* FastAPI + Pydantic v2 + SQLAlchemy (parameterized queries only).
* Flow: `Validate Upload` → `OpenCV Quality Gate` → `Patram Pass 1/2` → `Injection Guard` → `Rule Engine` → `3-State Gate`.

## Deterministic Rules Engine

* LLM/Patram **sirf extraction** karega; eligibility & approval **pure Python rules** decide karenge.
* Required rules:
  * `R-001` Mandatory docs present (else `ABSTAIN`)
  * `R-002` Blur variance >= 80, skew <= 15° (else `SEND_FOR_REVIEW`)
  * `R-003` Date logic: `dob < death_date <= claim_date`
  * `R-004` Cross-doc fuzzy name match >= 90% (RapidFuzz)
  * `R-005` IFSC regex `^[A-Z]{4}0[A-Z0-9]{6}$`
  * `R-006` Dual-pass exact match for PPO, amount, bank A/C
  * `R-007` Prompt-injection keyword/pattern scan

## Reliability & Ops

* Async jobs via Redis + Celery with `idempotency_key`, bounded retries, timeout, DLQ.
* Always store `model_version`, `prompt_version`, `rule_version` with every decision.
* Override endpoint (`POST /cases/{id}/review`) must log `reviewer_id`, `timestamp`, `old_value`, `new_value`, `reason`.
* Strict Pydantic validation on all LLM outputs; fail closed to `SEND_FOR_REVIEW`.