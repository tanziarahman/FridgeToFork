"""Auth, session, recovery, settings, and static frontend tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from fridge_to_fork.config import Settings
from fridge_to_fork.main import create_app

from .conftest import register_account


def test_frontend_index_and_static_assets_are_served(web_env):
    client = web_env.client
    index = client.get("/")
    assert index.status_code == 200
    assert "text/html" in index.headers["content-type"]
    html = index.text
    assert "FridgeToFork" in html
    assert 'id="signin-form"' in html
    assert 'id="signup-form"' in html
    assert 'id="composer"' in html
    assert "/static/app.js" in html
    assert "/static/styles.css" in html

    script = client.get("/static/app.js")
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert "sendMessageFromComposer" in script.text
    assert "isValidUsername" in script.text
    assert "isValidEmail" not in script.text
    assert 'if (!["ingredients", "dish"].includes(mode)) return;' in script.text
    assert "paneer" not in script.text.lower()
    assert 'id="signin-username"' in html
    assert 'id="signup-username"' in html
    assert 'name="username"' in html
    assert 'type="email"' not in html
    assert "Search by ingredients" in html
    assert "Search by dish" in html
    assert 'data-mode="ingredients"' in html
    assert 'data-mode="dish"' in html
    assert 'data-mode="free"' not in html
    assert "Cook with paneer" not in html
    assert "Ask the agent" not in html
    assert "paneer" not in html.lower()
    assert "Enter ingredients, comma separated" in html
    assert 'id="auth-view-otp"' not in html
    assert "otp-code" not in html
    assert "resend-otp-btn" not in html
    assert "/api/auth/verify" not in script.text
    assert "/api/auth/resend-otp" not in script.text
    assert "dev_otp" not in script.text
    assert "tokenInput.value = data.dev_reset_token" not in script.text
    assert "(pre-filled)" not in script.text

    styles = client.get("/static/styles.css")
    assert styles.status_code == 200
    assert "text/css" in styles.headers["content-type"]
    assert "--bg" in styles.text


def test_meta_reports_seeded_catalogue_ready(web_env):
    response = web_env.client.get("/api/meta")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app_env"] == "test"
    assert payload["dev_inbox_enabled"] is True
    assert payload["seed"]["state"] == "ready"
    assert payload["seed"]["available"] is True
    assert payload["seed"]["roles_ready"] is True
    assert payload["cuisines"] is not None

    status_response = web_env.client.get("/api/meta/status")
    assert status_response.status_code == 200
    assert status_response.json()["seed"]["state"] == "ready"


def test_register_cookie_session_and_sign_out(web_env):
    client = web_env.client
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/conversations").status_code == 401

    registered = client.post(
        "/api/auth/register",
        json={"username": "New.Chef", "password": "secret-pass-1"},
    )
    assert registered.status_code == 200
    body = registered.json()
    assert "verification_required" not in body
    assert "dev_otp" not in body
    account = body["account"]
    assert account["username"] == "new.chef"
    assert "email" not in account
    assert "ftf_session" in client.cookies
    assert "HttpOnly" in registered.headers.get("set-cookie", "")

    assert client.post(
        "/api/auth/verify",
        json={"username": "new.chef", "code": "000000"},
    ).status_code == 404
    assert client.post(
        "/api/auth/resend-otp",
        json={"username": "new.chef"},
    ).status_code == 404

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["account"]["account_id"] == account["account_id"]

    signed_out = client.post("/api/auth/sign-out")
    assert signed_out.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    signed_in = client.post(
        "/api/auth/sign-in",
        json={"username": "NEW.CHEF", "password": "secret-pass-1"},
    )
    assert signed_in.status_code == 200
    assert signed_in.json()["account"]["account_id"] == account["account_id"]

    bad_sign_in = client.post(
        "/api/auth/sign-in",
        json={"username": "new.chef", "password": "wrong-password"},
    )
    assert bad_sign_in.status_code == 401
    assert "username" in bad_sign_in.json()["detail"].lower()


def test_register_rejects_invalid_usernames_and_duplicate_accounts(web_env):
    client = web_env.client
    for username in ("ab", "bad name", "chef@", "chef!", "a" * 33):
        response = client.post(
            "/api/auth/register",
            json={"username": username, "password": "secret-pass-1"},
        )
        assert response.status_code == 400
        assert "dev_otp" not in response.json()
        assert "username" in response.json()["detail"].lower()

    first = client.post(
        "/api/auth/register",
        json={"username": "dupe.user", "password": "secret-pass-1"},
    )
    assert first.status_code == 200
    duplicate = client.post(
        "/api/auth/register",
        json={"username": "DUPE.USER", "password": "another-pass-1"},
    )
    assert duplicate.status_code == 400
    assert "already exists" in duplicate.json()["detail"].lower()
    client.post("/api/auth/sign-out")
    original_login = client.post(
        "/api/auth/sign-in",
        json={"username": "dupe.user", "password": "secret-pass-1"},
    )
    assert original_login.status_code == 200


def test_password_reset_and_change_password_flows(web_env):
    client = web_env.client
    register_account(client, "reset.user")
    client.post("/api/auth/sign-out")

    requested = client.post(
        "/api/auth/password-reset/request", json={"username": "reset.user"}
    )
    assert requested.status_code == 200
    token = requested.json()["dev_reset_token"]
    assert token

    mismatch = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": "not-a-token", "new_password": "brand-new-pass"},
    )
    assert mismatch.status_code == 400

    confirmed = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "new_password": "brand-new-pass"},
    )
    assert confirmed.status_code == 200

    old_login = client.post(
        "/api/auth/sign-in",
        json={"username": "reset.user", "password": "secret-pass-1"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/auth/sign-in",
        json={"username": "reset.user", "password": "brand-new-pass"},
    )
    assert new_login.status_code == 200

    wrong_current = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "secret-pass-1",
            "new_password": "another-pass-1",
            "revoke_other_sessions": False,
        },
    )
    assert wrong_current.status_code == 401

    changed = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "brand-new-pass",
            "new_password": "another-pass-1",
            "revoke_other_sessions": True,
        },
    )
    assert changed.status_code == 200
    assert "changed" in changed.json()["message"].lower() or "password" in changed.json()["message"].lower()


def test_account_deletion_requires_confirmation_and_clears_session(web_env):
    client = web_env.client
    account = register_account(client, "delete.user")

    unconfirmed = client.post(
        "/api/auth/account/delete", json={"confirm": False}
    )
    assert unconfirmed.status_code == 400

    deleted = client.post("/api/auth/account/delete", json={"confirm": True})
    assert deleted.status_code == 200
    result = deleted.json()["result"]
    assert result["account_id"] == account["account_id"]
    assert result["completed"] is True
    assert result["local_data_removed"] is True
    assert result["provider_cleanup_pending"] is False
    assert client.get("/api/auth/me").status_code == 401

    login_again = client.post(
        "/api/auth/sign-in",
        json={"username": "delete.user", "password": "secret-pass-1"},
    )
    assert login_again.status_code == 401


def test_protected_routes_require_authentication(web_env):
    client = web_env.client
    assert client.get("/api/conversations").status_code == 401
    assert client.post("/api/conversations", json={"title": "x"}).status_code == 401
    assert client.get("/api/export").status_code == 401
    assert client.put(
        "/api/conversations/conv-missing/preferences",
        json={"expected_revision": 0},
    ).status_code == 401


def test_development_meta_hides_dev_inbox_fields_when_production(web_env):
    settings = Settings(
        APP_ENV="production",
        APP_PORT=8000,
        DATABASE_URL=web_env.database_url,
    )
    app = create_app(settings, identity_provider=web_env.identity)
    with TestClient(app) as client:
        response = client.get("/api/meta")
        assert response.status_code == 200
        assert response.json()["dev_inbox_enabled"] is False
