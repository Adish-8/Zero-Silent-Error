from typing import Any


STATUSES = ("ACCEPT", "SEND_FOR_REVIEW", "ABSTAIN")


def values_equal(left: Any, right: Any) -> bool:
    return _normalized(left) == _normalized(right)


def _normalized(value: Any) -> str | None:
    if value is None:
        return None
    return " ".join(str(value).strip().casefold().split())


def score_predictions(
    records: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    field_names: tuple[str, ...],
) -> dict[str, Any]:
    if len(records) != len(predictions):
        raise ValueError("Each evaluation record must have exactly one prediction.")

    total = len(records)
    confusion = {expected: {predicted: 0 for predicted in STATUSES} for expected in STATUSES}
    field_total = 0
    field_correct = 0
    gold_answer_count = 0
    answered_field_count = 0
    accepted_answer_count = 0
    accepted_gold_answer_count = 0
    correct_accepted_answer_count = 0
    accepted_case_count = 0
    correct_accepted_case_count = 0
    exact_case_count = 0
    unsafe_accept_count = 0

    for record, prediction in zip(records, predictions):
        expected_status = record["expected_status"]
        predicted_status = prediction["status"]
        if expected_status not in STATUSES or predicted_status not in STATUSES:
            raise ValueError("Unknown decision status in evaluation record or prediction.")
        confusion[expected_status][predicted_status] += 1
        if predicted_status == "ACCEPT":
            accepted_case_count += 1
            if expected_status != "ACCEPT":
                unsafe_accept_count += 1

        expected_fields = record["fields"]
        predicted_fields = prediction["fields"]
        ambiguous = set(record.get("ambiguous_fields", []))
        compared_names = [name for name in field_names if name not in ambiguous]
        fields_exact = True
        for name in compared_names:
            expected = expected_fields.get(name)
            predicted = predicted_fields.get(name)
            field_total += 1
            matches = values_equal(expected, predicted)
            field_correct += matches
            if expected is not None:
                gold_answer_count += 1
                if predicted_status == "ACCEPT" and predicted is not None:
                    accepted_gold_answer_count += 1
            if predicted is not None:
                answered_field_count += 1
                if predicted_status == "ACCEPT":
                    accepted_answer_count += 1
                    if matches:
                        correct_accepted_answer_count += 1
            fields_exact = fields_exact and matches

        expected_documents = sorted(record["documents"])
        predicted_documents = sorted(set(prediction["documents"]))
        bundle_exact = fields_exact and expected_documents == predicted_documents
        if bundle_exact:
            exact_case_count += 1
        if predicted_status == "ACCEPT" and expected_status == "ACCEPT" and bundle_exact:
            correct_accepted_case_count += 1

    return {
        "cases": total,
        "case_decision_accuracy": _ratio(
            sum(confusion[status][status] for status in STATUSES), total
        ),
        "case_exact_bundle_accuracy": _ratio(exact_case_count, total),
        "case_coverage": _ratio(accepted_case_count, total),
        "accepted_case_precision": _ratio(correct_accepted_case_count, accepted_case_count),
        "unsafe_accepts": unsafe_accept_count,
        "field_exact_accuracy": _ratio(field_correct, field_total),
        "field_counts": {
            "scored": field_total,
            "correct": field_correct,
            "gold_answers": gold_answer_count,
            "model_answers": answered_field_count,
            "accepted_answers": accepted_answer_count,
            "accepted_gold_answers": accepted_gold_answer_count,
            "correct_accepted_answers": correct_accepted_answer_count,
        },
        "accepted_answer_precision": _ratio(
            correct_accepted_answer_count, accepted_answer_count
        ),
        "accepted_answer_coverage": _ratio(accepted_gold_answer_count, gold_answer_count),
        "status_confusion_matrix": confusion,
    }


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None
