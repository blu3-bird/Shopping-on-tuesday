"""Send plain-text email and keep a retry outbox for order messages.

Reads SMTP settings from the environment:

    SMTP_HOST, SMTP_PORT (587 default), SMTP_USER, SMTP_PASS, SMTP_FROM

    Render free web services block ports 25, 465 and 587. Use port 2525 there;
    Brevo's relay supports it with STARTTLS.

Without SMTP_HOST the message is not sent. Order email is saved in the
`email_outbox` table first and sent later by `flask send-emails`, so a slow
mail server does not delay checkout or tracking saves.
"""

import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

from flask import current_app

from app import db
from app.models import EmailOutbox

MAX_ATTEMPTS = 5


def send_email(to, subject, body):
    """Send one plain-text email. Return False when it only went to the log."""
    host = os.environ.get('SMTP_HOST', '').strip()
    if not host:
        # Do not write buyer details or message bodies to the log.
        current_app.logger.warning(
            'Email not sent (no SMTP_HOST). Subject: %s', subject
        )
        return False

    try:
        message = EmailMessage()
        message['From'] = os.environ.get('SMTP_FROM') or os.environ.get('SMTP_USER', '')
        message['To'] = to
        message['Subject'] = subject
        message.set_content(body)

        port = int(os.environ.get('SMTP_PORT') or '587')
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


def queue_email(to, subject, body, event_key=None):
    """Add an email to the outbox in the current transaction.

    The same `event_key` makes only one row, so a retry does not queue the
    same message again. Return the outbox row.
    """
    if event_key:
        existing = EmailOutbox.query.filter_by(event_key=event_key).first()
        if existing is not None:
            return existing
    row = EmailOutbox(
        to_address=to,
        subject=subject,
        body=body,
        event_key=event_key,
        status='pending',
        attempts=0,
    )
    db.session.add(row)
    return row


def deliver_pending(max_attempts=MAX_ATTEMPTS, limit=50):
    """Send queued email with a bounded number of tries. Return counts."""
    if not os.environ.get('SMTP_HOST', '').strip():
        raise RuntimeError('SMTP_HOST is not set; queued emails were not changed')

    # Snapshot IDs so a failed message is tried only once per invocation.
    ids = [row.id for row in (
        db.session.query(EmailOutbox.id)
        .filter(EmailOutbox.status.in_(('pending', 'failed')),
                EmailOutbox.attempts < max_attempts)
        .order_by(EmailOutbox.id.asc()).limit(limit).all()
    )]
    sent = 0
    failed = 0
    for row_id in ids:
        row = (EmailOutbox.query.filter_by(id=row_id)
               .filter(EmailOutbox.status.in_(('pending', 'failed')),
                       EmailOutbox.attempts < max_attempts)
               .with_for_update(skip_locked=True).first())
        if row is None:
            db.session.rollback()
            continue
        row.attempts += 1
        try:
            ok = send_email(row.to_address, row.subject, row.body)
        except Exception:  # noqa: BLE001 - a mail error must not stop the batch
            ok = False
        if ok:
            row.status = 'sent'
            row.sent_at = datetime.utcnow()
            row.last_error = None
            sent += 1
        else:
            row.status = 'failed'
            failed += 1
            row.last_error = (f'Gave up after {row.attempts} tries'
                              if row.attempts >= max_attempts else 'Send failed; will retry')
        # Persist each result before attempting the next message.
        db.session.commit()
    return {'sent': sent, 'failed': failed}
