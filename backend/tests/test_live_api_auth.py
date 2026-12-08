from __future__ import annotations

import base64
import hashlib
import json
import os
import uuid
from datetime import datetime, timedelta, timezone
import mongomock
import pytest
from fastapi import HTTPException
from starlette.requests import Request

os.environ["UNIGURU_API_AUTH_REQUIRED"] = "false"

from service import api
from service.auth_service import LocalAuthService


@pytest.fixture(autouse=True)
def mongo_auth_service(monkeypatch):
    database = mongomock.MongoClient()[f"test_api_auth_{uuid.uuid4().hex}"]
    monkeypatch.setattr(api, "auth_service", LocalAuthService(database=database))
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE_ENABLED", "false")
    monkeypatch.delenv("UNIGURU_TEMP_ACCESS_CODE", raising=False)
    with api._TEMP_ACCESS_CHALLENGES_LOCK:
        api._TEMP_ACCESS_CHALLENGES.clear()
        api._TEMP_ACCESS_FAILURES.clear()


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
    email = f"integration-direct-{uuid.uuid4().hex}@uniguru.test"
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


def test_temporary_access_code_gates_signup_and_email_login(monkeypatch):
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE_ENABLED", "true")
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE", "test-only-code")
    email = f"gated-{uuid.uuid4().hex}@uniguru.test"
    password = "Strong-Password-123!"

    api.auth_service._ensure_ready()
    existing_session_count = api.auth_service._database["sessions"].count_documents({})
    signup = api.user_signup({"name": "Gated User", "email": email, "password": password})
    assert signup["success"] is True
    assert signup["token"] is None
    assert api.auth_service._database["sessions"].count_documents({}) == existing_session_count

    pending = api.user_login({"email": email, "password": password})
    assert pending["requiresAccessCode"] is True
    assert "token" not in pending
    assert "test-only-code" not in repr(pending)
    assert api.auth_service._database["sessions"].count_documents({}) == existing_session_count

    with pytest.raises(HTTPException) as exc:
        api.user_access_code({"challenge": pending["challenge"], "code": "wrong"})
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unable to verify access code."
    assert "test-only-code" not in exc.value.detail
    assert api.auth_service._database["sessions"].count_documents({}) == existing_session_count

    authenticated = api.user_access_code(
        {"challenge": pending["challenge"], "code": "test-only-code"}
    )
    assert authenticated["token"]
    assert "test-only-code" not in repr(authenticated)
    assert api.auth_service.verify_token(authenticated["token"]) is not None
    assert api.auth_service._database["sessions"].count_documents({}) == existing_session_count + 1

    with pytest.raises(HTTPException) as exc:
        api.user_access_code(
            {"challenge": pending["challenge"], "code": "test-only-code"}
        )
    assert exc.value.status_code == 401


def test_temporary_access_code_gates_google_login(monkeypatch):
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE_ENABLED", "true")
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE", "google-test-code")
    identity = {
        "google_sub": "google-subject",
        "email": f"google-{uuid.uuid4().hex}@uniguru.test",
        "name": "Google Test",
    }
    session_issued = []

    monkeypatch.setattr(
        api.auth_service,
        "verify_google_identity",
        lambda _token: identity,
    )
    monkeypatch.setattr(
        api.auth_service,
        "login_with_google_identity",
        lambda verified_identity: (
            session_issued.append(verified_identity)
            or {
                "token": "issued-after-code",
                "user": {
                    "id": "google-user-id",
                    "email": identity["email"],
                    "name": identity["name"],
                },
            }
        ),
    )

    pending = api.google_oauth_callback({"token": "google-id-token"})
    assert pending["requiresAccessCode"] is True
    assert "token" not in pending
    assert not session_issued

    with pytest.raises(HTTPException):
        api.user_access_code({"challenge": pending["challenge"], "code": "incorrect"})
    assert not session_issued

    authenticated = api.user_access_code(
        {"challenge": pending["challenge"], "code": "google-test-code"}
    )
    assert authenticated["token"] == "issued-after-code"
    assert session_issued == [identity]
    assert "google-test-code" not in repr(authenticated)


def test_temporary_access_code_limits_failures_across_challenges(monkeypatch):
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE_ENABLED", "true")
    monkeypatch.setenv("UNIGURU_TEMP_ACCESS_CODE", "limited-test-code")
    email = f"limited-{uuid.uuid4().hex}@uniguru.test"
    password = "Strong-Password-123!"
    api.auth_service.signup_with_email(email, password, "Limited User", issue_session=False)

    for _ in range(api._TEMP_ACCESS_CHALLENGE_MAX_ATTEMPTS):
        pending = api.user_login({"email": email, "password": password})
        with pytest.raises(HTTPException) as exc:
            api.user_access_code({"challenge": pending["challenge"], "code": "incorrect"})
        assert exc.value.status_code == 401

    pending = api.user_login({"email": email, "password": password})
    with pytest.raises(HTTPException) as exc:
        api.user_access_code(
            {"challenge": pending["challenge"], "code": "limited-test-code"}
        )
    assert exc.value.status_code == 401
    assert exc.value.detail == "Unable to verify access code."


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


def _configure_reset_email(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "no-reply@example.test")
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    monkeypatch.delenv("PASSWORD_RESET_URL", raising=False)


