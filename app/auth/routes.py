"""Authentication routes for admins and customers.

Routes:
    - /login: Admin login (password, then the 6-digit code when turned on).
    - /logout: Admin logout.
    - /totp: Second step of admin login.
    - /totp/setup: Turn on the admin login code.
    - /customer/register: Create an account, then verify the email.
    - /customer/check-email: Tell the visitor to open the verification link.
    - /customer/login: Customer login by username or email.
    - /customer/logout: Customer logout.
    - /verify/<token>: Open the link from the verification email.
    - /forgot-password: Ask for a reset link.
    - /reset-password/<token>: Set a new password.
"""

from datetime import datetime
from urllib.parse import urlparse

from flask import (current_app, flash, redirect, render_template, request,
                   session, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app import db
from app.auth import auth
from app.auth.forms import (adminForm, CustomerLoginForm, CustomerRegisterForm,
                            ForgotPasswordForm, ResetPasswordForm, TotpForm)
from app.constants import ROUTE_ADMIN_DASHBOARD
from app.models import User, password_tag
from app.rate_limit import clear as clear_failures, client_ip, record_failure, seconds_to_wait
from app.services import totp
from app.services.mail import send_email

VERIFY_MAX_AGE = 48 * 3600
RESET_MAX_AGE = 30 * 60


def _too_many_tries(ip, username):
    """Return a message when this person must wait, else None.

    Five wrong tries in 15 minutes stop further tries for the rest of the
    wait. A good login clears the count.
    """
    wait = seconds_to_wait(ip, username)
    if not wait:
        return None
    minutes = (wait + 59) // 60
    return f'Too many wrong tries. Try again in {minutes} minute' + ('s.' if minutes != 1 else '.')


def _safe_next_url(target):
    """Return a local path to continue to, or None for anything else.

    The login pages read `?next=`. Without this check a link like
    `/auth/login?next=https://evil.example` sends the user to another site
    after a successful login.
    """
    if not target:
        return None
    if not target.startswith('/') or target.startswith('//'):
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return None
    return target


def _make_token(kind, user):
    """Signed token for one purpose, tied to the current password."""
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='sot-auth').dumps(
        {'k': kind, 'u': user.id, 'p': password_tag(user.password_hash)}
    )


def _read_token(kind, token, max_age):
    """Return the user for a good token, else None.

    The token dies when it is too old, when the password changed, or when it
    was made for another purpose.
    """
    try:
        data = URLSafeTimedSerializer(
            current_app.config['SECRET_KEY'], salt='sot-auth'
        ).loads(token, max_age=max_age)
    except BadSignature:
        return None
    if data.get('k') != kind:
        return None
    user = db.session.get(User, data.get('u'))
    if user is None or data.get('p') != password_tag(user.password_hash):
        return None
    return user


def _send_verification_link(user):
    """Send a fresh verification link. Return True when the mail went out."""
    link = url_for('auth.verify_email', token=_make_token('verify', user), _external=True)
    return send_email(
        user.email,
        'Verify your email address',
        f'Hello {user.username},\n\n'
        f'Open this link to verify your email address. It works for 2 days:\n{link}\n',
    )


def _send_reset_link(user):
    link = url_for('auth.reset_password', token=_make_token('reset', user), _external=True)
    send_email(
        user.email,
        'Reset your password',
        f'Hello {user.username},\n\n'
        f'Open this link to set a new password. It works for 30 minutes:\n{link}\n\n'
        f'If you did not ask for this, ignore this email.\n',
    )


