"""Limit wrong logins.

The count of wrong tries lives in Redis when the app has a Redis session
store, so it survives a restart and is the same in every worker. Without
Redis it stays in memory, so local work and the tests need nothing extra.

Redis costs one write per wrong try and one read per try. A good login
deletes one key. Five wrong tries stop a name for 15 minutes.
"""

import threading
import time

import redis

# Five wrong tries, then a wait of 15 minutes.
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 15 * 60

# Namespace for the Redis keys, next to the session keys.
KEY_PREFIX = 'sot:login:'

_lock = threading.Lock()
_failures = {}


def client_ip():
    """Return the visitor's address.

    Render puts the real address in `X-Forwarded-For`; the first entry is the
    visitor. Without the header (a local run), use the socket address.
    """
    from flask import request

    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        first = forwarded.split(',')[0].strip()
        if first:
            return first
    return request.remote_addr or 'unknown'


def _key(ip, username):
    return (ip or 'unknown') + '|' + (username or '').strip().lower()


def _redis():
    """Return the Redis client of the session store, or None."""
    from flask import current_app, has_app_context

    if not has_app_context():
        return None
    return current_app.extensions.get('redis_session')


def _redis_key(key):
    return KEY_PREFIX + key


def _redis_wait(client, key):
    """Seconds left to wait, from the count in Redis."""
    count = client.get(_redis_key(key))
    if not count or int(count) < MAX_ATTEMPTS:
        return 0
    ttl = client.ttl(_redis_key(key))
    # A missing expiry is a broken key: give it the full window back.
    return max(1, int(ttl)) if ttl and ttl > 0 else WINDOW_SECONDS


def _redis_record(client, key):
    """Add one wrong try in Redis, and start the window on the first one."""
    redis_key = _redis_key(key)
    if client.incr(redis_key) == 1:
        client.expire(redis_key, WINDOW_SECONDS)


def _redis_clear(client, key):
    client.delete(_redis_key(key))


def _recent(key, now):
    """Return the recent stamps for a key and drop the old ones."""
    stamps = [stamp for stamp in _failures.get(key, []) if now - stamp < WINDOW_SECONDS]
    if stamps:
        _failures[key] = stamps
    else:
        _failures.pop(key, None)
    return stamps


def seconds_to_wait(ip, username):
    """Return the seconds left to wait, or 0 when the caller may try now."""
    key = _key(ip, username)

    client = _redis()
    if client is not None:
        try:
            return _redis_wait(client, key)
        except (redis.RedisError, OSError):
            pass  # A dead store must not lock the door.

    now = time.monotonic()
    with _lock:
        stamps = _recent(key, now)
        if len(stamps) < MAX_ATTEMPTS:
            return 0
        # The wait ends when enough of the old tries leave the window.
        oldest = stamps[-MAX_ATTEMPTS]
        return max(1, int(WINDOW_SECONDS - (now - oldest)) + 1)


def record_failure(ip, username):
    """Add one wrong try for this address and name."""
    key = _key(ip, username)

    client = _redis()
    if client is not None:
        try:
            _redis_record(client, key)
            return
        except (redis.RedisError, OSError):
            pass  # Keep the count in memory while the store is away.

    now = time.monotonic()
    with _lock:
        stamps = _recent(key, now)
        stamps.append(now)
        _failures[key] = stamps


def clear(ip, username):
    """Forget the wrong tries after a good login."""
    key = _key(ip, username)

    client = _redis()
    if client is not None:
        try:
            _redis_clear(client, key)
        except (redis.RedisError, OSError):
            pass

    with _lock:
        _failures.pop(key, None)


def clear_all():
    """Forget every count. Used by the tests."""
    with _lock:
        _failures.clear()
