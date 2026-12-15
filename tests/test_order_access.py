"""Tests that /order/<id> only shows an order to the right person."""

from app import db
from datetime import datetime

from app.models import Order, User


def _make_order(customer_id=None, name="Other Buyer"):
    order = Order(
        order_number=Order.generate_order_number(),
        customer_id=customer_id,
        customer_name=name,
        customer_email="other@example.com",
        customer_phone="9866666666",
        total_amount=199,
        shipping_address="2 Other Lane, Delhi",
    )
    db.session.add(order)
    db.session.commit()
    return order.id


def _place_order(client):
    """Add a product and check out as a guest."""
    client.post("/cart/add/1")
    client.post(
        "/checkout",
        data={
            "customer_name": "Guest Buyer",
            "customer_email": "guest@example.com",
            "customer_phone": "9855555555",
            "shipping_address": "3 Guest Road, Delhi",
        },
    )


def test_guest_can_open_the_order_they_just_placed(app, client):
    _place_order(client)

    with app.app_context():
        order_id = Order.query.filter_by(customer_name="Guest Buyer").one().id

    response = client.get(f"/order/{order_id}")

    assert response.status_code == 200
    assert b"Order Confirmation" in response.data


def test_guest_cannot_open_a_guessed_order_number(app, client):
    with app.app_context():
        order_id = _make_order()

    response = client.get(f"/order/{order_id}")

    assert response.status_code == 404
    assert b"other@example.com" not in response.data


def test_guest_cannot_open_an_order_for_a_logged_in_customer(app, client):
    with app.app_context():
        customer = User(username="owner", email="owner@example.com", email_verified_at=datetime.utcnow())
        customer.set_password("ownerpass")
        db.session.add(customer)
        db.session.flush()
        order_id = _make_order(customer_id=customer.id, name="Owner Buyer")
        db.session.commit()

    response = client.get(f"/order/{order_id}")

    assert response.status_code == 404


def test_customer_can_open_their_own_order(app, client):
    with app.app_context():
        buyer = User.query.filter_by(username="buyer").one()
        order_id = _make_order(customer_id=buyer.id, name="Buyer")

    client.post(
        "/auth/customer/login",
        data={"username": "buyer", "password": "buyerpass"},
    )

    response = client.get(f"/order/{order_id}")

    assert response.status_code == 200


def test_customer_cannot_open_another_customers_order(app, client):
    with app.app_context():
        other = User(username="other", email="other2@example.com", email_verified_at=datetime.utcnow())
        other.set_password("otherpass")
        db.session.add(other)
        db.session.flush()
        order_id = _make_order(customer_id=other.id, name="Other Buyer")
        db.session.commit()

    client.post(
        "/auth/customer/login",
        data={"username": "buyer", "password": "buyerpass"},
    )

    response = client.get(f"/order/{order_id}")

    assert response.status_code == 404


def test_admin_can_open_any_order(app, client, auth):
    with app.app_context():
        order_id = _make_order(name="Admin View")

    auth()

    response = client.get(f"/order/{order_id}")

    assert response.status_code == 200