@auth.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login. A password is followed by the 6-digit code when it is on."""
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for(ROUTE_ADMIN_DASHBOARD))
        return redirect(url_for('main.index'))

    form = adminForm()

    if form.validate_on_submit():

        ip = client_ip()
        username = form.username.data or ''

        blocked = _too_many_tries(ip, username)
        if blocked:
            flash(blocked, 'error')
            return redirect(url_for('auth.login'))

        admin = User.query.filter_by(username=username, role=User.ROLE_ADMIN).first()

        if admin is None or not admin.check_password(form.password.data):
            record_failure(ip, username)
            flash('Invalid Username or Password', 'error')
            return redirect(url_for('auth.login'))

        clear_failures(ip, username)

        if admin.totp_enabled_at:
            session['totp_user_id'] = admin.id
            session['totp_remember'] = bool(form.remember_me.data)
            # Carry `?next=` through the second step.
            return redirect(url_for('auth.totp_login', next=request.args.get('next')))

        # No code yet: the dashboard guard sends the admin to setup.
        login_user(admin, remember=form.remember_me.data)
        flash(f'Welcome Back {admin.username}!', 'success')

        next_page = _safe_next_url(request.args.get('next'))
        if next_page:
            return redirect(next_page)
        return redirect(url_for(ROUTE_ADMIN_DASHBOARD))

    return render_template('auth/login.html', form=form)


@auth.route('/totp', methods=['GET', 'POST'])
def totp_login():
    """Second step of admin login: check the 6-digit code."""
    user = db.session.get(User, session.get('totp_user_id')) if session.get('totp_user_id') else None
    if user is None or not user.is_admin:
        return redirect(url_for('auth.login'))

    form = TotpForm()
    if form.validate_on_submit():
        ip = client_ip()
        key = 'totp:' + user.username

        blocked = _too_many_tries(ip, key)
        if blocked:
            flash(blocked, 'error')
            return redirect(url_for('auth.login'))

        if totp.verify(user.totp_secret, form.code.data):
            clear_failures(ip, key)
            remember = session.pop('totp_remember', False)
            session.pop('totp_user_id', None)
            login_user(user, remember=remember)
            flash(f'Welcome Back {user.username}!', 'success')
            next_page = _safe_next_url(request.args.get('next'))
            return redirect(next_page or url_for(ROUTE_ADMIN_DASHBOARD))
        record_failure(ip, key)
        flash('Wrong code. Try again.', 'error')

    return render_template('auth/totp_login.html', form=form)


@auth.route('/totp/setup', methods=['GET', 'POST'])
@login_required
def totp_setup():
    """Turn on the admin login code. The admin pages stay closed until then."""
    if not current_user.is_admin:
        return redirect(url_for('main.index'))
    if current_user.totp_enabled_at:
        return redirect(url_for(ROUTE_ADMIN_DASHBOARD))

    if not current_user.totp_secret:
        current_user.totp_secret = totp.new_secret()
        db.session.commit()

    form = TotpForm()
    if form.validate_on_submit():
        if totp.verify(current_user.totp_secret, form.code.data):
            current_user.totp_enabled_at = datetime.utcnow()
            db.session.commit()
            flash('The login code is on. Keep the key in a safe place.', 'success')
            return redirect(url_for(ROUTE_ADMIN_DASHBOARD))
        flash('Wrong code. Try again.', 'error')

    return render_template('auth/totp_setup.html', form=form, secret=current_user.totp_secret)


@auth.route('/logout')
@login_required
def logout():
    """Log out the current admin user."""
    flash('User has been successfully logout!', 'success')
    logout_user()
    return redirect(url_for('main.index'))


@auth.route('/customer/register', methods=['GET', 'POST'])
def customer_register():
    """Create a customer account, then send the verification link."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = CustomerRegisterForm()

    if form.validate_on_submit():

        if User.query.filter_by(username=form.username.data).first():
            flash('Username Already Taken', 'error')
            return render_template('auth/customer_register.html', form=form)

        email = form.email.data.strip().lower()
        if User.query.filter(db.func.lower(User.email) == email).first():
            flash('Email Address Already Registered', 'error')
            return render_template('auth/customer_register.html', form=form)

        new_user = User(
            username=form.username.data,
            email=form.email.data.strip().lower(),
            role=User.ROLE_CUSTOMER,
        )
        new_user.set_password(form.password.data)

        db.session.add(new_user)
        db.session.commit()

        sent = _send_verification_link(new_user)
        session['verify_email'] = new_user.email
        session['verify_sent'] = bool(sent)
        return redirect(url_for('auth.check_email'))

    return render_template('auth/customer_register.html', form=form)


