"""Tests for the login redirects and the `?next=` parameter."""

from urllib.parse import urlsplit

from app.services import totp
from tests.conftest import ADMIN_TOTP_SECRET


def _path(response):
    return urlsplit(response.headers["Location"]).path


def _login_admin(client, query=""):
    step = client.post(
        f"/auth/login{query}",
        data={"username": "admin", "password": "adminpass"},
    )
    if step.headers.get("Location", "").startswith("/auth/totp"):
        return client.post(
            step.headers["Location"], data={"code": totp.code(ADMIN_TOTP_SECRET)}
        )
    return step


def _login_customer(client, query=""):
    return client.post(
        f"/auth/customer/login{query}",
        data={"username": "buyer", "password": "buyerpass"},
    )


def test_admin_login_ignores_an_external_next_url(client):
    response = _login_admin(client, "?next=https://evil.example.com")

    assert response.status_code == 302
    assert _path(response) == "/admin/"
    assert "evil.example.com" not in response.headers["Location"]


def test_admin_login_ignores_a_scheme_relative_next_url(client):
    response = _login_admin(client, "?next=//evil.example.com")

    assert "evil.example.com" not in response.headers["Location"]


def test_admin_login_follows_a_local_next_url(client):
    response = _login_admin(client, "?next=/admin/products")

    assert _path(response) == "/admin/products"


def test_customer_login_ignores_an_external_next_url(client):
    response = _login_customer(client, "?next=https://evil.example.com")

    assert response.status_code == 302
    assert "evil.example.com" not in response.headers["Location"]
    assert _path(response) == "/"


def test_customer_login_follows_a_local_next_url(client):
    response = _login_customer(client, "?next=/orders")

    assert _path(response) == "/orders"


def test_logged_in_customer_visiting_admin_login_goes_home(client):
    _login_customer(client)

    response = client.get("/auth/login")

    assert _path(response) == "/"


def test_logged_in_admin_visiting_admin_login_goes_to_dashboard(client, auth):
    auth()

    response = client.get("/auth/login")

    assert _path(response) == "/admin/"


def test_guest_on_the_orders_page_goes_to_the_customer_login(client):
    response = client.get("/orders")

    assert response.status_code == 302
    assert _path(response) == "/auth/customer/login"
