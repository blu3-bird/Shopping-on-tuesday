"""Shelf changes for a product, with a record of each change.

`Product.stock` is a single number. This module is the only place that
changes it for a sale, a cancel or an expiry. Each change also writes a
`StockMove` row, so the number can be explained later.

`take_stock()` uses one UPDATE with a WHERE guard. Two buyers who click at
the same moment cannot both get the last unit: the second UPDATE changes no
row and returns False.
"""

from datetime import datetime, timedelta

from app import db
from app.models import Order, Product, StockMove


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


def release_stock(order, reason='cancel'):
    """Put the units of an order back on the shelf. Return the units given back.

    Safe to call more than once: the ref of the order and the reason is
    unique, so a second call gives nothing back.
    """

    ref = f'order:{order.id}:{reason}'
    given_back = 0

    for item in order.items.all():
        if StockMove.query.filter_by(ref=ref, product_id=item.product_id).first():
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

    return given_back


def release_stale_orders(hours=48):
    """Give back the units of unpaid orders older than `hours`. Return the count.

    A buyer who places an order and never pays must not hold the stock for
    ever. Run this from a scheduled job.
    """

    cutoff = datetime.utcnow() - timedelta(hours=hours)
    stale = Order.query.filter(
        Order.status == 'pending',
        Order.payment_status == 'unpaid',
        Order.created_at < cutoff,
    ).all()

    released = 0
    for order in stale:
        if release_stock(order, reason='expired'):
            released += 1

    db.session.commit()
    return released