@auth.route('/customer/check-email')
def check_email():
    """Tell the visitor to open the link we sent, or that the mail failed."""
    email = session.pop('verify_email', None)
    sent = session.pop('verify_sent', False)
    if not email:
        return redirect(url_for('auth.customer_login'))
    return render_template('auth/check_email.html', email=email, sent=sent)


@auth.route('/customer/login', methods=['GET', 'POST'])
def customer_login():
    """Customer login by username or email. The email must be verified."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = CustomerLoginForm()

    if form.validate_on_submit():

        ip = client_ip()
        username = form.username.data or ''

        blocked = _too_many_tries(ip, username)
        if blocked:
            flash(blocked, 'error')
            return redirect(url_for('auth.customer_login'))

        customer = User.query.filter_by(role=User.ROLE_CUSTOMER, username=username).first()
        if not customer:
            customer = User.query.filter(
                User.role == User.ROLE_CUSTOMER,
                db.func.lower(User.email) == username.strip().lower(),
            ).first()

        if customer is None or not customer.check_password(form.password.data):
            record_failure(ip, username)
            flash('Invalid Username/Email or Password', 'error')
            return redirect(url_for('auth.customer_login'))

        if not customer.is_verified:
            sent = _send_verification_link(customer)
            session['verify_email'] = customer.email
            session['verify_sent'] = bool(sent)
            return redirect(url_for('auth.check_email'))

        clear_failures(ip, username)
        login_user(customer, remember=form.remember_me.data)
        flash(f'Welcome Back {customer.username}!', 'success')

        next_page = _safe_next_url(request.args.get('next'))
        if next_page:
            return redirect(next_page)
        return redirect(url_for('main.index'))

    return render_template('auth/customer_login.html', form=form)


@auth.route('/customer/logout')
@login_required
def customer_logout():
    """Log out the current customer user."""
    flash('You have been successfully logged out!', 'success')
    logout_user()
    return redirect(url_for('main.index'))


@auth.route('/verify/<token>')
def verify_email(token):
    """Open the link from the verification email."""
    user = _read_token('verify', token, VERIFY_MAX_AGE)
    if user is None:
        flash('That link is not valid or has expired. Log in to get a new one.', 'error')
        return redirect(url_for('auth.customer_login'))

    if not user.email_verified_at:
        user.email_verified_at = datetime.utcnow()
        db.session.commit()

    flash('Email verified. You can log in now.', 'success')
    return redirect(url_for('auth.customer_login'))


@auth.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Ask for a reset link. The answer never says if the email is known."""
    form = ForgotPasswordForm()

    if form.validate_on_submit():
        ip = client_ip()
        email = (form.email.data or '').strip().lower()

        blocked = _too_many_tries(ip, 'reset:' + email)
        if blocked:
            flash(blocked, 'error')
            return redirect(url_for('auth.forgot_password'))

        record_failure(ip, 'reset:' + email)

        user = User.query.filter(db.func.lower(User.email) == email).first()
        if user is not None:
            _send_reset_link(user)

        flash('If that email is with us, a reset link is on its way.', 'success')
        return redirect(url_for('auth.customer_login'))

    return render_template('auth/forgot_password.html', form=form)


@auth.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """Set a new password from the reset link.

    The new password gives a new login id, so every old session is logged out.
    Opening the link also proves the email, so the account counts as verified.
    """
    user = _read_token('reset', token, RESET_MAX_AGE)
    if user is None:
        flash('That link is not valid or has expired. Ask for a new one.', 'error')
        return redirect(url_for('auth.forgot_password'))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        if not user.email_verified_at:
            user.email_verified_at = datetime.utcnow()
        db.session.commit()
        flash('Password changed. Log in with the new password.', 'success')
        return redirect(url_for('auth.customer_login'))

    return render_template('auth/reset_password.html', form=form)
