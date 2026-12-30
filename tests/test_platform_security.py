"""Checks for production settings and platform guard rails."""

import pytest

from app.rate_limit import client_ip
from config import ProductionConfig, validate_production_config

GOOD_SETTINGS = {
    "SECRET_KEY": "s" * 40,
    "SQLALCHEMY_DATABASE_URI": "postgresql+psycopg2://user:pass@db.example/shop",
    "PUBLIC_BASE_URL": "https://shopping-on-tuesday.onrender.com",
}


def test_production_config_accepts_strong_settings():
    validate_production_config(GOOD_SETTINGS)


@pytest.mark.parametrize(
    "patch",
    [
        {"SECRET_KEY": "short"},
        {"SECRET_KEY": "dev-only-insecure-key-never-use-in-production"},
        {"SQLALCHEMY_DATABASE_URI": ""},
        {"PUBLIC_BASE_URL": ""},
        {"PUBLIC_BASE_URL": "http://shopping-on-tuesday.onrender.com"},
        {"PUBLIC_BASE_URL": "https://shopping-on-tuesday.onrender.com/path"},
    ],
)
def test_production_config_rejects_unsafe_settings(patch):
    settings = dict(GOOD_SETTINGS)
    settings.update(patch)
    with pytest.raises(RuntimeError):
        validate_production_config(settings)


def test_production_cookie_and_https_settings():
    assert ProductionConfig.SESSION_COOKIE_SECURE is True
    assert ProductionConfig.SESSION_COOKIE_HTTPONLY is True
    assert ProductionConfig.SESSION_COOKIE_SAMESITE == "Lax"
    assert ProductionConfig.REMEMBER_COOKIE_SECURE is True
    assert ProductionConfig.REMEMBER_COOKIE_HTTPONLY is True
    assert ProductionConfig.REMEMBER_COOKIE_SAMESITE == "Lax"
    assert ProductionConfig.PREFERRED_URL_SCHEME == "https"


def test_login_ip_ignores_a_spoofed_forwarded_header(app):
    with app.test_request_context(
        "/",
        headers={"X-Forwarded-For": "203.0.113.9"},
        environ_base={"REMOTE_ADDR": "198.51.100.7"},
    ):
        assert client_ip() == "198.51.100.7"
