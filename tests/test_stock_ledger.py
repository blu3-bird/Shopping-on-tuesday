"""Checks for the shelf guard: the last unit, the ledger and a cancel."""

from datetime import datetime, timedelta

from app import db
from app.models import Order, OrderItem, Product, StockMove
from app.services.stock import release_stale_orders, release_stock, take_stock

CHECKOUT = {
    "customer_name": "Stock Tester",
    "customer_email": "stock@example.com",
    "customer_phone": "9999999999",
    "shipping_address": "1 Test Street, Pune",
}


def _make_order(product_id, quantity=1, days_ago=0):
    """Make an unpaid order without the checkout page."""
    order = Order(
        order_number=Order.generate_order_number(),
        customer_name="Holder",
        customer_email="holder@example.com",
        customer_phone="9999999999",
        total_amount=199 * quantity,
        status="pending",
        payment_status="unpaid",
        payment_method="prepaid",
        shipping_address="2 Test Street, Pune",
        created_at=datetime.utcnow() - timedelta(days=days_ago),
    )
    db.session.add(order)
    db.session.flush()
    db.session.add(
        OrderItem(
            order_id=order.id,
            product_id=product_id,
            quantity=quantity,
            price=199,
        )
    )
    db.session.commit()
    return order


def test_two_buyers_cannot_take_the_last_unit(app):
    with app.app_context():
        # Product 5 has 18; give it 1 for this check.
        product = db.session.get(Product, 5)
        product.stock = 1
        db.session.commit()

        assert take_stock(5, 1, "order:1:sale") is True
        assert take_stock(5, 1, "order:2:sale") is False

        db.session.commit()
        assert db.session.get(Product, 5).stock == 0


def test_the_same_sale_is_not_taken_two_times(app):
    with app.app_context():
        db.session.get(Product, 5).stock = 3
        db.session.commit()

        take_stock(5, 2, "order:7:sale")
        take_stock(5, 2, "order:7:sale")
        db.session.commit()

        assert db.session.get(Product, 5).stock == 1
        assert StockMove.query.filter_by(ref="order:7:sale").count() == 1


def test_checkout_writes_one_sale_row_for_each_line(app, client):
    client.post("/cart/add/2")
    client.post("/checkout", data=CHECKOUT, follow_redirects=True)

    with app.app_context():
        order = Order.query.one()
        move = StockMove.query.one()

        assert move.product_id == 2
        assert move.delta == -1
        assert move.reason == "sale"
        assert move.ref == f"order:{order.id}:sale"
        assert db.session.get(Product, 2).stock == 4


def test_cancel_gives_the_units_back_one_time(app):
    with app.app_context():
        db.session.get(Product, 5).stock = 4
        db.session.commit()
        order = _make_order(5, quantity=2)
        db.session.get(Product, 5).stock = 2

        assert release_stock(order, reason="cancel") == 2
        db.session.commit()
        assert db.session.get(Product, 5).stock == 4

        # A second cancel must not add the units again.
        assert release_stock(order, reason="cancel") == 0
        db.session.commit()
        assert db.session.get(Product, 5).stock == 4


def test_cancel_button_in_the_admin_panel_gives_the_units_back(app, client, auth):
    client.post("/cart/add/2")
    client.post("/checkout", data=CHECKOUT, follow_redirects=True)

    with app.app_context():
        order_id = Order.query.one().id
        assert db.session.get(Product, 2).stock == 4

    auth()
    client.post(f"/admin/orders/{order_id}/status", data={"status": "cancelled"})

    with app.app_context():
        assert db.session.get(Product, 2).stock == 5
        assert StockMove.query.filter_by(reason="cancel").count() == 1


def test_stale_unpaid_order_gives_the_units_back(app):
    with app.app_context():
        db.session.get(Product, 5).stock = 2
        db.session.commit()
        _make_order(5, quantity=2, days_ago=3)

        assert release_stale_orders(hours=48) == 1
        assert db.session.get(Product, 5).stock == 4

        # A second run has nothing to do.
        assert release_stale_orders(hours=48) == 0
