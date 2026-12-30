"""Tests that only Admin accounts can reach admin-only routes."""

from app import db
from app.models import Order, Product, User


def _place_order(client):
    """Add a product and check out as a guest, so one Order exists."""
    client.post("/cart/add/1")
    client.post(
        "/checkout",
        data={
            "customer_name": "Guard Buyer",
            "customer_email": "guard@example.com",
            "customer_phone": "9877777777",
            "shipping_address": "1 Guard Street, Delhi",
        },
    )


def _login_as_customer(client):
    return client.post(
        "/auth/customer/login",
        data={"username": "buyer", "password": "buyerpass"},
    )


def test_customer_cannot_open_admin_dashboard(client):
    _login_as_customer(client)

    response = client.get("/admin/")

    assert response.status_code == 302
    assert response.headers["Location"] in ("/", "http://localhost/")


def test_customer_cannot_list_all_orders(app, client):
    _place_order(client)
    _login_as_customer(client)

    response = client.get("/admin/orders")

    assert response.status_code == 302


def test_customer_cannot_read_another_customers_order(app, client):
    _place_order(client)
    _login_as_customer(client)

    with app.app_context():
        order_id = Order.query.one().id

    response = client.get(f"/admin/orders/{order_id}")

    assert response.status_code == 302


def test_customer_cannot_change_order_status(app, client):
    _place_order(client)
    _login_as_customer(client)

    with app.app_context():
        order_id = Order.query.one().id

    response = client.post(f"/admin/orders/{order_id}/status", data={"status": "paid"})

    assert response.status_code == 302
    with app.app_context():
        assert Order.query.get(order_id).status != "paid"


def test_customer_cannot_delete_a_product(app, client):
    _login_as_customer(client)

    response = client.post("/admin/delete-product/1")

    assert response.status_code == 302
    with app.app_context():
        assert Product.query.get(1) is not None


def test_guest_is_sent_to_the_login_page(client):
    response = client.get("/admin/orders")

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_admin_without_the_code_cannot_see_orders(app, client):
    _place_order(client)

    with app.app_context():
        admin = User.query.filter_by(username="admin").one()
        admin.totp_enabled_at = None
        db.session.commit()
        order_id = Order.query.one().id

    client.post("/auth/login", data={"username": "admin", "password": "adminpass"})

    response = client.get(f"/order/{order_id}")
    assert response.status_code == 404

    response = client.get("/admin/orders")
    assert response.status_code == 302
    assert "/auth/totp/setup" in response.headers["Location"]


def test_admin_can_open_the_admin_pages(app, client, auth):
    _place_order(client)

    with app.app_context():
        order_id = Order.query.one().id

    auth()

    assert client.get("/admin/").status_code == 200
    assert client.get("/admin/products").status_code == 200
    assert client.get("/admin/orders").status_code == 200
    assert client.get(f"/admin/orders/{order_id}").status_code == 200

    response = client.post(
        f"/admin/orders/{order_id}/status",
        data={"status": "shipped"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        assert Order.query.get(order_id).status == "shipped"
