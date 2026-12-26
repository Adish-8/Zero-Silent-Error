from io import BytesIO

from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from app.ai_providers import PageImage
from app.main import app, cases
from app.models import ClaimData, ExtractionResult, FieldEvidence


client = TestClient(app)


def setup_function():
    cases.clear()
    client.cookies.clear()
    login = client.post("/auth/login", json={"username": "admin", "password": "admin1234"})
    assert login.status_code == 200


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_production_mutations_require_the_configured_origin(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PUBLIC_APP_ORIGIN", "https://bharatdoc.example.com")

    blocked = client.post("/auth/logout", headers={"Origin": "https://attacker.example"})
    allowed = client.post(
        "/auth/logout",
        headers={"Origin": "https://bharatdoc.example.com"},
    )

    assert blocked.status_code == 403
    assert allowed.status_code == 200


def test_evaluate_clean_case_end_to_end():
    response = client.post(
        "/cases/evaluate",
        json={"case_id": "integration-clean", "scenario": "clean"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "integration-clean"
    assert body["status"] == "ACCEPT"
    assert body["risk_level"] == "low"
    assert len(body["rules"]) == 7


def test_missing_document_abstains():
    response = client.post(
        "/cases/evaluate",
        json={"case_id": "integration-missing", "scenario": "missing"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ABSTAIN"


def test_review_override_is_audited():
    client.post(
        "/cases/evaluate",
        json={"case_id": "integration-review", "scenario": "mismatch"},
    )
    response = client.post(
        "/cases/integration-review/review",
        json={
            "reviewer_id": "synthetic-reviewer",
            "reason": "Synthetic documents manually reconciled",
            "new_value": "ACCEPT",
        },
    )
    assert response.status_code == 200
    audit = response.json()["audit"]
    assert audit[-1]["reviewer_id"] == "synthetic-reviewer"
    assert audit[-1]["old_value"] == "SEND_FOR_REVIEW"
    assert audit[-1]["new_value"] == "ACCEPT"
    assert response.json()["status"] == "ACCEPT"


def test_request_reupload_keeps_three_state_contract():
    client.post(
        "/cases/evaluate",
        json={"case_id": "integration-reupload", "scenario": "clean"},
    )
    response = client.post(
        "/cases/integration-reupload/review",
        json={
            "reviewer_id": "synthetic-reviewer",
            "reason": "Please provide a clearer synthetic scan",
            "new_value": "SEND_FOR_REVIEW",
            "action": "REQUEST_REUPLOAD",
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "SEND_FOR_REVIEW"
    assert response.json()["audit"][-1]["action"] == "REQUEST_REUPLOAD"


def test_status_filter_and_unknown_case():
    client.post("/cases/evaluate", json={"case_id": "a", "scenario": "clean"})
    client.post("/cases/evaluate", json={"case_id": "b", "scenario": "missing"})

    accepted = client.get("/cases", params={"status": "ACCEPT"})
    missing = client.get("/cases/unknown")
    assert accepted.status_code == 200
    assert [case["id"] for case in accepted.json()] == ["a"]
    assert missing.status_code == 404


def test_upload_rejects_invalid_mime():
    response = client.post(
        "/cases/upload",
        files={"file": ("claim.txt", b"not a document", "text/plain")},
    )
    assert response.status_code == 415


def test_document_upload_accepts_tiff_and_normalizes_it_before_patram(monkeypatch):
    from app.ai_providers import PatramProviderError

    monkeypatch.setenv("HF_ENDPOINT_URL", "https://synthetic.test")

    class FailingProvider:
        async def extract_passes(self, pages: list[PageImage]):
            assert len(pages) == 1
            assert pages[0].mime_type == "image/jpeg"
            raise PatramProviderError("Synthetic provider stop")

    monkeypatch.setattr("app.main.create_patram_provider", lambda **_kwargs: FailingProvider())
    contents = BytesIO()
    Image.new("RGB", (80, 60), "white").save(contents, format="TIFF")

    response = client.post(
        "/documents/upload",
        files={"file": ("synthetic-scan.tiff", contents.getvalue(), "image/tiff")},
    )

    assert response.status_code == 502
    assert "Synthetic provider stop" in response.json()["detail"]
    assert cases == {}


def test_upload_requires_real_patram_endpoint_instead_of_demo_fallback(monkeypatch):
    monkeypatch.setenv("HF_ENDPOINT_URL", "")
    image = Image.new("RGB", (80, 60), "white")
    contents = BytesIO()
    image.save(contents, format="PNG")
    response = client.post(
        "/cases/upload",
        files={"file": ("claim.png", contents.getvalue(), "image/png")},
    )
    assert response.status_code == 503
    assert "Patram is not configured" in response.json()["detail"]
    assert cases == {}


def test_synthetic_image_upload_runs_patram_dual_pass_and_returns_citations(monkeypatch):
    monkeypatch.setenv("HF_ENDPOINT_URL", "https://synthetic.test/v1")
    evidence = {
        name: FieldEvidence(page_number=1, confidence=0.95, source_bbox=[10, 20, 100, 40])
        for name in (
            "claimant_name", "deceased_name", "death_date", "ppo_number",
            "pension_amount", "account_number", "ifsc",
        )
    }
    claim = ClaimData(
        claimant_name="Synthetic Claimant",
        deceased_name="Synthetic Pensioner",
        claim_date="2025-06-10",
        death_date="2025-01-20",
        dob="1965-03-12",
        ppo_number="SYN-PPO-001",
        pension_amount="25000",
        account_number="123456789012",
        ifsc="SBIN0001234",
        raw_ocr="Synthetic test data",
        evidence=evidence,
    )
    extraction = ExtractionResult(
        documents=["claim_form", "death_certificate", "ppo", "identity", "bank"],
        claim=claim,
    )

    class FakePatramEndpoint:
        def __init__(self, endpoint_url: str, token: str, model_id: str, timeout: float):
            self.endpoint_url = endpoint_url
            self.token = token
            self.model_id = model_id
            self.timeout = timeout

        async def extract_passes(self, pages: list[PageImage]):
            assert self.endpoint_url == "https://synthetic.test/v1"
            assert self.model_id == "bharatgenai/Patram1.5-7B"
            assert self.timeout == 120
            assert len(pages) == 1
            assert pages[0].mime_type == "image/jpeg"
            return extraction, extraction.model_copy(deep=True)

    def fake_factory(endpoint_url, inference_path, token, model_id, timeout):
        assert inference_path == "/v1/chat/completions"
        return FakePatramEndpoint(endpoint_url, token, model_id, timeout)

    monkeypatch.setattr("app.main.create_patram_provider", fake_factory)
    image = Image.new("RGB", (800, 1000), "white")
    draw = ImageDraw.Draw(image)
    for y in range(80, 900, 60):
        draw.rectangle((60, y, 740, y + 5), fill="black")
    contents = BytesIO()
    image.save(contents, format="PNG")

    response = client.post(
        "/documents/upload",
        files={"file": ("synthetic-claim.png", contents.getvalue(), "image/png")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model_version"] == "bharatgenai/Patram1.5-7B"
    assert body["prompt_version"] == "ocr3-structured-dual-v1"
    assert body["status"] == "ACCEPT"
    assert body["possible_duplicate_upload"] is False
    assert body["fields"]["ppo_number"]["page_number"] == 1
    assert body["fields"]["ppo_number"]["source_bbox"] == [10, 20, 100, 40]

    repeated = client.post(
        "/documents/upload",
        files={"file": ("synthetic-claim-again.png", contents.getvalue(), "image/png")},
    )
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["possible_duplicate_upload"] is True
    assert repeated.json()["status"] == "SEND_FOR_REVIEW"
    assert any(rule["rule_id"] == "R-009" for rule in repeated.json()["rules"])


def test_upload_returns_safe_actionable_provider_failure(monkeypatch):
    from app.ai_providers import PatramProviderError

    monkeypatch.setenv("HF_ENDPOINT_URL", "https://synthetic.test")

    class FailedPatramEndpoint:
        def __init__(self, endpoint_url: str, token: str, model_id: str, timeout: float):
            pass

        async def extract_passes(self, pages: list[PageImage]):
            raise PatramProviderError(
                "Patram endpoint returned HTTP 404. Endpoint route not found; configure the deployed API base URL."
            )

    monkeypatch.setattr(
        "app.main.create_patram_provider",
        lambda **_kwargs: FailedPatramEndpoint("", "", "", 0),
    )
    image = Image.new("RGB", (300, 400), "white")
    contents = BytesIO()
    image.save(contents, format="PNG")

    response = client.post(
        "/cases/upload",
        files={"file": ("synthetic-error-test.png", contents.getvalue(), "image/png")},
    )

    assert response.status_code == 502
    assert "HTTP 404" in response.json()["detail"]
    assert "no decision was created" in response.json()["detail"]
    assert cases == {}


def test_upload_rejects_hugging_face_management_url_before_network_call(monkeypatch):
    monkeypatch.setenv(
        "HF_ENDPOINT_URL",
        "https://endpoints.huggingface.co/ADY786/endpoints/dedicated",
    )
    image = Image.new("RGB", (300, 400), "white")
    contents = BytesIO()
    image.save(contents, format="PNG")

    response = client.post(
        "/cases/upload",
        files={"file": ("synthetic-url-test.png", contents.getvalue(), "image/png")},
    )

    assert response.status_code == 503
    assert "management/model page or Playground, not inference" in response.json()["detail"]
    assert "serving URL from the running endpoint details" in response.json()["detail"]
    assert cases == {}


def test_demo_auth_roles_and_user_case_isolation():
    client.cookies.clear()
    invalid = client.post("/auth/login", json={"username": "user", "password": "wrong"})
    assert invalid.status_code == 401

    user_login = client.post("/auth/login", json={"username": "user", "password": "demo1234"})
    assert user_login.status_code == 200
    assert user_login.json()["role"] == "user"

    own = client.post("/cases/evaluate", json={"case_id": "user-own", "scenario": "clean"})
    assert own.status_code == 200
    assert own.json()["owner_id"] == "user"

    denied_review = client.post(
        "/cases/user-own/review",
        json={"reviewer_id": "user", "reason": "Should be denied", "new_value": "ACCEPT"},
    )
    assert denied_review.status_code == 403

    client.cookies.clear()
    me = client.get("/auth/me")
    assert me.status_code == 401


def test_local_assistant_requires_admin_and_case_access():
    client.post("/cases/evaluate", json={"case_id": "assistant-case", "scenario": "clean"})
    client.cookies.clear()
    client.post("/auth/login", json={"username": "user", "password": "demo1234"})
    response = client.post(
        "/cases/assistant-case/assistant",
        json={"question": "Explain the failed rules"},
    )
    assert response.status_code == 403
