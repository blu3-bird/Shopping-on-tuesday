"""Regression tests for business logic repairs from plan 011."""

from datetime import date, datetime, timedelta

from app import db
from app.models import (
    CartItem, EmailOutbox, MeeshoProduct, Order, OrderItem, Product,
    StockMove,
)
from app.services import meesho
from app.services.mail import queue_email, send_email
from app.services.order_actions import action_details
from app.services.stock import release_stale_orders, release_stock, take_stock
from app.utils import build_order_sheet

CHECKOUT = {
    "customer_name": "Logic Buyer",
    "customer_email": "logic@example.com",
    "customer_phone": "9999999999",
    "shipping_address": "1 Test Street, Pune",
}

CLIP = {
    "title": "Test Item",
    "sku": "SKU-1",
    "price": 100,
    "source_url": "https://www.meesho.com/x/p/SKU-1",
}


def _order(number, **fields):
    values = dict(
        order_number=number,
        customer_name="Logic Buyer",
        customer_email="logic@example.com",
        customer_phone="9999999999",
        shipping_address="1 Test Street, Pune",
        total_amount=199,
        status="pending",
        payment_status="unpaid",
        payment_method="cod",
        created_at=datetime.utcnow(),
    )
    values.update(fields)
    return Order(**values)


def _place_order(client, product_id=2):
    client.post(f"/cart/add/{product_id}")
    return client.post("/checkout", data=CHECKOUT)


def test_expiry_releases_once_and_marks_expired_leaving_queue(app):
    with app.app_context():
        product = db.session.get(Product, 5)
        product.stock = 2
        order = _order(
            "EXP-1", payment_method="prepaid",
            created_at=datetime.utcnow() - timedelta(days=3),
        )
        db.session.add(order)
        db.session.flush()
        db.session.add(OrderItem(order_id=order.id, product_id=5, quantity=2, price=199))
        db.session.commit()

        assert release_stale_orders(hours=48) == 1
        order = db.session.get(Order, order.id)
        assert order.status == "expired"
        assert order.expired_at is not None
        assert order.stock_released_at is not None
        assert db.session.get(Product, 5).stock == 4

        # A cancel after expiry must not return the same units again.
        assert release_stock(order, reason="cancel") == 0
        assert db.session.get(Product, 5).stock == 4
        assert release_stale_orders(hours=48) == 0
        assert action_details(order, True, datetime(2026, 12, 31)) is None


def test_cod_and_bought_orders_do_not_expire(app):
    with app.app_context():
        db.session.get(Product, 5).stock = 4
        old = datetime.utcnow() - timedelta(days=3)
        cod = _order("COD-1", payment_method="cod", created_at=old)
        bought = _order(
            "BUY-1", payment_method="prepaid", created_at=old,
            bought_at=old, meesho_order_number="M-1",
        )
        db.session.add_all([cod, bought])
        db.session.flush()
        db.session.add(OrderItem(order_id=cod.id, product_id=5, quantity=1, price=199))
        db.session.add(OrderItem(order_id=bought.id, product_id=5, quantity=1, price=199))
        db.session.commit()

        assert release_stale_orders(hours=48) == 0
        assert db.session.get(Order, cod.id).status == "pending"
        assert db.session.get(Order, bought.id).status == "pending"
        assert db.session.get(Product, 5).stock == 4


def test_closed_orders_cannot_be_reopened_or_changed(app, client, auth):
    with app.app_context():
        order = _order("CLOSED-1")
        db.session.add(order)
        db.session.commit()
        order_id = order.id

    auth()
    client.post(f"/admin/orders/{order_id}/status", data={"status": "shipped"})
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.status == "shipped"
        assert order.shipped_at is not None

    client.post(f"/admin/orders/{order_id}/status", data={"status": "cancelled"})
    client.post(f"/admin/orders/{order_id}/meesho", data={"meesho_order_number": "M-9"})
    client.post(f"/admin/orders/{order_id}/tracking", data={"tracking_number": "T-9"})
    client.post(f"/admin/orders/{order_id}/status", data={"status": "paid"})
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.status == "cancelled"
        assert order.meesho_order_number is None
        assert order.tracking_number is None