def test_forgot_password_is_generic_and_stores_only_hashed_token(monkeypatch):
    _configure_reset_email(monkeypatch)
    email = f"reset-{uuid.uuid4().hex}@uniguru.test"
    api.user_signup(
        {"name": "Reset User", "email": email, "password": "StrongPassword-123!"}
    )
    sent = []
    monkeypatch.setattr(
        api, "_send_password_reset_email", lambda address, token: sent.append((address, token))
    )

    registered_response = api.user_forgot_password({"email": email})
    unknown_response = api.user_forgot_password(
        {"email": f"unknown-{uuid.uuid4().hex}@uniguru.test"}
    )
    cooldown_response = api.user_forgot_password({"email": email})

    assert registered_response == unknown_response == cooldown_response
    assert len(sent) == 1
    assert sent[0][0] == email
    token = sent[0][1]
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    token_record = api.auth_service._database["password_reset_tokens"].find_one(
        {"_id": token_hash}
    )
    assert token_record is not None
    assert token not in repr(token_record)
    assert token_record["expires_at"] - token_record["created_at"] == timedelta(
        minutes=30
    )
    assert api._rate_limit_rule_for_path("/user/forgot-password") == (
        "password_reset",
        api._PASSWORD_RESET_RATE_LIMIT_MAX_REQUESTS,
    )


def test_access_code_endpoint_has_tight_rate_limit():
    assert api._rate_limit_rule_for_path("/user/access-code") == (
        "access_code",
        api._ACCESS_CODE_RATE_LIMIT_MAX_REQUESTS,
    )


def test_forgot_password_reports_missing_smtp_configuration_for_all_emails(monkeypatch):
    email = f"configured-{uuid.uuid4().hex}@uniguru.test"
    api.user_signup(
        {"name": "Reset User", "email": email, "password": "StrongPassword-123!"}
    )
    for variable in ("SMTP_HOST", "SMTP_FROM_EMAIL", "SMTP_USERNAME", "SMTP_PASSWORD"):
        monkeypatch.delenv(variable, raising=False)

    errors = []
    for requested_email in (email, f"unknown-{uuid.uuid4().hex}@uniguru.test"):
        with pytest.raises(HTTPException) as exc:
            api.user_forgot_password({"email": requested_email})
        errors.append((exc.value.status_code, exc.value.detail))

    assert errors[0] == errors[1]
    assert errors[0][0] == 503
    assert "SMTP_HOST" in errors[0][1]
    assert api.auth_service._database["password_reset_tokens"].count_documents({}) == 0


def test_password_reset_rejects_invalid_expired_and_reused_tokens(monkeypatch):
    _configure_reset_email(monkeypatch)
    sent = []
    monkeypatch.setattr(
        api, "_send_password_reset_email", lambda _address, token: sent.append(token)
    )
    email = f"expired-{uuid.uuid4().hex}@uniguru.test"
    api.user_signup(
        {"name": "Reset User", "email": email, "password": "StrongPassword-123!"}
    )
    api.user_forgot_password({"email": email})
    user = api.auth_service._database["users"].find_one({"email": email})
    record = api.auth_service._database["password_reset_tokens"].find_one(
        {"user_id": user["_id"]}
    )
    assert record is not None

    valid_token = sent[0]
    with pytest.raises(HTTPException) as invalid:
        api.user_reset_password(
            {
                "token": "not-a-valid-token",
                "password": "NewSecurePassword-123!",
                "confirmPassword": "NewSecurePassword-123!",
            }
        )
    assert invalid.value.status_code == 400

    api.auth_service._database["password_reset_tokens"].update_one(
        {"_id": record["_id"]},
        {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}},
    )
    with pytest.raises(HTTPException) as expired:
        api.user_reset_password(
            {
                "token": valid_token,
                "password": "NewSecurePassword-123!",
                "confirmPassword": "NewSecurePassword-123!",
            }
        )
    assert expired.value.status_code == 400


def test_password_reset_checks_confirmation_and_allows_login_with_new_password(monkeypatch):
    _configure_reset_email(monkeypatch)
    sent = []
    monkeypatch.setattr(
        api, "_send_password_reset_email", lambda address, token: sent.append(token)
    )
    email = f"success-{uuid.uuid4().hex}@uniguru.test"
    old_password = "OriginalSecurePassword-123!"
    new_password = "ReplacementSecurePassword-456!"
    api.user_signup({"name": "Reset User", "email": email, "password": old_password})
    api.user_forgot_password({"email": email})
    token = sent[0]

    with pytest.raises(HTTPException) as mismatch:
        api.user_reset_password(
            {
                "token": token,
                "password": new_password,
                "confirmPassword": "DifferentPassword-789!",
            }
        )
    assert mismatch.value.status_code == 400
    assert api.user_reset_password(
        {
            "token": token,
            "password": new_password,
            "confirmPassword": new_password,
        }
    )["success"]
    assert api.user_login({"email": email, "password": new_password})["email"] == email

    with pytest.raises(HTTPException) as reused:
        api.user_reset_password(
            {
                "token": token,
                "password": new_password,
                "confirmPassword": new_password,
            }
        )
    assert reused.value.status_code == 400


def test_reset_email_url_uses_production_frontend(monkeypatch):
    _configure_reset_email(monkeypatch)
    settings = api._password_reset_email_settings()
    assert settings[-1] == "https://uniguru.blackholeinfiverse.com/reset-password"

    monkeypatch.setenv("PASSWORD_RESET_URL", "http://localhost:5173/reset-password")
    with pytest.raises(RuntimeError, match="HTTPS URL"):
        api._password_reset_email_settings()
