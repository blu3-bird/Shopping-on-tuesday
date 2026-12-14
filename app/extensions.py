"""Session store in Redis, when a Redis URL is set.

Without `REDIS_URL` the app keeps the normal cookie session, so local work
and tests need nothing extra.

With `REDIS_URL` the browser holds only a session id. The session data
stays in Redis, so the shop can log a user out from the server.

The timeout is one second. A slow or dead Redis fails fast and the app shows
a 503 page, not a 500 page.
"""

import os
from datetime import timedelta

import redis
from flask_session import Session


def make_redis_client(url):
    """One client for the session store, with short timeouts."""

    return redis.from_url(
        url,
        decode_responses=False,
        socket_timeout=1.0,
        socket_connect_timeout=1.0,
        health_check_interval=30,
    )


def init_session(app):
    """Turn on Redis sessions when `REDIS_URL` is set. Return the client or None."""

    url = os.environ.get('REDIS_URL')
    if not url:
        return None

    client = make_redis_client(url)
    app.config.update(
        SESSION_TYPE='redis',
        SESSION_REDIS=client,
        SESSION_KEY_PREFIX='sot:sess:',
        SESSION_PERMANENT=True,
        PERMANENT_SESSION_LIFETIME=timedelta(days=14),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=not app.debug,
        SESSION_COOKIE_SAMESITE='Lax',
        # Upstash bills each command, so do not write on every request.
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    Session(app)
    return client
