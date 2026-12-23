"""Tests for the Meesho order handoff and tracking."""

from app.models import MeeshoProduct, Order, OrderItem, db
from app.utils import build_order_sheet


def _place_order(client):
    client.post("/cart/add/1")
    client.post(
        "/checkout",
        data={
            "customer_name": "Handoff Buyer",
            "customer_email": "handoff@example.com",
            "customer_phone": "9777777777",
            "shipping_address": "4 Clip Road, Pune",
        },
    )


def test_checkout_copies_meesho_snapshot(app, client):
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

    _place_order(client)

    with app.app_context():
        item = OrderItem.query.one()
        assert item.meesho_sku == "MSKU-1"
        assert item.meesho_price == 150
        assert item.source_url == "https://www.meesho.com/x/p/1"


def test_admin_handoff_and_tracking_then_customer_sees_tracking(app, client, auth):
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

    _place_order(client)
    with app.app_context():
        order_id = Order.query.one().id

    auth()
    page = client.get(f"/admin/orders/{order_id}")
    assert page.status_code == 200
    assert b"MSKU-1" in page.data
    assert b"Bought on Meesho" in page.data
    assert b"https://www.meesho.com/x/p/1" in page.data

    client.post(f"/admin/orders/{order_id}/meesho", data={"meesho_order_number": "MEESHO-77"})
    client.post(
        f"/admin/orders/{order_id}/tracking",
        data={"tracking_number": "TRK-9", "tracking_courier": "Delhivery"},
    )

    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.meesho_order_number == "MEESHO-77"
        assert order.bought_at is not None
        assert order.tracking_number == "TRK-9"
        assert order.shipped_at is not None
        assert order.status == "shipped"

    page = client.get(f"/order/{order_id}")
    assert b"TRK-9" in page.data
    assert b"Delhivery" in page.data
    assert b"MEESHO-77" not in page.data
    assert b"150" not in page.data


def test_tracking_does_not_change_delivered_status(app, client, auth):
    _place_order(client)
    with app.app_context():
        order = Order.query.one()
        order.status = "delivered"
        order_id = order.id
        db.session.commit()

    auth()
    client.post(f"/admin/orders/{order_id}/tracking", data={"tracking_number": "TRK-9"})

    with app.app_context():
        assert db.session.get(Order, order_id).status == "delivered"


def test_old_order_item_without_snapshot_falls_back_to_linked_product(app, client, auth):
    _place_order(client)
    with app.app_context():
        db.session.add(
            MeeshoProduct(
                meesho_sku="OLD-SKU",
                title="Naruto Keychain",
                meesho_price=150,
                product_id=1,
            )
        )
        order = Order.query.one()
        order_id = order.id
        sheet = build_order_sheet(order, order.items.all())
        db.session.commit()
    assert "SKU OLD-SKU" in sheet

    auth()
    page = client.get(f"/admin/orders/{order_id}")
    assert page.status_code == 200
    assert b"OLD-SKU" in page.data


def test_order_sheet_shows_sku_cost_and_margin(app, client):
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

    _place_order(client)

    with app.app_context():
        order = Order.query.one()
        sheet = build_order_sheet(order, order.items.all())

    assert "SKU MSKU-1" in sheet
    assert "Meesho cost: Rs 150" in sheet
    assert "Margin: Rs 49" in sheet
