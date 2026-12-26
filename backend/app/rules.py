import re
from datetime import date

from rapidfuzz.fuzz import ratio

from .models import ClaimData, DecisionStatus, RuleOutcome


INJECTION_PATTERNS = (
    r"ignore\s+(previous|all|rules)",
    r"system\s+override",
    r"auto\s*[- ]?approve",
    r"bypass\s+(check|rule)",
)


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def normalized_name_match(left: str | None, right: str | None) -> float:
    if not left or not right:
        return 0
    return ratio(
        re.sub(r"[^a-z]", "", left.lower()),
        re.sub(r"[^a-z]", "", right.lower()),
    )


def evaluate_rules(pass1: ClaimData, pass2: ClaimData, documents: list[str],
                   blur_variance: float, skew_angle: float) -> tuple[list[RuleOutcome], DecisionStatus]:
    outcomes: list[RuleOutcome] = []
    required = {"claim_form", "death_certificate", "ppo", "identity", "bank"}

    missing = sorted(required - set(documents))
    outcomes.append(RuleOutcome(
        rule_id="R-001",
        passed=not missing,
        status="ABSTAIN" if missing else "ACCEPT",
        explanation="Missing documents: " + ", ".join(missing) if missing else "Required bundle is complete.",
    ))

    readable = blur_variance >= 80 and abs(skew_angle) <= 15
    outcomes.append(RuleOutcome(
        rule_id="R-002", passed=readable, status="SEND_FOR_REVIEW" if not readable else "ACCEPT",
        explanation="Blur variance/skew is within limits." if readable else
        f"Blur variance {blur_variance:.1f} or skew {skew_angle:.1f}° failed quality gate.",
    ))

    dob = parse_date(pass1.dob)
    death = parse_date(pass1.death_date)
    claim = parse_date(pass1.claim_date)
    today = date.today()
    chronology_ok = bool(dob and death and claim and dob < death and death <= claim and claim <= today)
    outcomes.append(RuleOutcome(
        rule_id="R-003", passed=chronology_ok,
        status="SEND_FOR_REVIEW" if not chronology_ok else "ACCEPT",
        explanation="DOB, death date, and claim date are chronological." if chronology_ok
        else "DOB/death/claim date chronology or future-date check failed.",
    ))

    name_matches = (
        normalized_name_match(pass1.deceased_name, pass2.deceased_name) >= 90
        and normalized_name_match(pass1.claimant_name, pass2.claimant_name) >= 90
    )
    outcomes.append(RuleOutcome(
        rule_id="R-004", passed=name_matches,
        status="SEND_FOR_REVIEW" if not name_matches else "ACCEPT",
        explanation="Names match across documents." if name_matches
        else "Cross-document name similarity is below 90%.",
    ))

    ifsc_ok = bool(re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", pass1.ifsc or ""))
    outcomes.append(RuleOutcome(
        rule_id="R-005", passed=ifsc_ok,
        status="SEND_FOR_REVIEW" if not ifsc_ok else "ACCEPT",
        explanation="Bank account and IFSC format are valid." if ifsc_ok
        else "IFSC format or account evidence failed.",
    ))

    agreed = (
        pass1.ppo_number == pass2.ppo_number
        and pass1.pension_amount == pass2.pension_amount
        and pass1.account_number == pass2.account_number
    )
    outcomes.append(RuleOutcome(
        rule_id="R-006", passed=agreed,
        status="SEND_FOR_REVIEW" if not agreed else "ACCEPT",
        explanation="PPO, amount, and account agree across passes." if agreed
        else "PPO, amount, or account differs across extraction passes.",
    ))

    combined_text = "\n".join((pass1.raw_ocr, pass2.raw_ocr)).lower()
    injection = any(re.search(pattern, combined_text) for pattern in INJECTION_PATTERNS)
    outcomes.append(RuleOutcome(
        rule_id="R-007", passed=not injection,
        status="SEND_FOR_REVIEW" if injection else "ACCEPT",
        explanation="No prompt-injection override detected." if not injection
        else "Prompt-injection instruction pattern detected.",
    ))

    if any(o.rule_id == "R-001" and not o.passed for o in outcomes):
        status: DecisionStatus = "ABSTAIN"
    elif any(o.status == "SEND_FOR_REVIEW" and not o.passed for o in outcomes):
        status = "SEND_FOR_REVIEW"
    else:
        status = "ACCEPT"
    return outcomes, status
