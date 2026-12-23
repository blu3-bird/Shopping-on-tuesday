"""Send a plain-text email for verification and password reset.

Reads SMTP settings from the environment:

    SMTP_HOST, SMTP_PORT (587 default), SMTP_USER, SMTP_PASS, SMTP_FROM

    Render free web services block ports 25, 465 and 587. Use port 2525 there;
    Brevo's relay supports it with STARTTLS.

Without SMTP_HOST the message goes to the app log, so local work needs no
email account. Set the same five values on Render to send real mail.
"""

import os
import smtplib
from email.message import EmailMessage

from flask import current_app


def send_email(to, subject, body):
    """Send one plain-text email. Return False when it only went to the log."""
    host = os.environ.get('SMTP_HOST', '').strip()
    if not host:
        # shortcut: no email account yet; the message shows in the server log.
        current_app.logger.warning(
            'Email not sent (no SMTP_HOST). To: %s | Subject: %s\n%s', to, subject, body
        )
        return False

    try:
        message = EmailMessage()
        message['From'] = os.environ.get('SMTP_FROM') or os.environ.get('SMTP_USER', '')
        message['To'] = to
        message['Subject'] = subject
        message.set_content(body)

        port = int(os.environ.get('SMTP_PORT', '587'))
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            user = os.environ.get('SMTP_USER')
            if user:
                server.login(user, os.environ.get('SMTP_PASS', ''))
            server.send_message(message)
        return True
    except Exception as exc:  # noqa: BLE001 - a mail error must not crash the page
        current_app.logger.error('Email to %s failed: %s', to, exc)
        return False
