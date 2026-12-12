"""Limit wrong logins.

The store runs on one small free web service. The count of wrong tries stays
in memory, so it needs no database table and no extra service. A restart
clears the count. Each gunicorn worker keeps its own count, so with 2 workers
a person can get about twice the tries. That is still far from a free run.
"""

import threading
import time

# Five wrong tries, then a wait of 15 minutes.
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 15 * 60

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
    now = time.monotonic()
    with _lock:
        stamps = _recent(_key(ip, username), now)
        if len(stamps) < MAX_ATTEMPTS:
            return 0
        # The wait ends when enough of the old tries leave the window.
        oldest = stamps[-MAX_ATTEMPTS]
        return max(1, int(WINDOW_SECONDS - (now - oldest)) + 1)


def record_failure(ip, username):
    """Add one wrong try for this address and name."""
    key = _key(ip, username)
    now = time.monotonic()
    with _lock:
        stamps = _recent(key, now)
        stamps.append(now)
        _failures[key] = stamps


def clear(ip, username):
    """Forget the wrong tries after a good login."""
    with _lock:
        _failures.pop(_key(ip, username), None)


def clear_all():
    """Forget every count. Used by the tests."""
    with _lock:
        _failures.clear()
