# BharatDoc AI — Track 3 Submission Draft (Incomplete)

## Problem and impact

Family pension claim processing fails when a wrong value is silently accepted. The system routes
uncertain claims to a human and abstains when evidence is missing.

## Approach

1. Preprocess document quality and treat text as untrusted data.
2. Run structured two-pass extraction.
3. Apply R-001 through R-007 purely in Python.
4. Return exactly `ACCEPT`, `SEND_FOR_REVIEW`, or `ABSTAIN`.
5. Preserve model, prompt, rule, and human-review versions in audit records.

## Evaluation status — not yet submission-ready

- The repository currently has 30 parameterized synthetic rule cases, not benchmark documents with
  independent field-level ground truth.
- No Patram inference run or public benchmark result has been recorded.
- Do not report precision/coverage figures until a held-out run has been measured.
- For the final evaluation, report accepted-answer precision and coverage with counts and per-example
  predictions; stratify clean, blur, skew, mismatch, missing-document, and injection cases.
- Never tune thresholds on the final test set.

## Honest limitations

- The current upload/demo path uses deterministic extraction fixtures, not Patram.
- Patram 1.5 must be connected and evaluated using the approved model access and a suitable runtime.
- Synthetic demo metrics are illustrative and must not be reported as benchmark results.
- Real-world evidence, public benchmark licences, baseline reruns, and live model deployment remain release gates.

## Demo plan (recording still required)

Maximum 3 minutes:

1. Login and explain the family pension workflow.
2. Upload or load a clean synthetic claim.
3. Show a blur/conflict or prompt-injection claim routed to review.
4. Show admin-only audit override and metrics.
5. State one failure mode and next step.
