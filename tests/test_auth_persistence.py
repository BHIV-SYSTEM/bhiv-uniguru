"""
Regression tests for account persistence, login validation across logout and
backend restarts, MongoDB/SQLite split-brain recovery, concurrency, and
user ownership preservation.
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"
for _p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from backend.service.auth_service import LocalAuthService  # noqa: E402


class _FakeCollection:
    def __init__(self) -> None:
        self._docs: List[Dict[str, Any]] = []
        self._unique_fields: set[str] = set()

    def create_index(self, field: str, unique: bool = False) -> None:
        if unique:
            self._unique_fields.add(field)

    @staticmethod
    def _matches(doc: Dict[str, Any], query: Dict[str, Any]) -> bool:
        for k, v in query.items():
            if isinstance(v, dict) and "$in" in v:
                if doc.get(k) not in v["$in"]:
                    return False
            elif doc.get(k) != v:
                return False
        return True

    def find_one(self, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for doc in self._docs:
            if self._matches(doc, query):
                return dict(doc)
        return None

    def insert_one(self, doc: Dict[str, Any]) -> None:
        for field in self._unique_fields:
            if field in doc and any(d.get(field) == doc[field] for d in self._docs):
                raise DuplicateKeyError(f"Duplicate {field}")
        if any(d.get("_id") == doc.get("_id") for d in self._docs):
            raise DuplicateKeyError("Duplicate _id")
        self._docs.append(dict(doc))

    def replace_one(self, query: Dict[str, Any], doc: Dict[str, Any], upsert: bool = False) -> None:
        for i, existing in enumerate(self._docs):
            if self._matches(existing, query):
                self._docs[i] = dict(doc)
                return
        if upsert:
            self.insert_one(doc)

    def update_one(self, query: Dict[str, Any], update: Dict[str, Any], upsert: bool = False) -> Any:
        class _Res:
            modified_count = 0
        res = _Res()
        for existing in self._docs:
            if self._matches(existing, query):
                for k, v in (update.get("$set") or {}).items():
                    existing[k] = v
                res.modified_count = 1
                return res
        if upsert:
            new_doc = dict(query)
            for k, v in (update.get("$set") or {}).items():
                new_doc[k] = v
            self.insert_one(new_doc)
        return res

    def delete_one(self, query: Dict[str, Any]) -> None:
        for i, existing in enumerate(self._docs):
            if self._matches(existing, query):
                self._docs.pop(i)
                return

    def delete_many(self, query: Dict[str, Any]) -> None:
        self._docs = [d for d in self._docs if not self._matches(d, query)]


class _FakeDatabase(dict):
    def __getitem__(self, name: str) -> _FakeCollection:
        if name not in self:
            super().__setitem__(name, _FakeCollection())
        return super().__getitem__(name)


def _patch_api_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, svc: LocalAuthService):
    import backend.service.api as api_mod

    monkeypatch.setattr(api_mod, "auth_service", svc)
    monkeypatch.setattr(api_mod, "_DEMO_AUTH_ENABLED", False)
    return api_mod, TestClient(api_mod.app)


def test_1_2_3_signup_logout_refresh_and_relogin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = LocalAuthService(legacy_db_path=tmp_path / "users.sqlite3")
    _, client = _patch_api_auth(tmp_path, monkeypatch, svc)

    signup = client.post(
        "/user/signup",
        json={"name": "Alice Tester", "email": "Alice@Example.com", "password": "StrongPassword!123"},
    )
    assert signup.status_code == 200
    s_data = signup.json()
    token1 = s_data["token"]
    user_id = s_data["id"]

    # Browser refresh / auth-status check
    status1 = client.get("/user/auth-status", headers={"Authorization": f"Bearer {token1}"})
    assert status1.status_code == 200
    assert status1.json()["user"]["id"] == user_id

    # Logout invalidates session token only, not account
    out = client.get("/user/logout", headers={"Authorization": f"Bearer {token1}"})
    assert out.status_code == 200
    assert client.get("/user/auth-status", headers={"Authorization": f"Bearer {token1}"}).status_code == 401

    # Re-login with exact same credentials succeeds and keeps same user_id
    relogin = client.post(
        "/user/login",
        json={"email": "alice@example.com", "password": "StrongPassword!123"},
    )
    assert relogin.status_code == 200
    assert relogin.json()["id"] == user_id
    assert relogin.json()["token"] != token1


def test_4_5_persistence_across_restart_and_mongo_sqlite_split_brain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "users.sqlite3"
    fake_mongo = _FakeDatabase()
    monkeypatch.delenv("MONGODB_URI", raising=False)

    # 1) User A registers while MongoDB is active (mirrored to SQLite)
    svc_mongo1 = LocalAuthService(database=fake_mongo, legacy_db_path=db_path)
    res_a = svc_mongo1.signup_with_email("usera@example.com", "StrongPass!A1", "User A")
    uid_a = res_a["user"]["id"]

    # 2) Simulated backend restart where MongoDB is temporarily unreachable -> SQLite fallback
    svc_sqlite = LocalAuthService(legacy_db_path=db_path)
    login_a_fallback = svc_sqlite.login_with_email("usera@example.com", "StrongPass!A1")
    assert login_a_fallback["user"]["id"] == uid_a

    # User B registers during the SQLite fallback window
    res_b = svc_sqlite.signup_with_email("userb@example.com", "StrongPass!B2", "User B")
    uid_b = res_b["user"]["id"]

    # 3) Simulated restart after MongoDB recovers (even if migration marker already ran)
    svc_mongo2 = LocalAuthService(database=fake_mongo, legacy_db_path=db_path)
    login_a_recovered = svc_mongo2.login_with_email("usera@example.com", "StrongPass!A1")
    login_b_recovered = svc_mongo2.login_with_email("userb@example.com", "StrongPass!B2")
    assert login_a_recovered["user"]["id"] == uid_a
    assert login_b_recovered["user"]["id"] == uid_b


def test_6_7_incorrect_password_and_unknown_email_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = LocalAuthService(legacy_db_path=tmp_path / "users.sqlite3")
    _, client = _patch_api_auth(tmp_path, monkeypatch, svc)

    client.post("/user/signup", json={"name": "Bob", "email": "bob@example.com", "password": "ValidPassword!99"})

    bad_pw = client.post("/user/login", json={"email": "bob@example.com", "password": "WrongPassword!99"})
    assert bad_pw.status_code == 401

    unknown = client.post("/user/login", json={"email": "nobody@example.com", "password": "ValidPassword!99"})
    assert unknown.status_code == 401


def test_8_existing_account_preserved_on_startup(tmp_path: Path) -> None:
    db_path = tmp_path / "users.sqlite3"
    svc1 = LocalAuthService(legacy_db_path=db_path)
    created = svc1.signup_with_email("keep@example.com", "KeepPass!123", "Keeper")

    # Simulate fresh process startup with new LocalAuthService instance
    svc2 = LocalAuthService(legacy_db_path=db_path)
    logged = svc2.login_with_email("keep@example.com", "KeepPass!123")
    assert logged["user"]["id"] == created["user"]["id"]


def test_9_concurrent_registration_and_login(tmp_path: Path) -> None:
    svc = LocalAuthService(legacy_db_path=tmp_path / "users.sqlite3")

    def _register_and_relogin(idx: int) -> str:
        email = f"concurrent{idx}@example.com"
        pw = f"ConcurrentPass!{idx:03d}"
        s = svc.signup_with_email(email, pw, f"User {idx}")
        svc.logout(s["token"])
        l = svc.login_with_email(email, pw)
        return l["user"]["id"]

    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(_register_and_relogin, range(8)))

    assert len(set(ids)) == 8


def test_10_chat_ownership_remains_intact_across_logout_and_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "users.sqlite3"
    svc1 = LocalAuthService(legacy_db_path=db_path)
    api_mod, client = _patch_api_auth(tmp_path, monkeypatch, svc1)

    s = client.post("/user/signup", json={"name": "Owner", "email": "owner@example.com", "password": "OwnerPass!123"}).json()
    t1 = s["token"]
    chat = client.post(
        "/chat/create",
        json={"guruId": "guru-1", "title": "Owned Chat"},
        headers={"Authorization": f"Bearer {t1}"},
    ).json()["chat"]

    client.get("/user/logout", headers={"Authorization": f"Bearer {t1}"})

    # Simulate backend restart
    svc2 = LocalAuthService(legacy_db_path=db_path)
    monkeypatch.setattr(api_mod, "auth_service", svc2)

    relogin = client.post("/user/login", json={"email": "owner@example.com", "password": "OwnerPass!123"}).json()
    t2 = relogin["token"]
    assert relogin["id"] == s["id"]

    fetched = client.get("/chat/all-chats", headers={"Authorization": f"Bearer {t2}"})
    assert fetched.status_code == 200
    assert any(c["id"] == chat["id"] for c in fetched.json()["chats"])


def test_11_mongo_unavailable_returns_503_instead_of_401_and_recovers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import backend.service.auth_service as auth_mod

    db_path = tmp_path / "users.sqlite3"
    fake_mongo = _FakeDatabase()

    # Account exists in MongoDB only (e.g. SQLite mirror absent)
    svc_mongo = LocalAuthService(database=fake_mongo, legacy_db_path=tmp_path / "empty_mirror.sqlite3")
    created = svc_mongo.signup_with_email("mongo_only@example.com", "MongoPass!123", "Mongo User")
    uid = created["user"]["id"]

    # New worker starts with MONGODB_URI set, but MongoDB is temporarily unreachable
    monkeypatch.setenv("MONGODB_URI", "mongodb://localhost:27017")
    monkeypatch.setattr(auth_mod, "get_mongo_database", lambda: (_ for _ in ()).throw(RuntimeError("MongoDB down")))

    svc_degraded = LocalAuthService(legacy_db_path=db_path)
    _, client = _patch_api_auth(tmp_path, monkeypatch, svc_degraded)

    # Login must NOT return 401 Invalid email or password; must return 503
    login_res = client.post(
        "/user/login",
        json={"email": "mongo_only@example.com", "password": "MongoPass!123"},
    )
    assert login_res.status_code == 503

    # Signup must also return 503 while primary MongoDB is unavailable
    signup_res = client.post(
        "/user/signup",
        json={"name": "Mongo User", "email": "mongo_only@example.com", "password": "MongoPass!123"},
    )
    assert signup_res.status_code == 503

    # Once MongoDB recovers and retry interval elapses, login succeeds with original user_id
    monkeypatch.setattr(auth_mod, "get_mongo_database", lambda: fake_mongo)
    svc_degraded._last_mongo_retry_at -= 60.0
    recovered = client.post(
        "/user/login",
        json={"email": "mongo_only@example.com", "password": "MongoPass!123"},
    )
    assert recovered.status_code == 200
    assert recovered.json()["id"] == uid


def test_12_concurrent_promotion_does_not_create_duplicate_mongo_user(tmp_path: Path) -> None:
    db_path = tmp_path / "users.sqlite3"
    svc_sqlite = LocalAuthService(legacy_db_path=db_path)
    created = svc_sqlite.signup_with_email("promote@example.com", "PromotePass!123", "Promote User")
    orig_uid = created["user"]["id"]

    # MongoDB starts empty (marker already set so only login-time promotion runs)
    fake_mongo = _FakeDatabase()
    fake_mongo["users"].create_index("email", unique=True)
    svc_mongo = LocalAuthService(database=fake_mongo, legacy_db_path=db_path)
    svc_mongo._ensure_ready()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda _: svc_mongo.login_with_email("promote@example.com", "PromotePass!123"), range(4))
        )

    assert all(r["user"]["id"] == orig_uid for r in results)
    matching_users = [d for d in fake_mongo["users"]._docs if d.get("email") == "promote@example.com"]
    assert len(matching_users) == 1