def test_price_only_sync_keeps_sold_out_stock(app):
    with app.app_context():
        row, _ = meesho.save_clip(CLIP)
        meesho.post_selected([row.id], 20)
        product_id = row.product_id
        assert db.session.get(Product, product_id).stock == 1
        assert take_stock(product_id, 1, "order:999:sale") is True
        db.session.commit()
        assert db.session.get(Product, product_id).stock == 0

        meesho.save_clip(dict(CLIP, price=120))
        row = MeeshoProduct.query.filter_by(meesho_sku="SKU-1").one()
        assert meesho.product_changes(row) == ["price"]
        meesho.sync_product(row)
        product = db.session.get(Product, product_id)
        assert product.stock == 0
        assert product.price == 144.0
        assert meesho.product_changes(row) == []


def test_out_of_stock_clip_blocks_cancel_restock(app):
    with app.app_context():
        row, _ = meesho.save_clip(CLIP)
        meesho.post_selected([row.id], 20)
        product_id = row.product_id
        assert take_stock(product_id, 1, "order:998:sale") is True
        order = _order("CANCEL-1")
        db.session.add(order)
        db.session.flush()
        db.session.add(OrderItem(order_id=order.id, product_id=product_id, quantity=1, price=199))
        db.session.commit()

        meesho.save_clip(dict(CLIP, availability="https://schema.org/OutOfStock"))
        order = db.session.get(Order, order.id)
        assert release_stock(order, reason="cancel") == 0
        assert db.session.get(Product, product_id).stock == 0
        assert order.stock_released_at is not None


