"""Checks for the session store: cookie by default, Redis when asked."""

import pytest

from app import create_app, db
from app.models import Product

DEAD_REDIS = "redis://127.0.0.1:6399/0"


def test_no_redis_url_keeps_the_cookie_session(app, client, auth):
    assert app.extensions["redis_session"] is None
    assert client.get("/").status_code == 200

    response = auth()
    assert b"Dashboard" in response.data


def test_a_redis_url_turns_on_the_redis_store(monkeypatch):
    monkeypatch.setenv("REDIS_URL", DEAD_REDIS)
    application = create_app("testing")
    try:
        assert application.config["SESSION_TYPE"] == "redis"
        assert application.config["SESSION_KEY_PREFIX"] == "sot:sess:"
        assert application.extensions["redis_session"] is not None
    finally:
        monkeypatch.delenv("REDIS_URL", raising=False)


def test_a_dead_session_store_shows_503_not_500(monkeypatch):
    monkeypatch.setenv("REDIS_URL", DEAD_REDIS)
    application = create_app("testing")
    try:
        # A view that reaches the session store when it is down.
        def touch_store():
            return str(application.extensions["redis_session"].ping())

        application.add_url_rule("/boom", "boom", touch_store)

        response = application.test_client().get("/boom")
        assert response.status_code == 503
        assert b"short pause" in response.data
    finally:
        monkeypatch.delenv("REDIS_URL", raising=False)


def test_a_dead_session_store_on_a_page_shows_503(app, monkeypatch):
    monkeypatch.setenv("REDIS_URL", DEAD_REDIS)
    application = create_app("testing")
    try:
        application.config["WTF_CSRF_ENABLED"] = True
        response = application.test_client().get("/")
        assert response.status_code == 503
        assert b"short pause" in response.data
        assert "Traceback" not in response.get_data(as_text=True)
    finally:
        monkeypatch.delenv("REDIS_URL", raising=False)


def test_a_dead_session_store_with_a_cookie_shows_503(app, monkeypatch):
    monkeypatch.setenv("REDIS_URL", DEAD_REDIS)
    application = create_app("testing")
    try:
        client = application.test_client()
        client.set_cookie("session", "old-session-id")
        response = client.get("/")
        assert response.status_code == 503
        assert b"short pause" in response.data
    finally:
        monkeypatch.delenv("REDIS_URL", raising=False)


def test_healthz_reports_the_database(app):
    with app.app_context():
        db.session.add(
            Product(name="Health Check Item", price=10, category="anime", stock=1)
        )
        db.session.commit()

    response = app.test_client().get("/healthz")
    assert response.status_code == 200
    assert response.get_json()["checks"]["database"] == "ok"
    assert "redis" not in response.get_json()["checks"]
