"""Queue rules, calendar boundaries, and the admin-only page on PostgreSQL."""

from datetime import datetime, timedelta

import pytest

from app.models import MeeshoProduct, Order, OrderItem, User, db
from app.services.order_actions import action_details, needs_action_orders


def make_order(number, **fields):
    values = dict(
        order_number=number, customer_name='Queue Buyer',
        customer_email='queue@example.com', customer_phone='9777777777',
        shipping_address='1 Test Street, Pune', total_amount=199,
        status='pending', payment_status='unpaid',
        created_at=datetime(2026, 12, 24, 8),
    )
    values.update(fields)
    return Order(**values)


@pytest.mark.parametrize(('placed', 'now', 'overdue'), [
    # Naive database times are UTC; 10:30 UTC is the 4 pm IST cutoff.
    ('2026-12-24T10:29:59', '2026-12-24T18:29:59', False),
    ('2026-12-24T10:29:59', '2026-12-24T18:30:00', True),
    ('2026-12-24T10:30:00', '2026-12-24T18:30:00', False),
    ('2026-12-25T10:30:00', '2026-12-27T12:00:00', False),
    ('2026-12-26T08:00:00', '2026-12-28T18:29:59', False),
    ('2026-12-26T08:00:00', '2026-12-28T18:30:00', True),
])
def test_overdue_uses_order_date_cutoff_and_ist_day_end(placed, now, overdue):
    order = make_order('CALENDAR', created_at=datetime.fromisoformat(placed))
    row = action_details(order, True, datetime.fromisoformat(now))
    assert row['overdue'] is overdue
    assert ('Overdue for dispatch' in row['reasons']) is overdue


@pytest.mark.parametrize('status', ['cancelled', 'delivered'])
def test_finished_orders_never_need_action(status):
    order = make_order('FINISHED', status=status)
    assert action_details(order, True, datetime(2026, 12, 30)) is None


def test_queue_classifies_sources_and_prioritizes_overdue_orders(app):
    with app.app_context():
        now = datetime(2026, 12, 24, 9)
        # Insert recent first: priority must be based on age, not insertion.
        recent = make_order('RECENT')
        older = make_order('OVERDUE', created_at=now - timedelta(days=2))
        shipped = make_order('SHIPPED', status='shipped', created_at=now - timedelta(days=4))
        normal = make_order('ORDINARY')
        linked = make_order('LINKED')
        snapshot = make_order('SNAPSHOT')
        closed = make_order('CLOSED', status='cancelled')
        tracked = make_order('TRACKED', tracking_number='TRK-1')
        db.session.add_all([recent, older, shipped, normal, linked, snapshot, closed, tracked])
        db.session.flush()
        for order, product_id, sku in [
            (recent, 1, None), (older, 1, None), (normal, 2, None),
            (linked, 3, None), (snapshot, 2, 'SNAP-1'), (closed, 1, None),
            (tracked, 1, None),
        ]:
            db.session.add(OrderItem(
                order_id=order.id, product_id=product_id, quantity=1,
                price=199, meesho_sku=sku,
            ))
        # Multiple Meesho items must still give just one order row.
        db.session.add(OrderItem(
            order_id=older.id, product_id=2, quantity=1, price=199,
            source_url='https://www.meesho.com/item/p/old',
        ))
        db.session.add(MeeshoProduct(
            meesho_sku='LINK-1', title='Linked item', product_id=3,
        ))
        db.session.commit()

        rows = needs_action_orders(now)
        assert [row['order'].order_number for row in rows] == [
            'OVERDUE', 'SHIPPED', 'RECENT', 'LINKED', 'SNAPSHOT',
        ]
        assert rows[0]['reasons'] == ['Overdue for dispatch', 'Awaiting Meesho purchase']
        assert rows[1]['reasons'] == ['Missing tracking']
        assert all(row['reasons'] == ['Awaiting Meesho purchase'] for row in rows[2:])


def test_queue_requires_admin_and_two_factor_setup(app, client):
    assert client.get('/admin/orders/needs-action').status_code == 302
    client.post('/auth/customer/login', data={'username': 'buyer', 'password': 'buyerpass'})
    response = client.get('/admin/orders/needs-action')
    assert response.status_code == 302
    assert response.headers['Location'] == '/'
    assert b'Queue Buyer' not in response.data
    client.get('/auth/customer/logout')
    with app.app_context():
        admin = User.query.filter_by(username='admin').one()
        admin.totp_enabled_at = None
        db.session.commit()
    client.post('/auth/login', data={'username': 'admin', 'password': 'adminpass'})
    response = client.get('/admin/orders/needs-action')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/auth/totp/setup')
    assert b'Queue Buyer' not in response.data


def test_queue_updates_after_purchase_and_tracking(app, client, auth):
    with app.app_context():
        order = make_order('QUEUE-FLOW', created_at=datetime.utcnow())
        db.session.add(order)
        db.session.flush()
        db.session.add(OrderItem(order_id=order.id, product_id=1, quantity=1, price=199))
        db.session.commit()
        order_id = order.id
    auth()
    page = client.get('/admin/orders/needs-action')
    assert page.status_code == 200
    assert b'Awaiting Meesho purchase' in page.data
    assert f'href="/admin/orders/{order_id}"'.encode() in page.data
    client.post(f'/admin/orders/{order_id}/meesho', data={'meesho_order_number': 'M-1'})
    page = client.get('/admin/orders/needs-action')
    assert b'Missing tracking' in page.data
    assert b'Awaiting Meesho purchase' not in page.data
    client.post(f'/admin/orders/{order_id}/tracking', data={'tracking_number': 'T-1'})
    page = client.get('/admin/orders/needs-action')
    assert b'No orders need action.' in page.data
    assert b'QUEUE-FLOW' not in page.data
    assert b'/admin/orders/needs-action' in client.get('/admin/').data
    assert b'/admin/orders/needs-action' in client.get('/admin/orders').data


def test_purchase_timestamp_and_dispatch_timestamp_are_evidence():
    now = datetime(2026, 12, 24, 9)
    for fields in [dict(bought_at=now), dict(shipped_at=now)]:
        order = make_order('EVIDENCE', **fields)
        assert action_details(order, True, now)['reasons'] == ['Missing tracking']
    order = make_order('NO-TRACKING', meesho_order_number='M-1', tracking_number='  ')
    assert action_details(order, True, now)['reasons'] == ['Missing tracking']