def test_admin_can_save_zero_stock_and_ledger_records_it(app, client, auth):
    auth()
    response = client.post(
        "/admin/edit-product/1",
        data={
            "name": "Naruto Akatsuki Keychain",
            "price": "199",
            "category": "anime",
            "stock": "0",
            "status": "published",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        product = db.session.get(Product, 1)
        assert product.stock == 0
        assert product.status == "published"
        move = StockMove.query.filter_by(product_id=1, reason="manual").one()
        assert move.delta == -12


def test_general_import_edits_with_zero_stock(app, client, auth):
    with app.app_context():
        row, _ = meesho.save_clip(CLIP)
        meesho.post_selected([row.id], 20)
        product_id = row.product_id

    auth()
    response = client.post(
        f"/admin/edit-product/{product_id}",
        data={
            "name": "Test Item",
            "price": "120",
            "category": "general",
            "stock": "0",
            "status": "published",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        product = db.session.get(Product, product_id)
        assert product.category == "general"
        assert product.stock == 0
        assert product.is_published


def test_draft_cart_add_is_rejected_and_unpublish_blocks_checkout(app, client):
    with app.app_context():
        db.session.get(Product, 2).status = "draft"
        db.session.commit()
    assert client.post("/cart/add/2").status_code == 404

    with app.app_context():
        db.session.get(Product, 2).status = "published"
        db.session.commit()
    client.post("/cart/add/2")
    with app.app_context():
        db.session.get(Product, 2).status = "draft"
        db.session.commit()

    response = client.post("/checkout", data=CHECKOUT, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert Order.query.count() == 0
        assert StockMove.query.filter_by(reason="sale").count() == 0
        assert CartItem.query.count() == 1


def test_checkout_retry_with_same_key_creates_one_order(app, client):
    client.post("/cart/add/2")
    data = dict(CHECKOUT, checkout_key="retry-key-1")
    first = client.post("/checkout", data=data)
    second = client.post("/checkout", data=data)
    assert first.status_code == 302
    assert second.status_code == 302
    assert first.headers["Location"] == second.headers["Location"]

    with app.app_context():
        order = Order.query.one()
        assert order.checkout_key == "retry-key-1"
        assert db.session.get(Product, 2).stock == 4
        assert StockMove.query.filter_by(reason="sale").count() == 1
        assert EmailOutbox.query.count() == 2


def test_checkout_rejects_bad_input_without_creating_order(app, client):
    client.post("/cart/add/2")
    for patch in (
        {"customer_email": "bad"},
        {"customer_phone": "123"},
        {"customer_name": "x" * 101},
    ):
        response = client.post("/checkout", data=dict(CHECKOUT, **patch))
        assert response.status_code == 200
        with app.app_context():
            assert Order.query.count() == 0
            assert CartItem.query.count() == 1
            assert StockMove.query.count() == 0


def test_order_number_collision_retries(app, client, monkeypatch):
    with app.app_context():
        db.session.add(_order("ORD-000001"))
        db.session.commit()

    client.post("/cart/add/2")
    numbers = iter(["ORD-000001", "ORD-000002"])
    monkeypatch.setattr(
        Order, "generate_order_number", staticmethod(lambda: next(numbers))
    )
    response = client.post("/checkout", data=CHECKOUT)
    assert response.status_code == 302
    with app.app_context():
        assert Order.query.count() == 2
        assert Order.query.filter_by(order_number="ORD-000002").one() is not None


def test_admin_price_edit_is_the_charged_price(app, client, auth):
    with app.app_context():
        product = db.session.get(Product, 2)
        product.meesho_price = 200
        product.markup_percentage = 20
        product.price = 240
        db.session.commit()

    auth()
    response = client.post(
        "/admin/edit-product/2",
        data={
            "name": "Attack on Titan Poster",
            "price": "300",
            "category": "anime",
            "stock": "5",
            "status": "published",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    _place_order(client, 2)
    with app.app_context():
        order = Order.query.one()
        assert order.total_amount == 300
        assert order.items.first().price == 300


def test_purchase_and_dispatch_times_are_preserved(app, client, auth):
    _place_order(client)
    with app.app_context():
        order = Order.query.one()
        order_id = order.id
        early = datetime(2026, 1, 1, 10)
        order.bought_at = early
        db.session.commit()

    auth()
    client.post(f"/admin/orders/{order_id}/meesho", data={"meesho_order_number": "M-1"})
    with app.app_context():
        assert db.session.get(Order, order_id).bought_at == early

    client.post(f"/admin/orders/{order_id}/status", data={"status": "shipped"})
    with app.app_context():
        shipped_at = db.session.get(Order, order_id).shipped_at
        assert shipped_at is not None

    client.post(f"/admin/orders/{order_id}/status", data={"status": "delivered"})
    client.post(f"/admin/orders/{order_id}/status", data={"status": "pending"})
    with app.app_context():
        order = db.session.get(Order, order_id)
        assert order.status == "delivered"
        assert order.shipped_at == shipped_at


def test_order_email_uses_public_url_and_log_hides_details(app, client, caplog):
    app.config["PUBLIC_BASE_URL"] = "https://shop.example"
    _place_order(client)
    with app.app_context():
        owner = EmailOutbox.query.filter(
            EmailOutbox.to_address == app.config["SITE_OWNER_EMAIL"]
        ).one()
        assert "https://shop.example/admin/orders/" in owner.body

        with caplog.at_level("WARNING"):
            assert send_email("secret@example.com", "Subject line", "Body with 4 Clip Road") is False
    assert "secret@example.com" not in caplog.text
    assert "Subject line" not in caplog.text
    assert "4 Clip Road" not in caplog.text


def test_duplicate_event_key_queues_one_email(app):
    with app.app_context():
        first = queue_email("buyer@example.com", "Subject", "Body", event_key="order:1:test")
        second = queue_email("buyer@example.com", "Subject", "Body", event_key="order:1:test")
        db.session.commit()
        assert first.id == second.id
        assert EmailOutbox.query.count() == 1


def test_order_snapshot_survives_rename_and_product_archive(app, client, auth):
    _place_order(client)
    with app.app_context():
        order = Order.query.one()
        order_id = order.id
        assert order.dispatch_date is not None
        item = order.items.first()
        assert item.product_name == "Attack on Titan Poster"
        product = db.session.get(Product, 2)
        product.name = "Renamed Poster"
        db.session.commit()
        sheet = build_order_sheet(order, order.items.all())
        assert "Attack on Titan Poster" in sheet
        assert "Renamed Poster" not in sheet

    auth()
    page = client.get(f"/admin/orders/{order_id}")
    assert b"Attack on Titan Poster" in page.data
    assert b"Renamed Poster" not in page.data

    client.post("/admin/delete-product/2")
    with app.app_context():
        product = db.session.get(Product, 2)
        assert product is not None
        assert product.status == "archived"
        assert product.archived_at is not None
    assert client.get("/products/2").status_code == 404


def test_queue_uses_stored_dispatch_date_and_pin_copy_is_honest(app, client):
    with app.app_context():
        order = _order(
            "STORED", created_at=datetime(2026, 12, 20, 8),
            dispatch_date=date(2026, 12, 31),
        )
        db.session.add(order)
        db.session.commit()
        row = action_details(order, True, datetime(2026, 12, 24, 9))
        assert row["dispatch_date"] == date(2026, 12, 31)
        assert row["overdue"] is False

    page = client.get("/products/1")
    assert b"confirms the PIN format" in page.data
    assert b"We ship to every PIN code in India" not in page.data
