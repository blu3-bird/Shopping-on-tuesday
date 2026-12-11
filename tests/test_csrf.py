"""Tests that POST forms carry a CSRF token and posts without one are refused.

The test config turns CSRF off, because most tests post plain form data. Each
test here turns it on for the app it uses.
"""

import re

from app.models import Order, Product

TOKEN_RE = re.compile(rb'name="csrf_token" value="([^"]+)"')


def _place_order(client):
    client.post("/cart/add/1")
    client.post(
        "/checkout",
        data={
            "customer_name": "Csrf Buyer",
            "customer_email": "csrf@example.com",
            "customer_phone": "9844444444",
            "shipping_address": "4 Csrf Street, Delhi",
        },
    )


def test_product_page_and_cart_forms_have_a_token(client):
    client.application.config["WTF_CSRF_ENABLED"] = True

    for path in ("/products/1", "/"):
        page = client.get(path)
        assert page.status_code == 200
        assert TOKEN_RE.search(page.data), f"no csrf token on {path}"


def test_post_without_a_token_is_refused(app, client):
    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post("/cart/add/1", data={"quantity": "1"})

    assert response.status_code == 400
    assert b"Add to cart" in client.get("/products/1").data


def test_post_with_a_token_works(app, client):
    app.config["WTF_CSRF_ENABLED"] = True
    token = TOKEN_RE.search(client.get("/products/1").data).group(1)

    response = client.post("/cart/add/1", data={"csrf_token": token})

    assert response.status_code == 302
    assert b'class="cart-count">1<' in client.get("/cart").data


def test_admin_form_without_a_token_cannot_delete_a_product(app, client, auth):
    auth()
    app.config["WTF_CSRF_ENABLED"] = True

    response = client.post("/admin/delete-product/1")

    assert response.status_code == 400
    with app.app_context():
        assert Product.query.get(1) is not None


def test_order_status_form_has_a_real_token(app, client, auth):
    _place_order(client)
    auth()

    with app.app_context():
        assert Order.query.count() == 1

    page = client.get("/admin/orders")
    tokens = TOKEN_RE.findall(page.data)

    assert tokens
    assert all(len(token) > 20 for token in tokens)
