"""RUN T7 Stage 5: every 401 says WHY in a machine-readable header
(`X-Auth-Reason`), so the app can tell the person in one line. The detail
text and the token life are unchanged."""
from datetime import timedelta

from tests.harness import bootstrap as bs

bs.bootstrap()


def _tok(user, **kw):
    from app.core.auth import create_access_token
    data = {"sub": str(user.id), "role": user.role, "client_id": user.client_id, "tv": 0}
    data.update(kw.pop("data", {}))
    return {"Authorization": "Bearer " + create_access_token(data, **kw)}


def _me(client, headers):
    return client.get("/api/auth/me", headers=headers)


def test_an_expired_token_says_expired(client, users):
    r = _me(client, _tok(users["acme2"], expires_delta=timedelta(seconds=-5)))
    assert r.status_code == 401 and r.headers["x-auth-reason"] == "expired"


def test_a_bad_signature_says_invalid(client, users):
    h = _tok(users["acme2"])
    h["Authorization"] = h["Authorization"][:-4] + "abcd"
    r = _me(client, h)
    assert r.status_code == 401 and r.headers["x-auth-reason"] == "invalid"


def test_a_token_without_subject_says_invalid(client):
    from app.core.auth import create_access_token
    r = _me(client, {"Authorization": "Bearer " + create_access_token({"role": "client"})})
    assert r.status_code == 401 and r.headers["x-auth-reason"] == "invalid"


def test_a_disabled_account_says_user_inactive(client, db):
    from tests.http.conftest import _mkuser
    u = _mkuser(db, "t7_disabled", "client", "acme_001")
    u.is_active = False
    db.commit()
    r = _me(client, _tok(u))
    assert r.status_code == 401 and r.headers["x-auth-reason"] == "user_inactive"


def test_a_revoked_sign_in_says_signed_out(client, db):
    from tests.http.conftest import _mkuser
    u = _mkuser(db, "t7_revoked", "client", "acme_001")
    u.token_version = 3
    db.commit()
    r = _me(client, _tok(u, data={"tv": 1}))
    assert r.status_code == 401 and r.headers["x-auth-reason"] == "signed_out"
    assert "no longer valid" in r.json()["detail"]


def test_a_wrong_password_is_not_a_session_reason(client):
    r = client.post("/api/auth/login", json={"username": "nobody_t7", "password": "x" * 12})
    assert r.status_code == 401 and "x-auth-reason" not in r.headers
