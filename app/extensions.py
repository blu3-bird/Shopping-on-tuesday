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
from flask import render_template, request
from flask_session.redis import RedisSessionInterface


class SafeRedisSessionInterface(RedisSessionInterface):
    """Return the 503 page when Redis fails while opening or saving a session."""

    def open_session(self, app, req):
        try:
            return super().open_session(app, req)
        except (redis.RedisError, OSError):
            app.logger.error('Session store unavailable while opening the session')
            req.environ['sot.session_store_down'] = True
            return self.session_class(
                sid=self._generate_sid(self.sid_length),
                permanent=self.permanent,
            )

    def save_session(self, app, session, response):
        try:
            return super().save_session(app, session, response)
        except (redis.RedisError, OSError):
            app.logger.error('Session store unavailable while saving the session')
            response.set_data(render_template('errors/503.html'))
            response.status_code = 503
            response.mimetype = 'text/html'
            response.headers.pop('Set-Cookie', None)
            response.vary.add('Cookie')


def _stop_when_session_store_is_down():
    if request.environ.get('sot.session_store_down'):
        return render_template('errors/503.html'), 503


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
    app.session_interface = SafeRedisSessionInterface(
        app,
        client=client,
        key_prefix=app.config['SESSION_KEY_PREFIX'],
        permanent=app.config['SESSION_PERMANENT'],
    )
    app.before_request(_stop_when_session_store_is_down)
    return client
