from flask import redirect
import mongomock
import pytest

from app import create_app
from app.providers.mock_stock_data_provider import MockStockDataProvider


@pytest.fixture
def auth_app():
    db = mongomock.MongoClient()["equitrack_auth_test"]
    return create_app(
        {
            "TESTING": True,
            "LOGIN_DISABLED": False,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-auth-session-key",
            "ENABLE_PRICE_OVERRIDE": True,
            "STOCK_DATA_PROVIDER": "mock",
            "GOOGLE_CLIENT_ID": "test-client-id",
            "GOOGLE_CLIENT_SECRET": "test-client-secret",
        },
        db=db,
        provider=MockStockDataProvider(),
    )


@pytest.fixture
def auth_client(auth_app):
    return auth_app.test_client()


def register(client, email, password="a-strong-password-123"):
    return client.post(
        "/auth/register",
        data={
            "display_name": "EquiTrack User",
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def test_anonymous_users_are_redirected_or_rejected(auth_client):
    assert auth_client.get("/").status_code == 302
    response = auth_client.get("/api/portfolio")
    assert response.status_code == 401
    assert response.get_json()["error"]
    assert auth_client.get("/health").status_code == 200


def test_google_button_is_shown_but_disabled_without_credentials(auth_app, auth_client):
    auth_app.config["GOOGLE_CLIENT_ID"] = None
    auth_app.config["GOOGLE_CLIENT_SECRET"] = None
    for path in ("/auth/login", "/auth/register"):
        response = auth_client.get(path)
        assert b"Continue with Google" in response.data
        assert b"disabled" in response.data
        assert b"Configure Google OAuth credentials" in response.data


def test_registration_hashes_password_and_login_checks_it(auth_app, auth_client):
    response = register(auth_client, "person@example.com")
    assert response.status_code == 302
    user_doc = auth_app.extensions["mongo_db"]["users"].find_one(
        {"email": "person@example.com"}
    )
    assert user_doc["password_hash"] != "a-strong-password-123"
    assert auth_client.get("/auth/me").get_json() == {
        "display_name": "EquiTrack User",
        "email": "person@example.com",
    }

    auth_client.post("/auth/logout")
    failed = auth_client.post(
        "/auth/login",
        data={"email": "person@example.com", "password": "wrong-password"},
    )
    assert failed.status_code == 401
    success = auth_client.post(
        "/auth/login",
        data={
            "email": "person@example.com",
            "password": "a-strong-password-123",
            "next": "https://example.com",
        },
    )
    assert success.status_code == 302
    assert success.headers["Location"].endswith("/")
    assert auth_client.get("/auth/me").status_code == 200


def test_user_records_are_isolated_and_foreign_records_cannot_be_changed(auth_client):
    assert register(auth_client, "first@example.com").status_code == 302
    assert auth_client.post(
        "/api/watchlist", json={"stock_symbol": "AAPL"}
    ).status_code == 201
    assert auth_client.post(
        "/api/portfolio/buy",
        json={"stock_symbol": "AAPL", "quantity": 2, "price": 100},
    ).status_code == 201
    alert = auth_client.post(
        "/api/alerts",
        json={"stock_symbol": "AAPL", "condition": "ABOVE", "target_price": 1},
    ).get_json()
    refreshed = auth_client.post(
        "/api/stocks/AAPL/refresh", json={"price": 2}
    ).get_json()
    notification_id = refreshed["triggered_alerts"][0]["id"]

    auth_client.post("/auth/logout")
    assert register(auth_client, "second@example.com").status_code == 302
    assert auth_client.get("/api/watchlist").get_json()["watchlist"] == []
    assert auth_client.get("/api/portfolio").get_json()["holdings"] == []
    assert auth_client.get("/api/alerts").get_json()["alerts"] == []
    assert auth_client.put(
        f"/api/alerts/{alert['id']}", json={"target_price": 500}
    ).status_code == 404
    assert auth_client.delete(f"/api/alerts/{alert['id']}").status_code == 404
    assert auth_client.post(
        f"/api/notifications/{notification_id}/read"
    ).status_code == 404

    auth_client.post("/auth/logout")
    login = auth_client.post(
        "/auth/login",
        data={"email": "first@example.com", "password": "a-strong-password-123"},
    )
    assert login.status_code == 302
    assert len(auth_client.get("/api/watchlist").get_json()["watchlist"]) == 1
    assert auth_client.get("/api/notifications").get_json()["notifications"][0]["is_read"] is False


def test_google_callback_accepts_verified_identity_and_rejects_unverified(
    auth_app, auth_client, monkeypatch
):
    class FakeGoogle:
        user_info = {
            "sub": "google-sub-1",
            "email": "google@example.com",
            "email_verified": True,
            "name": "Google User",
        }

        def authorize_redirect(self, redirect_uri):
            return redirect("/fake-google")

        def authorize_access_token(self):
            return {"userinfo": self.user_info}

    google = FakeGoogle()
    monkeypatch.setattr(
        auth_app.extensions["oauth"], "create_client", lambda name: google
    )
    assert auth_client.get("/auth/google?next=/dashboard").status_code == 302
    response = auth_client.get("/auth/google/callback")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")
    assert auth_client.get("/auth/me").get_json()["email"] == "google@example.com"

    auth_client.post("/auth/logout")
    google.user_info = {
        "sub": "google-sub-2",
        "email": "unverified@example.com",
        "email_verified": False,
    }
    assert auth_client.get("/auth/google/callback").status_code == 403
    assert auth_client.get("/auth/me").status_code == 302


def test_auth_forms_require_csrf_when_protection_is_enabled(auth_app):
    auth_app.config["WTF_CSRF_ENABLED"] = True
    client = auth_app.test_client()
    form = {
        "display_name": "User",
        "email": "person@example.com",
        "password": "a-strong-password-123",
        "confirm_password": "a-strong-password-123",
    }
    response = client.post(
        "/auth/register",
        data=form,
    )
    assert response.status_code == 400
    token = client.get("/auth/csrf").get_json()["csrf_token"]
    response = client.post(
        "/auth/register", data=form, headers={"X-CSRFToken": token}
    )
    assert response.status_code == 302
