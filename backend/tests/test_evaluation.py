import asyncio
import json

from app.document_images import pages_from_upload, quality_metrics
from app.models import ClaimData, ExtractionResult, FieldEvidence
from evaluation.run import _load_records, evaluate
from evaluation.metrics import score_predictions
from evaluation.synthetic_dataset import CONDITIONS, FIELD_NAMES, generate_dataset


def test_generated_dataset_has_separate_synthetic_development_and_test_documents(tmp_path):
    records = generate_dataset(tmp_path, development_per_condition=1, test_per_condition=1)

    assert len(records) == 2 * len(CONDITIONS)
    assert all(record["data_source"] == "synthetic" for record in records)
    assert sum(record["split"] == "development" for record in records) == len(CONDITIONS)
    assert sum(record["split"] == "test" for record in records) == len(CONDITIONS)
    assert all((tmp_path / record["document_path"]).is_file() for record in records)
    metadata = json.loads((tmp_path / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["dataset_id"] == "bharatdoc-synthetic-visual-v1"
    assert metadata["test_is_held_out"] is True
    assert "Handwriting is not represented in this dataset." in metadata["notes"]


def test_generated_image_stress_cases_cross_the_existing_quality_gates(tmp_path):
    records = generate_dataset(tmp_path, development_per_condition=1, test_per_condition=1)
    measurements = {}
    for condition in ("clean", "blur", "skew", "low_contrast"):
        record = next(row for row in records if row["condition"] == condition)
        content = (tmp_path / record["document_path"]).read_bytes()
        measurements[condition] = quality_metrics(pages_from_upload(content, is_pdf=True))

    assert measurements["clean"][0] >= 80
    assert measurements["blur"][0] < 80
    assert abs(measurements["skew"][1]) > 15
    assert measurements["low_contrast"][0] < 80


def test_metrics_report_accepted_precision_coverage_and_unsafe_accepts():
    fields = {name: f"synthetic-{name}" for name in FIELD_NAMES}
    records = [
        {
            "expected_status": "ACCEPT",
            "documents": ["bank", "claim_form"],
            "fields": fields,
        },
        {
            "expected_status": "SEND_FOR_REVIEW",
            "documents": ["bank", "claim_form"],
            "fields": fields,
        },
    ]
    predictions = [
        {"status": "ACCEPT", "documents": ["bank", "claim_form"], "fields": fields},
        {"status": "ACCEPT", "documents": ["bank", "claim_form"], "fields": fields},
    ]

    result = score_predictions(records, predictions, FIELD_NAMES)

    assert result["case_coverage"] == 1.0
    assert result["accepted_case_precision"] == 0.5
    assert result["accepted_answer_precision"] == 1.0
    assert result["accepted_answer_coverage"] == 1.0
    assert result["unsafe_accepts"] == 1
    assert result["status_confusion_matrix"]["SEND_FOR_REVIEW"]["ACCEPT"] == 1


def test_ambiguous_fields_are_excluded_from_field_metrics_but_not_silently_counted():
    records = [{
        "expected_status": "SEND_FOR_REVIEW",
        "documents": ["ppo"],
        "fields": {"ppo_number": "SYN-PPO-001"},
        "ambiguous_fields": ["ppo_number"],
    }]
    predictions = [{
        "status": "SEND_FOR_REVIEW",
        "documents": ["ppo"],
        "fields": {"ppo_number": "SYN-PPO-ALT"},
    }]

    result = score_predictions(records, predictions, ("ppo_number",))

    assert result["field_counts"]["scored"] == 0
    assert result["accepted_answer_coverage"] is None
    assert result["case_decision_accuracy"] == 1.0


def test_evaluation_runner_uses_production_gate_and_writes_synthetic_results(tmp_path, monkeypatch):
    dataset_dir = tmp_path / "dataset"
    output_dir = tmp_path / "results"
    generated = generate_dataset(dataset_dir, development_per_condition=1, test_per_condition=1)
    selected = [
        row for row in generated
        if row["split"] == "test" and row["condition"] in {"clean", "missing_ppo"}
    ]
    monkeypatch.setenv("HF_ENDPOINT_URL", "https://synthetic.test/v1")
    monkeypatch.setenv("HF_MODEL_ID", "bharatgenai/Patram1.5-7B")
    monkeypatch.setenv("HF_TIMEOUT_SECONDS", "120")
    next_record = iter(selected)

    class FakePatramEndpoint:
        def __init__(self, endpoint_url, token, model_id, timeout):
            assert endpoint_url == "https://synthetic.test/v1"
            assert model_id == "bharatgenai/Patram1.5-7B"

        async def extract_passes(self, pages):
            record = next(next_record)
            fields = record["fields"]
            evidence = {
                name: FieldEvidence(page_number=1, confidence=0.95)
                for name in (
                    "claimant_name", "deceased_name", "death_date", "ppo_number",
                    "pension_amount", "account_number", "ifsc",
                )
                if fields[name] is not None
            }
            claim = ClaimData(
                claimant_name=fields["claimant_name"],
                deceased_name=fields["deceased_name"],
                claim_date="2020-06-10",
                death_date=fields["death_date"],
                dob="1965-03-12",
                ppo_number=fields["ppo_number"],
                pension_amount=fields["pension_amount"],
                account_number=fields["account_number"],
                ifsc=fields["ifsc"],
                raw_ocr="synthetic test document",
                evidence=evidence,
            )
            result = ExtractionResult(documents=record["documents"], claim=claim)
            return result, result.model_copy(deep=True)

    monkeypatch.setattr("evaluation.run.PatramEndpoint", FakePatramEndpoint)
    records = _load_records(dataset_dir, "test")
    records = [row for row in records if row["condition"] in {"clean", "missing_ppo"}]

    summary = asyncio.run(evaluate(records, dataset_dir, output_dir))

    assert summary["baseline"]["case_coverage"] == 1.0
    assert summary["system"]["case_coverage"] == 0.5
    assert summary["system"]["accepted_case_precision"] == 1.0
    assert summary["system"]["unsafe_accepts"] == 0
    assert summary["system_by_condition"]["clean"]["accepted_case_precision"] == 1.0
    assert summary["system_by_condition"]["missing_ppo"]["case_decision_accuracy"] == 1.0
    assert (output_dir / "summary.json").is_file()
    assert len((output_dir / "per_example.jsonl").read_text(encoding="utf-8").splitlines()) == 2
