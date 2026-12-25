"""Shelf changes for a product, with a record of each change.

`Product.stock` is a single number. This module is the only place that
changes it for a sale, a cancel, an expiry, a supplier clip or an admin edit.
Each change also writes a `StockMove` row, so the number can be explained
later.

`take_stock()` uses one UPDATE with a WHERE guard. Two buyers who click at
the same moment cannot both get the last unit: the second UPDATE changes no
row and returns False.
"""

import uuid
from datetime import datetime, timedelta

from app import db
from app.models import MeeshoProduct, Order, Product, StockMove


def _new_ref(product_id, reason):
    return f'{reason}:{product_id}:{uuid.uuid4().hex[:12]}'


def set_stock(product_id, new_stock, reason='supplier', ref=None):
    """Set the shelf count and write a ledger row. Return the delta."""
    product = db.session.get(Product, product_id)
    if product is None:
        return 0
    old = product.stock or 0
    new_stock = max(0, int(new_stock or 0))
    delta = new_stock - old
    if delta == 0:
        return 0
    product.stock = new_stock
    db.session.add(
        StockMove(
            product_id=product_id,
            delta=delta,
            reason=reason,
            ref=ref or _new_ref(product_id, reason),
        )
    )
    return delta


def take_stock(product_id, quantity, ref):
    """Take units off the shelf. Return False when the shelf is short.

    `ref` names the cause, for example `order:12:sale`. The same ref and
    product cannot be written two times, so a retry cannot take twice.
    """

    if quantity < 1:
        return True

    if StockMove.query.filter_by(ref=ref, product_id=product_id).first():
        return True

    changed = (
        db.session.query(Product)
        .filter(Product.id == product_id, Product.stock >= quantity)
        .update(
            {Product.stock: Product.stock - quantity},
            synchronize_session=False,
        )
    )

    if changed == 0:
        return False

    db.session.add(
        StockMove(product_id=product_id, delta=-quantity, reason='sale', ref=ref)
    )
    return True


def _supplier_out_of_stock(product_id):
    """True when a linked Meesho clip says the supplier is out of stock."""
    return MeeshoProduct.query.filter(
        MeeshoProduct.product_id == product_id,
        MeeshoProduct.stock == 0,
    ).first() is not None


def release_stock(order, reason='cancel'):
    """Put the units of an order back on the shelf. Return the units given back.

    A reservation is released only once, whatever the reason is. A product
    whose supplier is out of stock stays out of stock after a return.
    """

    if order.stock_released_at is not None:
        return 0

    ref = f'order:{order.id}:{reason}'
    given_back = 0

    for item in order.items.all():
        if StockMove.query.filter_by(ref=ref, product_id=item.product_id).first():
            continue
        if _supplier_out_of_stock(item.product_id):
            continue

        db.session.query(Product).filter(Product.id == item.product_id).update(
            {Product.stock: Product.stock + item.quantity},
            synchronize_session=False,
        )
        db.session.add(
            StockMove(
                product_id=item.product_id,
                delta=item.quantity,
                reason=reason,
                ref=ref,
            )
        )
        given_back += item.quantity

    order.stock_released_at = datetime.utcnow()
    return given_back


def release_stale_orders(hours=48):
    """Expire old unpaid prepaid orders and return their units.

    COD is not a failed payment, and an order already bought on Meesho is
    not abandoned. The order becomes `expired`, so it leaves the action queue.
    Run this from a scheduled job.
    """

    cutoff = datetime.utcnow() - timedelta(hours=hours)
    stale = Order.query.filter(
        Order.status == 'pending',
        Order.payment_status == 'unpaid',
        Order.payment_method != 'cod',
        Order.stock_released_at.is_(None),
        Order.bought_at.is_(None),
        Order.created_at < cutoff,
    ).all()

    expired = 0
    for order in stale:
        order.status = 'expired'
        order.expired_at = datetime.utcnow()
        release_stock(order, reason='expired')
        expired += 1

    db.session.commit()
    return expired
