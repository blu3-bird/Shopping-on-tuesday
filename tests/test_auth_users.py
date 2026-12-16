"""Tests for one users table, email verification, password reset and TOTP."""

import re
from datetime import datetime

import flask

from app import db
from app.models import User
from app.services import totp
from tests.conftest import ADMIN_TOTP_SECRET

ADMIN_DASHBOARD = "/admin/"

# The RFC 6238 test key: the ASCII bytes of "12345678901234567890".
RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def _capture_mail(monkeypatch):
    """Replace send_email and collect the messages."""
    sent = []

    def fake(to, subject, body):
        sent.append((to, subject, body))
        return True

    monkeypatch.setattr("app.auth.routes.send_email", fake)
    return sent


def _link_token(body, route):
    return re.search(rf"/auth/{route}/([A-Za-z0-9_.\-]+)", body).group(1)


def test_totp_matches_the_rfc_vectors():
    assert totp.code(RFC_SECRET, 59) == "287082"
    assert totp.code(RFC_SECRET, 1111111109) == "081804"
    assert totp.verify(RFC_SECRET, totp.code(RFC_SECRET))
    assert not totp.verify(RFC_SECRET, "")
    assert not totp.verify(None, "123456")


def test_registration_needs_a_verified_email(app, client, monkeypatch):
    sent = _capture_mail(monkeypatch)

    client.post(
        "/auth/customer/register",
        data={
            "username": "fresh",
            "email": "fresh@example.com",
            "password": "secret1@3",
            "confirm_password": "secret1@3",
        },
    )

    with app.app_context():
        user = User.query.filter_by(username="fresh").one()
        assert user.role == User.ROLE_CUSTOMER
        assert not user.is_verified
    assert len(sent) == 1

    # The password is right, but the email is not verified yet.
    response = client.post(
        "/auth/customer/login",
        data={"username": "fresh", "password": "secret1@3"},
        follow_redirects=True,
    )
    assert b"Verify your email" in response.data

    token = _link_token(sent[0][2], "verify")
    response = client.get(f"/auth/verify/{token}", follow_redirects=True)
    assert b"Email verified" in response.data

    response = client.post(
        "/auth/customer/login",
        data={"username": "fresh", "password": "secret1@3"},
        follow_redirects=True,
    )
    assert b"Welcome Back fresh!" in response.data


def test_register_needs_a_letter_a_number_and_at(app, client):
    for weak in ("secret12", "secret@@", "1234@56"):
        response = client.post(
            "/auth/customer/register",
            data={
                "username": "weak",
                "email": "weak@example.com",
                "password": weak,
                "confirm_password": weak,
            },
        )
        assert response.status_code == 200
        assert b"Password must contain a letter, a number and" in response.data

    with app.app_context():
        assert User.query.filter_by(username="weak").first() is None


def test_reset_changes_the_password_and_logs_out_old_sessions(app, client, monkeypatch):
    client.post(
        "/auth/customer/login", data={"username": "buyer", "password": "buyerpass"}
    )
    assert client.get("/orders").status_code == 200

    sent = _capture_mail(monkeypatch)
    client.post("/auth/forgot-password", data={"email": "buyer@example.com"})
    assert len(sent) == 1

    token = _link_token(sent[0][2], "reset-password")
    client.post(
        f"/auth/reset-password/{token}",
        data={"password": "newpass1@3", "confirm_password": "newpass1@3"},
    )

    # The session that was open before the reset is gone.
    # The test keeps one app context, so drop the cached user that a new
    # request would load fresh.
    flask.g.pop("_login_user", None)
    response = client.get("/orders")
    assert response.status_code == 302
    assert "/customer/login" in response.headers["Location"]

    # The old link and the old password do not work.
    response = client.get(f"/auth/reset-password/{token}", follow_redirects=False)
    assert "/auth/forgot-password" in response.headers["Location"]

    response = client.post(
        "/auth/customer/login",
        data={"username": "buyer", "password": "buyerpass"},
        follow_redirects=True,
    )
    assert b"Invalid Username/Email or Password" in response.data

    response = client.post(
        "/auth/customer/login",
        data={"username": "buyer", "password": "newpass1@3"},
        follow_redirects=True,
    )
    assert b"Welcome Back buyer!" in response.data


def test_admin_login_asks_for_the_code(client):
    step = client.post(
        "/auth/login", data={"username": "admin", "password": "adminpass"}
    )
    assert step.headers["Location"].endswith("/auth/totp")

    response = client.post("/auth/totp", data={"code": "000000"}, follow_redirects=True)
    assert b"Wrong code" in response.data

    response = client.post(
        "/auth/totp",
        data={"code": totp.code(ADMIN_TOTP_SECRET)},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Dashboard" in response.data or b"dashboard" in response.data


def test_admin_without_a_code_must_set_it_up_first(app, client):
    with app.app_context():
        admin = User.query.filter_by(username="admin").one()
        admin.totp_secret = None
        admin.totp_enabled_at = None
        db.session.commit()

    client.post("/auth/login", data={"username": "admin", "password": "adminpass"})

    response = client.get(ADMIN_DASHBOARD, follow_redirects=True)
    assert b"Turn On Two-Step Login" in response.data

    with app.app_context():
        secret = User.query.filter_by(username="admin").one().totp_secret
    assert secret

    response = client.post(
        "/auth/totp/setup", data={"code": totp.code(secret)}, follow_redirects=True
    )
    assert b"Dashboard" in response.data or b"dashboard" in response.data


def test_five_wrong_codes_stop_the_second_step(client):
    from app.rate_limit import clear_all

    clear_all()
    client.post("/auth/login", data={"username": "admin", "password": "adminpass"})

    for _ in range(5):
        client.post("/auth/totp", data={"code": "000000"})

    response = client.post("/auth/totp", data={"code": "000000"}, follow_redirects=True)
    assert b"Too many wrong tries" in response.data
    clear_all()


def test_login_by_email_ignores_the_case(client):
    response = client.post(
        "/auth/customer/login",
        data={"username": "BUYER@Example.com", "password": "buyerpass"},
        follow_redirects=True,
    )

    assert b"Welcome Back buyer!" in response.data


def test_customer_stays_a_customer(app, client):
    client.post(
        "/auth/customer/login", data={"username": "buyer", "password": "buyerpass"}
    )

    response = client.get(ADMIN_DASHBOARD)

    assert response.status_code == 302
    assert ADMIN_DASHBOARD not in response.headers["Location"]
