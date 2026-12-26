import argparse
import asyncio
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.ai_providers import PatramEndpoint
from app.document_images import pages_from_upload, quality_metrics
from app.main import build_extraction_case
from app.settings import setting

from .metrics import score_predictions, values_equal
from .synthetic_dataset import FIELD_NAMES


def _load_records(dataset_dir: Path, split: str) -> list[dict[str, Any]]:
    metadata_path = dataset_dir / "metadata.json"
    manifest_path = dataset_dir / "manifest.jsonl"
    if not metadata_path.is_file() or not manifest_path.is_file():
        raise ValueError("Dataset is missing metadata.json or manifest.jsonl; generate it first.")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("dataset_id") != "bharatdoc-synthetic-visual-v1":
        raise ValueError("Only the generated synthetic evaluation dataset is accepted.")

    records = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("data_source") != "synthetic":
            raise ValueError("Evaluation accepts synthetic data only.")
        if record.get("split") == split:
            document_path = (dataset_dir / record["document_path"]).resolve()
            if not document_path.is_relative_to(dataset_dir.resolve()):
                raise ValueError("Dataset manifest contains a document path outside its directory.")
            if not document_path.is_file():
                raise ValueError(f"Dataset document is missing for {record.get('case_id', 'unknown case')}.")
            records.append(record)
    if not records:
        raise ValueError(f"No records found for split {split!r}.")
    return records


