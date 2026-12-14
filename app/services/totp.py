"""Time-based one-time codes for admin login (RFC 6238).

Standard library only: the same 6-digit codes that Google Authenticator
and similar apps show. `verify()` accepts the code for the current step
and one step either side, so a small clock drift does not block login.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time

STEP = 30
DIGITS = 6


def new_secret():
    """Return a new random base32 key (20 bytes, the RFC 6238 size)."""
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip('=')


def code(secret, for_time=None):
    """Return the 6-digit code for the secret at time `for_time` (default now)."""
    key = base64.b32decode(secret.upper() + '=' * (-len(secret) % 8))
    counter = int((time.time() if for_time is None else for_time) // STEP)
    digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(number % 10 ** DIGITS).zfill(DIGITS)


def verify(secret, value, window=1):
    """True when `value` matches the code for now, or one step either side."""
    if not secret:
        return False
    value = (value or '').strip()
    now = time.time()
    return any(
        hmac.compare_digest(code(secret, now + step * STEP), value)
        for step in range(-window, window + 1)
    )
