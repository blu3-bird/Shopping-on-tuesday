"""Tests for new-order emails and the WhatsApp update link."""

from urllib.parse import unquote

from app.models import MeeshoProduct, Order, db
from app.utils import whatsapp_update_url

CHECKOUT = {
    "customer_name": "Handoff Buyer",
    "customer_email": "handoff@example.com",
    "customer_phone": "+91 97777-77777",
    "shipping_address": "4 Clip Road, Pune",
}


def _capture_mail(monkeypatch):
    sent = []

    def fake(to, subject, body):
        sent.append({"to": to, "subject": subject, "body": body})
        return True

    monkeypatch.setattr("app.customer.routes.send_email", fake)
    return sent


def _place_order(app, client, monkeypatch):
    sent = _capture_mail(monkeypatch)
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
        return sent, order.id, order.order_number


def test_checkout_emails_owner_sheet_and_buyer_confirmation(app, client, monkeypatch):
    sent, order_id, number = _place_order(app, client, monkeypatch)

    assert len(sent) == 2
    owner = next(m for m in sent if m["to"] == app.config["SITE_OWNER_EMAIL"])
    buyer = next(m for m in sent if m["to"] == "handoff@example.com")

    assert number in owner["subject"]
    assert "SKU MSKU-1" in owner["body"]
    assert "https://www.meesho.com/x/p/1" in owner["body"]
    assert "Meesho cost: Rs 150" in owner["body"]
    assert f"/admin/orders/{order_id}" in owner["body"]

    assert number in buyer["subject"]
    assert "Naruto Akatsuki Keychain x1" in buyer["body"]
    assert "Total: Rs 199" in buyer["body"]
    assert "4 Clip Road, Pune" in buyer["body"]
    assert "Meesho" not in buyer["body"]
    assert "MSKU-1" not in buyer["body"]


def test_admin_order_page_has_whatsapp_update_link(app, client, auth, monkeypatch):
    _, order_id, number = _place_order(app, client, monkeypatch)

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


def test_saving_tracking_emails_the_buyer(app, client, auth, monkeypatch):
    sent, order_id, number = _place_order(app, client, monkeypatch)
    sent.clear()

    auth()
    client.post(
        f"/admin/orders/{order_id}/tracking",
        data={"tracking_number": "TRK-9", "tracking_courier": "Delhivery"},
    )

    assert len(sent) == 1
    mail = sent[0]
    assert mail["to"] == "handoff@example.com"
    assert number in mail["subject"]
    assert "Tracking number: TRK-9" in mail["body"]
    assert "Courier: Delhivery" in mail["body"]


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
