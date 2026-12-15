"""Route guards for role-based access.

Flask-Login only knows that a user is logged in. This module adds a second
check: is the logged-in user an Admin account, or a Customer account?
"""

from functools import wraps

from flask import flash, redirect, url_for
from flask_login import current_user


def admin_required(view):
    """Allow only logged-in Admin accounts to run the view.

    A guest goes to the admin login page. A logged-in customer goes back to
    the storefront with a message. Both cases keep customer data private.
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin:
            flash("Admin access only", "error")
            return redirect(url_for("main.index"))
        # An admin must turn on the login code before the pages open.
        if not current_user.totp_enabled_at:
            return redirect(url_for("auth.totp_setup"))
        return view(*args, **kwargs)

    return wrapped
