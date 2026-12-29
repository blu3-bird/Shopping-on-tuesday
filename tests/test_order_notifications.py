"""Tests for order emails, the outbox and the WhatsApp update link."""

from urllib.parse import unquote

import pytest

from app.models import EmailOutbox, MeeshoProduct, Order, db
from app.services.mail import deliver_pending
from app.utils import whatsapp_update_url

CHECKOUT = {
    "customer_name": "Handoff Buyer",
    "customer_email": "handoff@example.com",
    "customer_phone": "+91 97777-77777",
    "shipping_address": "4 Clip Road, Pune",
}


def _place_order(app, client):
    with app.app_context():
        db.session.add(
            MeeshoProduct(
                meesho_sku="MSKU-1",
                title="Naruto Keychain",
                meesho_price=150,
                source_url="https://www.meesho.com/x/p/1",
                product_id=1,
            )
        )
        db.session.commit()
    client.post("/cart/add/1")
    client.post("/checkout", data=CHECKOUT)
    with app.app_context():
        order = Order.query.one()
        return order.id, order.order_number


def test_checkout_queues_owner_sheet_and_buyer_confirmation(app, client):
    order_id, number = _place_order(app, client)

    with app.app_context():
        rows = EmailOutbox.query.all()
        assert len(rows) == 2
        owner = next(row for row in rows if row.to_address == app.config["SITE_OWNER_EMAIL"])
        buyer = next(row for row in rows if row.to_address == "handoff@example.com")

        assert number in owner.subject
        assert "SKU MSKU-1" in owner.body
        assert "https://www.meesho.com/x/p/1" in owner.body
        assert "Meesho cost: Rs 150" in owner.body
        assert f"/admin/orders/{order_id}" in owner.body

        assert number in buyer.subject
        assert "Naruto Akatsuki Keychain x1" in buyer.body
        assert "Total: Rs 199" in buyer.body
        assert "4 Clip Road, Pune" in buyer.body
        assert "Meesho" not in buyer.body
        assert "MSKU-1" not in buyer.body


def test_deliver_pending_sends_queued_mail_once(app, client, monkeypatch):
    _place_order(app, client)
    monkeypatch.setenv("SMTP_HOST", "smtp.example")
    sent = []

    def fake(to, subject, body):
        sent.append(to)
        return True

    monkeypatch.setattr("app.services.mail.send_email", fake)

    assert deliver_pending() == {"sent": 2, "failed": 0}
    assert len(sent) == 2
    with app.app_context():
        rows = EmailOutbox.query.all()
        assert all(row.status == "sent" and row.sent_at is not None for row in rows)

    assert deliver_pending() == {"sent": 0, "failed": 0}
    assert len(sent) == 2


def test_deliver_pending_retries_are_bounded(app, client, monkeypatch):
    _place_order(app, client)
    monkeypatch.setenv("SMTP_HOST", "smtp.example")
    monkeypatch.setattr("app.services.mail.send_email", lambda *args: False)

    assert deliver_pending(max_attempts=2) == {"sent": 0, "failed": 2}
    assert deliver_pending(max_attempts=2) == {"sent": 0, "failed": 2}
    assert deliver_pending(max_attempts=2) == {"sent": 0, "failed": 0}
    with app.app_context():
        rows = EmailOutbox.query.all()
        assert all(row.status == "failed" and row.attempts == 2 for row in rows)
        assert all("Gave up" in (row.last_error or "") for row in rows)


def test_admin_order_page_has_whatsapp_update_link(app, client, auth):
    order_id, number = _place_order(app, client)

    auth()
    page = client.get(f"/admin/orders/{order_id}")
    preface = "https://wa.me/919777777777?text="
    assert preface.encode() in page.data
    encoded = page.data.decode().split(preface)[1].split('"')[0]
    message = unquote(encoded)
    assert number in message
    assert "pending" in message

    client.post(
        f"/admin/orders/{order_id}/tracking",
        data={"tracking_number": "TRK-9", "tracking_courier": "Delhivery"},
    )
    page = client.get(f"/admin/orders/{order_id}")
    encoded = page.data.decode().split(preface)[1].split('"')[0]
    message = unquote(encoded)
    assert "shipped" in message
    assert "TRK-9" in message
    assert "Delhivery" in message


def test_saving_tracking_queues_the_buyer_email_once(app, client, auth):
    order_id, number = _place_order(app, client)

    auth()
    client.post(
        f"/admin/orders/{order_id}/tracking",
        data={"tracking_number": "TRK-9", "tracking_courier": "Delhivery"},
    )
    with app.app_context():
        rows = EmailOutbox.query.filter(EmailOutbox.subject.like("Tracking%")).all()
        assert len(rows) == 1
        mail = rows[0]
        assert mail.to_address == "handoff@example.com"
        assert number in mail.subject
        assert "Tracking number: TRK-9" in mail.body
        assert "Courier: Delhivery" in mail.body

    # Saving the same tracking again does not queue a second message.
    client.post(
        f"/admin/orders/{order_id}/tracking",
        data={"tracking_number": "TRK-9", "tracking_courier": "Delhivery"},
    )
    with app.app_context():
        assert EmailOutbox.query.filter(EmailOutbox.subject.like("Tracking%")).count() == 1

    # A changed courier sends one new update.
    client.post(
        f"/admin/orders/{order_id}/tracking",
        data={"tracking_number": "TRK-9", "tracking_courier": "BlueDart"},
    )
    with app.app_context():
        assert EmailOutbox.query.filter(EmailOutbox.subject.like("Tracking%")).count() == 2


def test_whatsapp_update_url_handles_phone_formats():
    order = Order(
        order_number="ORD-1",
        customer_name="Asha",
        customer_phone="09777777777",
        status="paid",
    )
    url = whatsapp_update_url(order)
    assert url.startswith("https://wa.me/919777777777?text=")
    assert "ORD-1" in unquote(url)

    order.customer_phone = "9777777777"
    assert whatsapp_update_url(order).startswith("https://wa.me/919777777777?text=")

    order.customer_phone = "123"
    assert whatsapp_update_url(order) is None


def test_missing_smtp_does_not_consume_outbox_attempts(app, client, monkeypatch):
    _place_order(app, client)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        deliver_pending()
    with app.app_context():
        assert all(row.attempts == 0 and row.status == "pending"
                   for row in EmailOutbox.query.all())
