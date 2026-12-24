"""Order status and fulfilment changes in one place.

The route handlers call these helpers so every path uses the same rules:
closed orders stay closed, a purchase or dispatch time is kept once set, and
tracking corrections send an email only when the tracking data changes.
"""

from datetime import datetime

from app.services.stock import release_stock

TERMINAL_STATUSES = ('cancelled', 'delivered', 'expired')
STATUSES = ('pending', 'paid', 'shipped', 'delivered', 'cancelled')

TRANSITIONS = {
    'pending': {'paid', 'shipped', 'cancelled'},
    'paid': {'shipped', 'delivered', 'cancelled'},
    'shipped': {'delivered', 'cancelled'},
    'delivered': set(),
    'cancelled': set(),
    'expired': set(),
}


def change_status(order, new_status):
    """Change an order status when the move is allowed. Return (ok, message)."""
    if new_status not in STATUSES:
        return False, 'Invalid status'
    if new_status == order.status:
        return True, None

    if new_status not in TRANSITIONS.get(order.status, set()):
        return False, f'Cannot change a {order.status} order to {new_status}'

    order.status = new_status
    if new_status == 'paid':
        order.payment_status = 'paid'
    if new_status == 'shipped' and order.shipped_at is None:
        order.shipped_at = datetime.utcnow()
    if new_status == 'cancelled':
        release_stock(order, reason='cancel')
    return True, None


def save_meesho_order(order, number):
    """Save the Meesho order number. Return (ok, message)."""
    if order.status in TERMINAL_STATUSES:
        return False, 'A closed order cannot be changed'

    number = (number or '').strip()
    order.meesho_order_number = number or None
    if number:
        if order.bought_at is None:
            order.bought_at = datetime.utcnow()
    else:
        order.bought_at = None
    return True, None


def save_tracking(order, number, courier):
    """Save tracking and mark the order shipped. Return (ok, changed, message)."""
    if order.status in ('cancelled', 'expired'):
        return False, False, 'A closed order cannot be changed'

    number = (number or '').strip()
    courier = (courier or '').strip() or None
    if not number:
        return False, False, 'Enter a tracking number'

    changed = (
        number != (order.tracking_number or '')
        or courier != order.tracking_courier
    )
    if not changed:
        return True, False, None

    order.tracking_number = number
    order.tracking_courier = courier
    if order.shipped_at is None:
        order.shipped_at = datetime.utcnow()
    if order.status in ('pending', 'paid'):
        order.status = 'shipped'
    return True, True, None
