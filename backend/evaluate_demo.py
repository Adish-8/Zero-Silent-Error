from app.extraction import extract_demo
from app.rules import evaluate_rules


SCENARIOS = ("clean", "missing", "blurred", "mismatch", "injection")


for scenario in SCENARIOS:
    documents, p1, p2, blur, skew = extract_demo(f"{scenario}.pdf")
    rules, status = evaluate_rules(p1, p2, documents, blur, skew)
    failed = [rule.rule_id for rule in rules if not rule.passed]
    print(f"{scenario}: {status}; failed={','.join(failed) or 'none'}")
