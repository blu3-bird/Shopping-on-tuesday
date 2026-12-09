"""Tests for the delivery estimate and the supplier order sheet."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.models import Order
from app.utils import delivery_window

IST = ZoneInfo("Asia/Kolkata")


def test_delivery_window_before_cutoff_dispatches_same_day():
    now = datetime(2026, 12, 9, 10, 0, tzinfo=IST)  # Wednesday

    window = delivery_window(now)

    assert window["same_day"] is True
    assert window["dispatch"] == date(2026, 12, 9)
    assert window["earliest"] == date(2026, 12, 14)  # 3 working days later
    assert window["latest"] == date(2026, 12, 17)
    assert "Dispatches Wed, 09 Dec" == window["dispatch_label"]
    assert window["cutoff_label"] == "4 pm"


def test_delivery_window_after_cutoff_dispatches_next_working_day():
    now = datetime(2026, 12, 9, 17, 0, tzinfo=IST)

    window = delivery_window(now)

    assert window["same_day"] is False
    assert window["dispatch"] == date(2026, 12, 10)
    assert window["earliest"] == date(2026, 12, 15)


def test_delivery_window_skips_the_weekend():
    now = datetime(2026, 12, 12, 12, 0, tzinfo=IST)  # Saturday

    window = delivery_window(now)

    assert window["same_day"] is False
    assert window["dispatch"] == date(2026, 12, 14)  # Monday
    assert window["earliest"] == date(2026, 12, 17)
    assert window["latest"] == date(2026, 12, 22)


def test_product_page_shows_dated_delivery_estimate(client):
    response = client.get("/products/1")

    assert response.status_code == 200
    assert b"Dispatches " in response.data
    assert b"data-arrival=" in response.data
    assert b"3\xe2\x80\x936 working days" not in response.data


def test_checkout_shows_delivery_estimate(client):
    client.post("/cart/add/1")

    response = client.get("/checkout")

    assert response.status_code == 200
    assert b"Estimated delivery:" in response.data


def test_admin_order_page_has_supplier_sheet_and_links(app, client, auth):
    client.post("/cart/add/1")
    client.post(
        "/checkout",
        data={
            "customer_name": "Sheet Buyer",
            "customer_email": "sheet@example.com",
            "customer_phone": "9888888888",
            "shipping_address": "9 Print Lane, Delhi",
        },
    )

    with app.app_context():
        order = Order.query.one()
        order_id = order.id

    auth()
    response = client.get(f"/admin/orders/{order_id}")

    assert response.status_code == 200
    body = response.data
    assert b"Supplier order sheet" in body
    assert b"https://www.meesho.com/naruto-keychain/p/abc123" in body
    assert b"Sheet Buyer" in body
    assert b"9 Print Lane, Delhi" in body
    assert b"Copy order sheet" in body
