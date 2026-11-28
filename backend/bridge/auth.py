"""Bridge service JWT issuance and verification."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt
from dotenv import load_dotenv

load_dotenv()

_WEAK_PLACEHOLDERS = {
    "dev-secret",
    "secret",
    "changeme",
    "replace-me",
    "default-secret",
    "test-secret",
}


def _get_bridge_jwt_secret() -> str:
    secret = (os.getenv("JWT_SECRET") or os.getenv("BRIDGE_JWT_SECRET") or "").strip()
    if not secret or secret.lower() in _WEAK_PLACEHOLDERS or len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET (or BRIDGE_JWT_SECRET) must be set to a strong secret (>= 32 characters) and cannot use placeholder defaults."
        )
    return secret


def generate_bridge_token() -> str:
    secret = _get_bridge_jwt_secret()
    bridge_user_id = (os.getenv("BRIDGE_USER_ID") or "").strip()
    if not bridge_user_id:
        raise RuntimeError("BRIDGE_USER_ID must be configured.")

    now = datetime.now(timezone.utc)
    payload = {
        "id": bridge_user_id,
        "email": "bridge@internal.ai",
        "role": "admin",
        "iat": now,
        "exp": now + timedelta(hours=12),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def verify_bridge_token(token: str) -> Dict[str, Any]:
    secret = _get_bridge_jwt_secret()
    return jwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        options={"require": ["exp", "id", "role"]},
    )
