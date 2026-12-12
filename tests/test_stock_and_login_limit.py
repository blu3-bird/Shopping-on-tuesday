"""Checks for stock at checkout and the limit on wrong logins."""

from app import db
from app.models import CartItem, Order, Product
from app.rate_limit import clear_all

CHECKOUT = {
    "customer_name": "Stock Tester",
    "customer_email": "stock@example.com",
    "customer_phone": "9999999999",
    "shipping_address": "1 Test Street, Pune",
}


def test_checkout_takes_stock_off_the_shelf(app, client):
    # Product 2 has 5 in stock.
    client.post("/cart/add/2")
    response = client.post("/checkout", data=CHECKOUT, follow_redirects=True)

    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(Product, 2).stock == 4
        assert Order.query.count() == 1


def test_cart_add_stops_at_stock_and_says_so(app, client):
    # Product 5 has 18 in stock; give it 1 for this check.
    with app.app_context():
        db.session.get(Product, 5).stock = 1
        db.session.commit()

    client.post("/cart/add/5")
    response = client.post("/cart/add/5", follow_redirects=True)

    assert b"Only 1 of Pastel Gel Pens in stock" in response.data
    with app.app_context():
        item = CartItem.query.one()
        assert item.quantity == 1


def test_cart_add_takes_the_quantity_from_the_form(app, client):
    # Product 2 has 5 in stock.
    client.post("/cart/add/2", data={"quantity": 3})

    with app.app_context():
        assert CartItem.query.one().quantity == 3


def test_cart_add_refuses_a_quantity_above_stock(app, client):
    # Product 5 has 18 in stock; give it 2 for this check.
    with app.app_context():
        db.session.get(Product, 5).stock = 2
        db.session.commit()

    response = client.post("/cart/add/5", data={"quantity": 5}, follow_redirects=True)

    assert b"Only 2 of Pastel Gel Pens in stock" in response.data
    with app.app_context():
        assert CartItem.query.count() == 0


def test_cart_add_refuses_an_empty_shelf(app, client):
    # Product 3 has 0 in stock.
    response = client.post("/cart/add/3", follow_redirects=True)

    assert b"out of stock" in response.data
    with app.app_context():
        assert CartItem.query.count() == 0


def test_checkout_refuses_when_stock_falls_short(app, client):
    client.post("/cart/add/2")

    # The last piece sells to someone else before this buyer pays.
    with app.app_context():
        db.session.get(Product, 2).stock = 0
        db.session.commit()

    response = client.post("/checkout", data=CHECKOUT, follow_redirects=True)

    assert b"Not enough stock for: Attack on Titan Poster" in response.data
    with app.app_context():
        assert Order.query.count() == 0


def test_login_stops_after_five_wrong_tries(app, client):
    clear_all()
    try:
        for _ in range(5):
            client.post(
                "/auth/login",
                data={"username": "admin", "password": "wrong-pass"},
                follow_redirects=True,
            )

        # The right password is now refused too.
        response = client.post(
            "/auth/login",
            data={"username": "admin", "password": "adminpass"},
            follow_redirects=True,
        )

        assert b"Too many wrong tries" in response.data
        assert b"Dashboard" not in response.data

        # The shop staff can still buy: a customer login uses its own count.
        customer = client.post(
            "/auth/customer/login",
            data={"username": "buyer", "password": "buyerpass"},
            follow_redirects=True,
        )
        assert b"Welcome Back buyer" in customer.data
    finally:
        clear_all()


def test_login_works_again_after_a_reset(app):
    """A good login clears the count for that name."""
    from app.rate_limit import record_failure, seconds_to_wait, clear

    clear_all()
    try:
        for _ in range(4):
            record_failure("127.0.0.1", "admin")
        assert seconds_to_wait("127.0.0.1", "admin") == 0

        record_failure("127.0.0.1", "admin")
        assert seconds_to_wait("127.0.0.1", "admin") > 0

        clear("127.0.0.1", "admin")
        assert seconds_to_wait("127.0.0.1", "admin") == 0
    finally:
        clear_all()
