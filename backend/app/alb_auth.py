from functools import lru_cache
import time
from typing import Any
import uuid

import httpx
import jwt
from fastapi import HTTPException, Request

from .settings import setting


def current_alb_user(request: Request) -> dict[str, str]:
    token = request.headers.get("x-amzn-oidc-data")
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "ES256":
            raise ValueError("Invalid ALB signing algorithm.")
        raw_key_id = header.get("kid")
        if not isinstance(raw_key_id, str):
            raise ValueError("Invalid ALB signing key identifier.")
        key_id = str(uuid.UUID(raw_key_id))
        claims = jwt.decode(
            token,
            _load_signing_key(setting("AWS_REGION"), key_id),
            algorithms=["ES256"],
            options={"verify_aud": False, "verify_exp": False, "require": ["sub"]},
        )
        expires_at = header.get("exp")
        if type(expires_at) is not int or expires_at <= int(time.time()):
            raise ValueError("ALB identity token has expired.")
    except (jwt.PyJWTError, ValueError, httpx.HTTPError):
        raise HTTPException(401, "Load balancer identity could not be verified") from None

    if header.get("signer") != setting("ALB_ARN"):
        raise HTTPException(401, "Identity token was issued by an untrusted load balancer")
    if header.get("client") != setting("COGNITO_CLIENT_ID"):
        raise HTTPException(401, "Identity token was issued for a different application")
    if header.get("iss") != setting("COGNITO_ISSUER_URL"):
        raise HTTPException(401, "Identity token issuer is not trusted")

    role_claim = claims.get("custom:role")
    role = role_claim if isinstance(role_claim, str) and role_claim in {"admin", "user"} else "user"
    username = claims.get("cognito:username") or claims.get("email") or claims["sub"]
    display_name = claims.get("name") or claims.get("preferred_username") or username
    return {
        "username": str(username),
        "role": role,
        "name": str(display_name),
    }


@lru_cache(maxsize=32)
def _load_signing_key(region: str, key_id: str) -> Any:
    if not region or not region.replace("-", "").isalnum():
        raise ValueError("AWS_REGION is required to validate load balancer identity.")
    url = f"https://public-keys.auth.elb.{region}.amazonaws.com/{key_id}"
    with httpx.Client(timeout=5) as client:
        response = client.get(url)
        response.raise_for_status()
    return response.text
