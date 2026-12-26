import asyncio
import json

import httpx
import pytest

from app.ai_providers import (
    ColabAnalyzeAdapter,
    PageImage,
    PatramEndpoint,
    PatramProviderError,
    ask_openai,
    create_patram_provider,
    normalize_endpoint_url,
    parse_extraction,
)


VALID_OUTPUT = {
    "documents": ["claim_form", "death_certificate", "ppo", "identity", "bank"],
    "claim": {
        "claimant_name": "Synthetic Claimant",
        "relationship": "spouse",
        "claim_date": "2025-06-10",
        "deceased_name": "Synthetic Pensioner",
        "death_date": "2025-01-20",
        "registration_number": "SYN-001",
        "dob": "1965-03-12",
        "ppo_number": "SYN-PPO-001",
        "pension_amount": "25000",
        "account_number": "123456789012",
        "ifsc": "SBIN0001234",
        "raw_ocr": "Synthetic test document only",
        "evidence": {
            name: {
                "page_number": 1,
                "confidence": 0.95,
                "source_bbox": [10, 20, 100, 40],
            }
            for name in (
                "claimant_name", "deceased_name", "death_date", "ppo_number",
                "pension_amount", "account_number", "ifsc",
            )
        },
    },
}


def test_parse_structured_extraction_and_fenced_json():
    parsed = parse_extraction(f"```json\n{json.dumps(VALID_OUTPUT)}\n```")
    assert parsed.documents == VALID_OUTPUT["documents"]
    assert parsed.claim.evidence["ppo_number"].page_number == 1


def test_rejects_invalid_confidence_and_non_json():
    with pytest.raises(ValueError):
        parse_extraction("No structured answer")

    invalid = json.loads(json.dumps(VALID_OUTPUT))
    invalid["claim"]["evidence"]["ppo_number"]["confidence"] = 2
    with pytest.raises(ValueError):
        parse_extraction(json.dumps(invalid))


@pytest.mark.parametrize(
    ("configured_url", "expected_url"),
    [
        ("https://endpoint.example", "https://endpoint.example/v1"),
        ("https://endpoint.example/v1/", "https://endpoint.example/v1"),
        (
            "https://endpoint.example/v1/chat/completions",
            "https://endpoint.example/v1",
        ),
    ],
)
def test_normalizes_hugging_face_endpoint_base_url(configured_url, expected_url):
    assert normalize_endpoint_url(configured_url) == expected_url


def test_rejects_invalid_endpoint_url():
    with pytest.raises(ValueError, match="absolute HTTP"):
        normalize_endpoint_url("not a URL")


@pytest.mark.parametrize(
    "wrong_url",
    [
        "https://endpoints.huggingface.co/user/endpoints/dedicated",
        "https://huggingface.co/bharatgenai/Patram1.5-7B",
        "https://playground.bharatgen.com/vision",
    ],
)
def test_rejects_management_model_and_playground_urls(wrong_url):
    with pytest.raises(ValueError, match="not inference"):
        normalize_endpoint_url(wrong_url)


def test_patram_runs_two_distinct_image_prompts(monkeypatch):
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(VALID_OUTPUT)}}]}

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return exc_type is None and exc_value is None and traceback is None

        async def post(self, url, headers, json):
            calls.append({"url": url, "headers": headers, "payload": json})
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = PatramEndpoint(
        "https://endpoint.example/v1",
        "synthetic-test-token",
        "patram-test",
    )
    async def run():
        return await provider.extract_passes([
            PageImage(1, "image/jpeg", b"synthetic image bytes"),
        ])

    result1, result2 = asyncio.run(run())

    assert result1.claim.ppo_number == result2.claim.ppo_number == "SYN-PPO-001"
    assert len(calls) == 2
    assert calls[0]["url"] == "https://endpoint.example/v1/chat/completions"
    assert calls[0]["headers"]["Authorization"] == "Bearer synthetic-test-token"
    assert calls[0]["payload"]["messages"][0]["content"][0]["text"] != \
        calls[1]["payload"]["messages"][0]["content"][0]["text"]
    assert calls[0]["payload"]["messages"][0]["content"][1]["type"] == "image_url"


def test_provider_surfaces_safe_http_status_without_endpoint_or_token(monkeypatch):
    secret = "do-not-show-this-token"
    request = httpx.Request(
        "POST",
        f"https://endpoint.example/v1/chat/completions?token={secret}",
    )
    response = httpx.Response(404, request=request)

    class FakeResponse:
        def raise_for_status(self):
            raise httpx.HTTPStatusError("provider detail", request=request, response=response)

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return exc_type is None and exc_value is None and traceback is None

        async def post(self, url, headers, json):
            assert url == "https://endpoint.example/v1/chat/completions"
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = PatramEndpoint(
        "https://endpoint.example",
        secret,
        "patram-test",
    )

    with pytest.raises(PatramProviderError) as raised:
        asyncio.run(provider._extract("synthetic prompt", [PageImage(1, "image/jpeg", b"fake image")]))

    assert "HTTP 404" in str(raised.value)
    assert "model-page or Playground URL" in str(raised.value)
    assert secret not in str(raised.value)
    assert "endpoint.example" not in str(raised.value)


