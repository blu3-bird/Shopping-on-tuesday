"""Read-only reminders for the admin's order queue."""

from datetime import datetime, timezone

from sqlalchemy import func, or_

from app.models import Order, OrderItem, Product
from app.utils import IST, delivery_window


def _as_ist(value):
    # Database timestamps are naive UTC, while dispatch uses local shop time.
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(IST)


def action_details(order, has_meesho_items, now=None):
    """Return a queue row, or None when there is nothing to do."""
    if order.status not in ('pending', 'paid', 'shipped'):
        return None

    today = _as_ist(now or datetime.now(timezone.utc)).date()
    if getattr(order, 'dispatch_date', None):
        dispatch_date = order.dispatch_date
    else:
        dispatch_date = (
            delivery_window(_as_ist(order.created_at))['dispatch']
            if order.created_at else None
        )
    bought = bool((order.meesho_order_number or '').strip() or order.bought_at)
    tracked = bool((order.tracking_number or '').strip())
    dispatched = bool(tracked or order.shipped_at or order.status == 'shipped')
    overdue = bool(not dispatched and dispatch_date and dispatch_date < today)

    reasons = []
    if overdue:
        reasons.append('Overdue for dispatch')
    if has_meesho_items and not bought and not dispatched:
        reasons.append('Awaiting Meesho purchase')
    if not tracked and (bought or dispatched):
        reasons.append('Missing tracking')
    if not reasons:
        return None
    return dict(order=order, reasons=reasons, dispatch_date=dispatch_date, overdue=overdue)


def _meesho_url(column):
    """Recognize the public listing URLs used by the clip and older importer."""
    return or_(*(
        func.lower(column).like(f'{scheme}://{host}/%')
        for scheme in ('https', 'http')
        for host in ('meesho.com', 'www.meesho.com')
    ))


def needs_action_orders(now=None):
    """Fetch active orders once, then apply the existing dispatch calendar."""
    has_meesho_items = Order.items.any(or_(
        func.length(func.trim(OrderItem.meesho_sku)) > 0,
        _meesho_url(OrderItem.source_url),
        OrderItem.product.has(or_(
            Product.meesho_source.any(),
            _meesho_url(Product.source_url),
        )),
    ))
    orders = Order.query.filter(
        Order.status.in_(('pending', 'paid', 'shipped'))
    ).add_columns(has_meesho_items).order_by(Order.created_at.asc(), Order.id.asc()).all()
    now = now or datetime.now(timezone.utc)
    rows = []
    for order, has_meesho in orders:
        row = action_details(order, has_meesho, now)
        if row:
            rows.append(row)
    # Stable sort keeps oldest first inside each priority group.
    rows.sort(key=lambda row: not row['overdue'])
    return rows
