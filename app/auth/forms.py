"""
Forms used for admin authentication within the application.

This module defines the login form required for admin access. It includes
validation for username, password, and an optional "remember me" flag.
These forms ensure secure and consistent authentication handling for admin users.
"""

from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, EmailField
from wtforms.validators import DataRequired, Length, EqualTo, ValidationError


def strong_password(form, field):
    """Require a letter, a number and '@' in a new password."""
    value = field.data or ''
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value) or '@' not in value:
        raise ValidationError("Password must contain a letter, a number and '@'.")

class adminForm(FlaskForm):
    """
    Form used for authenticating an admin user.

    This form validates the admin's login credentials, including username
    and password, and optionally supports a "remember me" login session.

    Fields:
        username (StringField): Admin username. Required; must be 3–40 characters.
        password (PasswordField): Admin password. Required.
        remember_me (BooleanField): Optional flag to remember the user’s session.
        submit (SubmitField): Button to submit the login form.

    Returns:
        adminForm: A validated form instance used for admin authentication.
    """

    # Validation constants
    USERNAME_MIN_LENGTH = 3
    USERNAME_MAX_LENGTH = 40

    username = StringField('Username', validators=[
        DataRequired(message='Username is required!'),
        Length(min=USERNAME_MIN_LENGTH, max=USERNAME_MAX_LENGTH,
               message=f'Username must be between {USERNAME_MIN_LENGTH} and {USERNAME_MAX_LENGTH}.')
    ])

    password = PasswordField('Password',validators=[DataRequired(message='Password is required!')])

    remember_me = BooleanField('Remember Me')

    submit = SubmitField('Login')


class CustomerRegisterForm(FlaskForm):
    """
    Form used for customer registration.

    Fields:
        username (StringField): Customer username. Required; 3–50 characters.
        email (EmailField): Customer email. Required; valid email format.
        password (PasswordField): Customer password. Required; 6–50 characters.
        confirm_password (PasswordField): Password confirmation. Must match password.
        submit (SubmitField): Button to submit the registration form.
    """

    username = StringField('Username', validators=[
        DataRequired(message='Username is required!'),
        Length(min=3, max=50, message='Username must be between 3 and 50 characters.')
    ],
    render_kw={'placeholder': 'yourname'}
    )

    email = EmailField('Email Address', validators=[
        DataRequired(message='Email is required!'),
        Length(max=120, message='Email must be less than 120 characters.')
    ],
    render_kw={'placeholder': 'you@example.com'}
    )

    password = PasswordField('Password', validators=[
        DataRequired(message='Password is required!'),
        Length(min=6, max=50, message='Password must be between 6 and 50 characters.'),
        strong_password
    ],
    render_kw={'placeholder': 'Enter your password'}
    )

    confirm_password = PasswordField('Confirm Password', validators=[
        DataRequired(message='Please confirm your password!'),
        EqualTo('password', message='Passwords do not match.')
    ],
    render_kw={'placeholder': 'Confirm your password'}
    )

    submit = SubmitField('Create Account')


class ForgotPasswordForm(FlaskForm):
    """Ask for a password reset link by email address."""

    email = EmailField('Email Address', validators=[
        DataRequired(message='Email is required!'),
        Length(max=120, message='Email must be less than 120 characters.')
    ])

    submit = SubmitField('Send Reset Link')


class ResetPasswordForm(FlaskForm):
    """Choose a new password from the reset link."""

    password = PasswordField('New Password', validators=[
        DataRequired(message='Password is required!'),
        Length(min=6, max=50, message='Password must be between 6 and 50 characters.'),
        strong_password
    ])

    confirm_password = PasswordField('Confirm New Password', validators=[
        DataRequired(message='Please confirm your password!'),
        EqualTo('password', message='Passwords do not match.')
    ])

    submit = SubmitField('Change Password')


class TotpForm(FlaskForm):
    """The 6-digit code from the authenticator app."""

    code = StringField('6-digit code', validators=[
        DataRequired(message='The code is required!'),
        Length(min=6, max=6, message='The code has 6 digits.')
    ], render_kw={'placeholder': '123456', 'autocomplete': 'one-time-code', 'inputmode': 'numeric'})

    submit = SubmitField('Check Code')


class CustomerLoginForm(FlaskForm):
    """
    Form used for customer login.

    Fields:
        username (StringField): Customer username or email. Required.
        password (PasswordField): Customer password. Required.
        remember_me (BooleanField): Optional flag to remember the session.
        submit (SubmitField): Button to submit the login form.
    """

    username = StringField('Username or Email', validators=[
        DataRequired(message='Username or email is required!')
    ],
    render_kw={'placeholder': 'yourname or you@example.com'}
    )

    password = PasswordField('Password', validators=[
        DataRequired(message='Password is required!')
    ],
    render_kw={'placeholder': 'Enter your password'}
    )

    remember_me = BooleanField('Remember Me')

    submit = SubmitField('Log In')