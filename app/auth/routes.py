"""
Authentication routes for admin and customer users.

This module defines the routes responsible for handling admin login and logout
functionality, as well as customer registration, login, and logout.

Routes:
    - /login: Display and process the admin login form.
    - /logout: Log out the currently authenticated admin user.
    - /customer/register: Customer registration (GET/POST).
    - /customer/login: Customer login (GET/POST).
    - /customer/logout: Customer logout.
"""

# app/admin/routes.py
from urllib.parse import urlparse

from flask import redirect, request, render_template, url_for, flash
from flask_login import current_user, login_user, logout_user, login_required
from app.auth.forms import adminForm, CustomerRegisterForm, CustomerLoginForm
from app.constants import ROUTE_ADMIN_DASHBOARD
from app.models import Admin, Customer
from app.auth import auth
from app.rate_limit import clear as clear_failures, client_ip, record_failure, seconds_to_wait
from app import db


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

@auth.route('/login', methods=['GET','POST'])
def login():
    """
    Handle admin login functionality.

    Displays the login form (GET) and processes authentication (POST).
    Validates the admin's username and password, logs the user in on success,
    and redirects them to the appropriate dashboard or next requested page.

    If the user is already authenticated, they are redirected to the admin dashboard.

    Returns:
        Response: Rendered login page on GET or failed login.
        Response: Redirect to dashboard or next page on successful login.
    """

    # check if user is already logged in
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

        admin = Admin.query.filter_by(username=username).first()

        if admin is None or not admin.check_password(form.password.data):
            record_failure(ip, username)
            flash("Invalid Username or Password",'error')
            return redirect(url_for('auth.login'))

        clear_failures(ip, username)
        login_user(admin,remember=form.remember_me.data)
        flash(f'Welcome Back {admin.username}!','success')

        next_page = _safe_next_url(request.args.get('next'))

        if next_page:
            return redirect(next_page)
        
        return redirect(url_for(ROUTE_ADMIN_DASHBOARD))
    
    return render_template('auth/login.html', form=form)
    
@auth.route('/logout')
@login_required
def logout():
    """
    Log out the current admin user.

    Logs the user out of the session, flashes a confirmation message,  
    and redirects them back to the main website index page.

    Returns:
        Response: Redirect to the main index page after logout.
    """
    flash('User has been successfully logout!','success')
    logout_user()
    return redirect(url_for('main.index'))


@auth.route('/customer/register', methods=['GET', 'POST'])
def customer_register():
    """
    Handle customer registration.

    Displays the registration form (GET) and processes account creation (POST).
    Validates username, email, and password. Creates a new Customer account
    on success and logs the user in automatically.

    Returns:
        Response: Rendered registration page on GET or failed submission.
        Response: Redirect to homepage on successful registration.
    """

    # check if user is already logged in
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = CustomerRegisterForm()

    if form.validate_on_submit():

        existing_user = Customer.query.filter_by(
            username=form.username.data
        ).first()

        if existing_user:
            flash('Username Already Taken', 'error')
            return render_template('auth/customer_register.html', form=form)

        existing_email = Customer.query.filter_by(
            email=form.email.data
        ).first()

        if existing_email:
            flash('Email Address Already Registered', 'error')
            return render_template('auth/customer_register.html', form=form)

        new_customer = Customer(
            username=form.username.data,
            email=form.email.data
        )

        new_customer.set_password(form.password.data)

        db.session.add(new_customer)
        db.session.commit()

        flash(f'Account "{new_customer.username}" Created Successfully!', 'success')

        login_user(new_customer)
        flash(f'Welcome {new_customer.username}! You are now logged in.', 'success')

        return redirect(url_for('main.index'))

    return render_template('auth/customer_register.html', form=form)


@auth.route('/customer/login', methods=['GET', 'POST'])
def customer_login():
    """
    Handle customer login.

    Displays the login form (GET) and processes authentication (POST).
    Validates username/email and password against the Customer model.
    Logs the user in on success and redirects to homepage.

    Returns:
        Response: Rendered login page on GET or failed submission.
        Response: Redirect to homepage on successful login.
    """

    # check if user is already logged in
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

        # Try to find customer by username or email
        customer = Customer.query.filter_by(
            username=username
        ).first()

        if not customer:
            customer = Customer.query.filter_by(
                email=username
            ).first()

        if customer is None or not customer.check_password(form.password.data):
            record_failure(ip, username)
            flash('Invalid Username/Email or Password', 'error')
            return redirect(url_for('auth.customer_login'))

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
    """
    Log out the current customer user.

    Logs the user out of the session, flashes a confirmation message,
    and redirects them back to the main website index page.

    Returns:
        Response: Redirect to the main index page after logout.
    """
    flash('You have been successfully logged out!', 'success')
    logout_user()
    return redirect(url_for('main.index'))