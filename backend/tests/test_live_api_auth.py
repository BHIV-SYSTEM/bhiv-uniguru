from __future__ import annotations

import base64
import json
import os
import uuid
import mongomock
import pytest
from fastapi import HTTPException
from starlette.requests import Request

os.environ["UNIGURU_API_AUTH_REQUIRED"] = "false"

from service import api
from service.auth_service import LocalAuthService


@pytest.fixture(autouse=True)
def mongo_auth_service(monkeypatch):
    database = mongomock.MongoClient()["test_api_auth"]
    monkeypatch.setattr(api, "auth_service", LocalAuthService(database=database))


def _request(token: str | None = None) -> Request:
    headers = [(b"authorization", f"Bearer {token}".encode())] if token else []
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": headers,
            "query_string": b"",
            "server": ("testserver", 80),
            "client": ("testclient", 1234),
            "scheme": "http",
        }
    )


def test_production_mode_does_not_crash_without_supabase(monkeypatch):
    """Verify that in production mode, startup succeeds without any Supabase credentials."""
    monkeypatch.setenv("UNIGURU_ENVIRONMENT", "production")
    monkeypatch.setenv("UNIGURU_CORS_ORIGINS", "https://uni-guru.vercel.app")
    assert api.auth_service.enabled is True


def test_api_signup_login_logout_flow():
    email = "integration_direct@uniguru.test"
    password = "strongPassword123"

    # 1. Signup
    signup_payload = {
        "name": "Integration User",
        "email": email,
        "password": password,
    }
    signup_res = api.user_signup(signup_payload)
    assert signup_res["success"] is True
    assert signup_res["email"] == email
    token = signup_res["token"]
    assert token

    # 2. Login
    login_payload = {
        "email": email,
        "password": password,
    }
    login_res = api.user_login(login_payload)
    assert login_res["email"] == email
    assert login_res["token"]

    # 3. Authenticated request using the token
    req = _request(token)
    user = api._require_user_identity(req)
    assert user["email"] == email

    # 4. Logout
    logout_res = api.user_logout(req)
    assert logout_res["status"] == "ok"


def test_login_rejects_incorrect_password_when_demo_mode_enabled(monkeypatch):
    monkeypatch.setattr(api, "_DEMO_AUTH_ENABLED", True)
    email = f"password-check-{uuid.uuid4().hex}@uniguru.test"
    password = "Correct-Horse-Battery-42!"
    api.user_signup({"name": "Password Check", "email": email, "password": password})

    login_result = api.user_login({"email": email, "password": password})
    assert login_result["email"] == email
    assert login_result["token"]

    with pytest.raises(HTTPException) as exc:
        api.user_login({"email": email, "password": "Definitely-Wrong-42!"})

    assert exc.value.status_code == 401

    with pytest.raises(HTTPException) as exc:
        api.user_login(
            {"email": f"unregistered-{uuid.uuid4().hex}@uniguru.test", "password": password}
        )

    assert exc.value.status_code == 401


def test_demo_mode_does_not_authenticate_guest_without_token(monkeypatch):
    monkeypatch.setattr(api, "_DEMO_AUTH_ENABLED", True)

    with pytest.raises(HTTPException) as exc:
        api.user_auth_status(_request())

    assert exc.value.status_code == 401


def test_demo_mode_does_not_report_failed_registration_as_success(monkeypatch):
    monkeypatch.setattr(api, "_DEMO_AUTH_ENABLED", True)

    def failed_signup(*_args):
        raise ValueError("Account could not be created")

    monkeypatch.setattr(api.auth_service, "signup_with_email", failed_signup)

    with pytest.raises(HTTPException) as exc:
        api.user_signup(
            {
                "name": "Registration Failure",
                "email": f"registration-failure-{uuid.uuid4().hex}@uniguru.test",
                "password": "Correct-Horse-Battery-42!",
            }
        )

    assert exc.value.status_code == 400


def test_api_google_oauth_callback():
    payload = {
        "sub": "google-test-sub-999",
        "email": "google_test_user@gmail.com",
        "name": "Google Test User",
    }
    b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    fake_token = f"eyJhbGciOiJSUzI1NiJ9.{b64}.sig"

    res = api.google_oauth_callback({"token": fake_token})
    assert res["user"]["email"] == "google_test_user@gmail.com"
    assert res["token"]