def test_provider_explains_redirected_space_embed_route(monkeypatch):
    request = httpx.Request("POST", "https://synthetic.test/api/predict/v1/chat/completions")
    response = httpx.Response(308, request=request, headers={"Location": "https://huggingface.co/spaces"})

    class FakeResponse:
        def raise_for_status(self):
            raise httpx.HTTPStatusError("redirect", request=request, response=response)

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def post(self, url, headers, json):
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = PatramEndpoint("https://synthetic.test/api/predict", "", "synthetic-model")

    with pytest.raises(PatramProviderError) as raised:
        asyncio.run(provider._extract("synthetic prompt", [PageImage(1, "image/jpeg", b"synthetic")]))

    message = str(raised.value)
    assert "HTTP 308" in message
    assert "redirected the API request" in message
    assert "Space embed or api/predict URL" in message


def test_provider_accepts_text_blocks_in_compatible_completion_response(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": [
                {"type": "text", "text": json.dumps(VALID_OUTPUT)},
            ]}}]}

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return exc_type is None and exc_value is None and traceback is None

        async def post(self, url, headers, json):
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    provider = PatramEndpoint("https://endpoint.example/v1", "", "patram-test")

    result = asyncio.run(provider._extract("synthetic prompt", [PageImage(1, "image/jpeg", b"fake image")]))

    assert result.claim.ppo_number == "SYN-PPO-001"


def test_colab_analyze_adapter_sends_prompt_and_rejects_upload_acknowledgement(monkeypatch):
    calls = []

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "filename": "synthetic.png",
                "width": 10,
                "height": 10,
                "message": "Image received successfully",
            }

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def post(self, url, headers, data, files):
            calls.append({"url": url, "headers": headers, "data": data, "files": files})
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    adapter = ColabAnalyzeAdapter(
        "https://colab-tunnel.example",
        "/documents/upload",
        "synthetic-token",
        "bharatgenai/Patram1.5-7B",
    )

    with pytest.raises(PatramProviderError, match="acknowledged or accepted the upload"):
        asyncio.run(adapter._extract("synthetic prompt", [PageImage(2, "image/jpeg", b"synthetic")]))

    assert calls[0]["url"] == "https://colab-tunnel.example/documents/upload"
    assert calls[0]["headers"]["Authorization"] == "Bearer synthetic-token"
    assert calls[0]["data"]["prompt"].startswith("synthetic prompt")
    assert calls[0]["data"]["page_number"] == "2"
    assert calls[0]["files"]["file"][0] == "page-2.jpg"


def test_provider_factory_selects_colab_adapter_for_custom_route():
    provider = create_patram_provider(
        "https://colab-tunnel.example",
        "/documents/upload",
        "",
        "bharatgenai/Patram1.5-7B",
    )

    assert isinstance(provider, ColabAnalyzeAdapter)
    assert provider.inference_path == "/documents/upload"


def test_colab_adapter_parses_structured_response_and_uses_actual_page_number(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return VALID_OUTPUT

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def post(self, url, headers, data, files):
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    adapter = ColabAnalyzeAdapter(
        "https://colab-tunnel.example",
        "/documents/upload",
        "",
        "bharatgenai/Patram1.5-7B",
    )

    result = asyncio.run(adapter._extract("synthetic prompt", [PageImage(4, "image/jpeg", b"synthetic")]))

    assert result.claim.ppo_number == "SYN-PPO-001"
    assert result.claim.evidence["ppo_number"].page_number == 4


def test_colab_adapter_abstains_on_conflicting_values_across_pages(monkeypatch):
    class FakeResponse:
        def __init__(self, result):
            self.result = result

        def raise_for_status(self):
            return None

        def json(self):
            return self.result

    results = [json.loads(json.dumps(VALID_OUTPUT)), json.loads(json.dumps(VALID_OUTPUT))]
    results[1]["claim"]["ppo_number"] = "SYN-PPO-CONFLICT"

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

        async def post(self, url, headers, data, files):
            return FakeResponse(results.pop(0))

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    adapter = ColabAnalyzeAdapter(
        "https://colab-tunnel.example",
        "/documents/upload",
        "",
        "bharatgenai/Patram1.5-7B",
    )

    merged = asyncio.run(adapter._extract(
        "synthetic prompt",
        [PageImage(1, "image/jpeg", b"page one"), PageImage(2, "image/jpeg", b"page two")],
    ))

    assert merged.claim.ppo_number is None
    assert "ppo_number" not in merged.claim.evidence


def test_openai_reviewer_uses_server_side_key_and_only_passed_evidence(monkeypatch):
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Review rule R-002 with a human."}}]}

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return exc_type is None and exc_value is None and traceback is None

        async def post(self, url, headers, json):
            calls.append({"url": url, "headers": headers, "payload": json})
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    async def run():
        return await ask_openai(
            api_key="synthetic-test-api-key",
            model="test-chat-model",
            question="Explain failed rules",
            evidence={"rules": [{"id": "R-002", "passed": False}]},
        )

    assert asyncio.run(run()) == "Review rule R-002 with a human."
    assert calls[0]["headers"]["Authorization"] == "Bearer synthetic-test-api-key"
    serialized_request = json.dumps(calls[0]["payload"])
    assert "raw_ocr" not in serialized_request
    assert "synthetic-test-api-key" not in serialized_request
