import time
import uuid

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from starlette.requests import Request

from app.alb_auth import current_alb_user
from app.database import Base, CaseRepository
from app.extraction import extract_demo
from app.main import build_case


def _request_with_alb_token(token: str) -> Request:
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/api/auth/me",
        "raw_path": b"/api/auth/me",
        "query_string": b"",
        "headers": [(b"x-amzn-oidc-data", token.encode())],
        "server": ("testserver", 80),
        "client": ("testclient", 12345),
        "scheme": "http",
    })


def test_case_repository_persists_case_payload_and_updates_status(tmp_path):
    database_path = tmp_path / "cases.sqlite"
    repository = CaseRepository(f"sqlite:///{database_path}")
    Base.metadata.create_all(repository._engine)
    documents, first, second, blur, skew = extract_demo("clean.pdf")
    case = build_case("persistent-case", "synthetic-user", documents, first, second, blur, skew)

    repository[case.id] = case
    reopened = CaseRepository(f"sqlite:///{database_path}")
    loaded = reopened[case.id]
    loaded.status = "SEND_FOR_REVIEW"
    reopened[loaded.id] = loaded

    assert reopened.persistent
    assert len(reopened) == 1
    assert reopened["persistent-case"].status == "SEND_FOR_REVIEW"
    assert reopened.values()[0].owner_id == "synthetic-user"
    assert reopened.ping()


def test_case_repository_persists_per_user_upload_bloom_filter(tmp_path):
    database_path = tmp_path / "upload-dedupe.sqlite"
    repository = CaseRepository(f"sqlite:///{database_path}")
    Base.metadata.create_all(repository._engine)
    fingerprint = b"synthetic-image-sha256"

    assert repository.register_upload("synthetic-user", fingerprint) is False
    reopened = CaseRepository(f"sqlite:///{database_path}")

    assert reopened.register_upload("synthetic-user", fingerprint) is True
    assert reopened.register_upload("another-synthetic-user", fingerprint) is False


def test_alb_auth_validates_signature_issuer_client_and_maps_admin_group(monkeypatch):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("ALB_ARN", "arn:aws:elasticloadbalancing:ap-south-1:123:loadbalancer/app/test/abc")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "synthetic-client")
    monkeypatch.setenv("COGNITO_ISSUER_URL", "https://cognito-idp.ap-south-1.amazonaws.com/pool")
    monkeypatch.setattr("app.alb_auth._load_signing_key", lambda _region, _key_id: public_key)
    token = jwt.encode(
        {
            "sub": "synthetic-subject",
            "email": "synthetic-admin@example.test",
            "custom:role": "admin",
            "name": "Synthetic Reviewer",
        },
        private_key,
        algorithm="ES256",
        headers={
            "kid": str(uuid.uuid4()),
            "exp": int(time.time()) + 60,
            "signer": "arn:aws:elasticloadbalancing:ap-south-1:123:loadbalancer/app/test/abc",
            "client": "synthetic-client",
            "iss": "https://cognito-idp.ap-south-1.amazonaws.com/pool",
        },
    )

    user = current_alb_user(_request_with_alb_token(token))

    assert user == {
        "username": "synthetic-admin@example.test",
        "role": "admin",
        "name": "Synthetic Reviewer",
    }


def test_alb_auth_rejects_untrusted_signer(monkeypatch):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("ALB_ARN", "arn:aws:elasticloadbalancing:ap-south-1:123:loadbalancer/app/expected/abc")
    monkeypatch.setenv("COGNITO_CLIENT_ID", "synthetic-client")
    monkeypatch.setenv("COGNITO_ISSUER_URL", "https://issuer.example/pool")
    monkeypatch.setattr("app.alb_auth._load_signing_key", lambda _region, _key_id: public_key)
    token = jwt.encode(
        {
            "sub": "synthetic-subject",
            "custom:role": "user",
        },
        private_key,
        algorithm="ES256",
        headers={
            "kid": str(uuid.uuid4()),
            "exp": int(time.time()) + 60,
            "signer": "arn:aws:elasticloadbalancing:ap-south-1:123:loadbalancer/app/untrusted/abc",
            "client": "synthetic-client",
            "iss": "https://issuer.example/pool",
        },
    )

    try:
        current_alb_user(_request_with_alb_token(token))
    except HTTPException as error:
        assert error.status_code == 401
        assert "untrusted load balancer" in error.detail
    else:
        raise AssertionError("Untrusted ALB token signer was accepted.")
