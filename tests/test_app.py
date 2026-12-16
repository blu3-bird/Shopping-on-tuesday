"""Route and business-flow tests for the Tuesday Drop storefront."""

from app import db
from app.models import Cart, CartItem, Order, User


def test_home_page_has_drop_hero_and_ticker(client):
    response = client.get("/")

    assert response.status_code == 200
    body = response.data
    assert b"The Tuesday" in body
    assert b"New drop every Tuesday" in body
    assert b"Next drop in" in body
    assert b"Shop by shelf" in body
    assert b"This week's finds" in body


def test_products_page_lists_all_products_with_filters(client):
    response = client.get("/products")

    assert response.status_code == 200
    body = response.data
    assert b"6 shown" in body
    assert b'data-filter="all"' in body
    assert b'data-filter="anime"' in body
    assert b'data-filter="stationery"' in body
    assert b'data-sort="price-asc"' in body
    assert body.count(b"product-card") >= 6


def test_product_detail_has_gallery_buy_box_and_sticky_bar(client):
    response = client.get("/products/1")

    assert response.status_code == 200
    body = response.data
    assert b"Naruto Akatsuki Keychain" in body
    assert "₹199".encode() in body
    assert b"/cart/add/1" in body
    assert b"sticky-buy" in body
    assert b"Cash on delivery" in body


def test_unknown_product_renders_404_page(client):
    response = client.get("/products/9999")

    assert response.status_code == 404
    assert b"404" in response.data
    assert b"Return to homepage" in response.data


def test_inr_filter_formats_whole_and_paise_values(app):
    inr = app.jinja_env.filters["inr"]

    assert inr(199) == "₹199"
    assert inr(199.0) == "₹199"
    assert inr(199.5) == "₹199.50"
    assert inr(1234) == "₹1,234"
    assert inr("bad") == "bad"


def test_guest_cart_adds_item_and_header_shows_count(client):
    response = client.post("/cart/add/1", follow_redirects=True)

    assert response.status_code == 200
    assert b'class="cart-count">1<' in response.data
    assert b"Naruto Akatsuki Keychain" in response.data

    page = client.get("/cart")
    assert page.status_code == 200
    assert b"Naruto Akatsuki Keychain" in page.data
    assert "₹199".encode() in page.data


def test_cart_add_is_idempotent_per_product(client):
    client.post("/cart/add/1")
    client.post("/cart/add/1")

    page = client.get("/cart")
    assert b'class="cart-count">2<' in page.data or b'value="2"' in page.data


def test_empty_checkout_redirects_to_cart(client):
    response = client.get("/checkout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/cart")


def test_checkout_creates_order_with_inr_total(app, client):
    client.post("/cart/add/2")

    response = client.post(
        "/checkout",
        data={
            "customer_name": "Test Buyer",
            "customer_email": "buyer@example.com",
            "customer_phone": "9999999999",
            "shipping_address": "1 Test Street, Pune",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"ORD-" in response.data
    assert "₹249".encode() in response.data

    with app.app_context():
        order = Order.query.one()
        assert order.customer_name == "Test Buyer"
        assert order.total_amount == 249
        assert order.items.count() == 1
        assert CartItem.query.count() == 0


def test_admin_area_requires_login(client):
    response = client.get("/admin/")

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_admin_login_opens_dashboard(client, auth):
    response = auth()

    assert response.status_code == 200
    assert b"Dashboard" in response.data or b"dashboard" in response.data
    assert b"6" in response.data


def test_customer_registration_creates_account(app, client):
    response = client.post(
        "/auth/customer/register",
        data={
            "username": "newbuyer",
            "email": "new@example.com",
            "password": "secret1@3",
            "confirm_password": "secret1@3",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        customer = User.query.filter_by(username="newbuyer").first()
        assert customer is not None
        assert customer.check_password("secret1@3")
        assert not customer.is_verified


def test_logged_in_customer_uses_own_cart(app, client):
    client.post(
        "/auth/customer/login",
        data={"username": "buyer", "password": "buyerpass"},
    )
    client.post("/cart/add/1")

    with app.app_context():
        customer = User.query.filter_by(username="buyer").one()
        cart = Cart.query.filter_by(customer_id=customer.id).one()
        assert cart.item_count == 1