async def evaluate(
    records: list[dict[str, Any]],
    dataset_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    endpoint_url = setting("HF_ENDPOINT_URL").rstrip("/")
    parsed_endpoint = urlparse(endpoint_url)
    if parsed_endpoint.scheme != "https" or not parsed_endpoint.netloc or not parsed_endpoint.path.rstrip("/").endswith("/v1"):
        raise ValueError("HF_ENDPOINT_URL must be an HTTPS OpenAI-compatible base URL ending in /v1.")
    model_id = setting("HF_MODEL_ID", "bharatgenai/Patram1.5-7B")
    provider = PatramEndpoint(
        endpoint_url=endpoint_url,
        token=setting("HF_TOKEN"),
        model_id=model_id,
        timeout=float(setting("HF_TIMEOUT_SECONDS", "120")),
    )

    baseline_predictions: list[dict[str, Any]] = []
    system_predictions: list[dict[str, Any]] = []
    examples: list[dict[str, Any]] = []

    for position, record in enumerate(records, start=1):
        document_path = (dataset_dir / record["document_path"]).resolve()
        contents = document_path.read_bytes()
        pages = pages_from_upload(contents, is_pdf=True)
        blur_variance, skew_angle = quality_metrics(pages)
        try:
            pass1, pass2 = await provider.extract_passes(pages)
        except (RuntimeError, ValueError) as error:
            raise RuntimeError(
                f"Patram evaluation failed on {record['case_id']} ({type(error).__name__}); "
                "no metrics were written."
            ) from error

        baseline_predictions.append({
            "status": "ACCEPT",
            "documents": pass1.documents,
            "fields": {name: getattr(pass1.claim, name) for name in FIELD_NAMES},
        })

        system_case = build_extraction_case(
            case_id=record["case_id"],
            owner_id="synthetic-evaluation",
            first=pass1,
            second=pass2,
            blur=blur_variance,
            skew=skew_angle,
            model_version=model_id,
            prompt_version="ocr3-structured-dual-v1",
        )
        system_predictions.append({
            "status": system_case.status,
            "documents": system_case.documents,
            "fields": {name: getattr(system_case.pass1, name) for name in FIELD_NAMES},
        })
        baseline_fields = {name: getattr(pass1.claim, name) for name in FIELD_NAMES}
        system_fields = {name: getattr(system_case.pass1, name) for name in FIELD_NAMES}
        ambiguous_fields = set(record.get("ambiguous_fields", []))
        examples.append({
            "case_id": record["case_id"],
            "condition": record["condition"],
            "expected_status": record["expected_status"],
            "baseline_status": "ACCEPT",
            "system_status": system_case.status,
            "expected_fields": record["fields"],
            "baseline_fields": baseline_fields,
            "system_fields": system_fields,
            "ambiguous_fields_excluded_from_field_scores": sorted(ambiguous_fields),
            "baseline_documents": sorted(set(pass1.documents)),
            "expected_documents": sorted(record["documents"]),
            "system_documents": system_case.documents,
            "baseline_cited_fields": sorted(
                name for name in FIELD_NAMES
                if name in pass1.claim.evidence
                and pass1.claim.evidence[name].page_number >= 1
            ),
            "system_cited_fields": sorted(
                name for name in FIELD_NAMES
                if name in system_case.pass1.evidence
                and system_case.pass1.evidence[name].page_number >= 1
            ),
            "baseline_field_matches": {
                name: name in ambiguous_fields
                or values_equal(baseline_fields[name], record["fields"].get(name))
                for name in FIELD_NAMES
            },
            "system_field_matches": {
                name: name in ambiguous_fields
                or values_equal(system_fields[name], record["fields"].get(name))
                for name in FIELD_NAMES
            },
            "system_rule_failures": [
                rule.rule_id for rule in system_case.rules if not rule.passed
            ],
            "blur_variance": round(blur_variance, 3),
            "skew_angle": round(skew_angle, 3),
        })
        print(f"Evaluated {position}/{len(records)} synthetic cases.")

    baseline_metrics = score_predictions(records, baseline_predictions, FIELD_NAMES)
    system_metrics = score_predictions(records, system_predictions, FIELD_NAMES)
    baseline_by_condition = _scores_by_condition(records, baseline_predictions)
    system_by_condition = _scores_by_condition(records, system_predictions)
    summary = {
        "dataset_id": "bharatdoc-synthetic-visual-v1",
        "split": records[0]["split"],
        "cases": len(records),
        "model_id": model_id,
        "baseline_definition": (
            "One first-pass structured Patram extraction; no quality, agreement, or deterministic gates."
        ),
        "system_definition": (
            "The same two Patram passes plus the application's R-001..R-008 decision gate."
        ),
        "baseline": baseline_metrics,
        "system": system_metrics,
        "baseline_by_condition": baseline_by_condition,
        "system_by_condition": system_by_condition,
        "delta": {
            "accepted_case_precision": _delta(
                system_metrics["accepted_case_precision"],
                baseline_metrics["accepted_case_precision"],
            ),
            "case_coverage": _delta(system_metrics["case_coverage"], baseline_metrics["case_coverage"]),
            "accepted_answer_precision": _delta(
                system_metrics["accepted_answer_precision"],
                baseline_metrics["accepted_answer_precision"],
            ),
            "accepted_answer_coverage": _delta(
                system_metrics["accepted_answer_coverage"],
                baseline_metrics["accepted_answer_coverage"],
            ),
        },
        "limitations": [
            "Synthetic stress data only; not a public benchmark result.",
            "The test split must not be used to tune rules or thresholds.",
            "The baseline and system use the same first Patram pass; the system adds an independent second pass and deterministic gates.",
            "No handwriting cases are included.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    with (output_dir / "per_example.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for example in examples:
            stream.write(json.dumps(example, sort_keys=True) + "\n")
    return summary


def _scores_by_condition(
    records: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    conditions = sorted({record["condition"] for record in records})
    scores = {}
    for condition in conditions:
        selected = [
            (record, prediction)
            for record, prediction in zip(records, predictions)
            if record["condition"] == condition
        ]
        scores[condition] = score_predictions(
            [record for record, _ in selected],
            [prediction for _, prediction in selected],
            FIELD_NAMES,
        )
    return scores


def _delta(system: float | None, baseline: float | None) -> float | None:
    if system is None or baseline is None:
        return None
    return round(system - baseline, 4)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare a single-pass Patram baseline with the BharatDoc gated pipeline."
    )
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "generated",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "results",
    )
    parser.add_argument("--split", choices=("development", "test"), default="test")
    args = parser.parse_args()
    records = _load_records(args.dataset_dir, args.split)
    summary = asyncio.run(evaluate(records, args.dataset_dir, args.output_dir))
    print(json.dumps({
        "split": summary["split"],
        "cases": summary["cases"],
        "baseline": summary["baseline"],
        "system": summary["system"],
        "results": str(args.output_dir.resolve()),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
