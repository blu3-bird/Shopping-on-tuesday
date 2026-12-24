"""
Customer-facing routes for cart, checkout, and orders.

This module defines the routes responsible for handling the customer shopping
flow: adding products to cart, viewing cart, checking out, placing orders,
and viewing order history.

Routes:
    - /cart               : View cart contents.
    - /cart/add/<id>      : Add product to cart.
    - /cart/remove/<id>   : Remove item from cart.
    - /cart/update/<id>   : Update item quantity.
    - /checkout           : Checkout page and place order.
    - /order/<id>         : Order confirmation page.
    - /orders             : Customer order history.
"""

from flask import (
    render_template, redirect, url_for, flash, request, session, abort, current_app,
)
from flask_login import current_user, login_required
from app.customer import customer
from app.models import db, Product, Cart, CartItem, Order, OrderItem, MeeshoProduct
from app.permissions import admin_required
from app.services.mail import send_email
from app.services.stock import release_stock, take_stock
from app.utils import build_order_sheet, whatsapp_update_url
from datetime import datetime
import uuid


def _get_customer_id():
    """Numeric id of the logged-in user, or None for a guest."""
    if current_user.is_authenticated:
        return int(current_user.id)
    return None


def _is_admin():
    """True when the logged-in user is an Admin account."""
    return current_user.is_authenticated and current_user.is_admin


def _can_view_order(order):
    """Decide who may open an order confirmation page.

    Allowed: an admin, the customer who owns the order, and the guest who
    placed it in this browser session. Anything else is refused, so a guessed
    order number does not show someone else's name and address.
    """
    if _is_admin():
        return True
    if current_user.is_authenticated:
        return order.customer_id is not None and order.customer_id == _get_customer_id()
    return order.id in session.get('placed_order_ids', [])


def _remember_placed_order(order_id):
    """Keep the last 10 orders placed in this session, for guest viewing."""
    placed = session.get('placed_order_ids', [])
    session['placed_order_ids'] = (placed[-9:] + [order_id]) if placed else [order_id]


def _buyer_email_body(order, items):
    """Plain-text order confirmation for the buyer. No supplier details."""
    lines = [
        'Hi ' + order.customer_name + ',',
        '',
        'Thank you for your order ' + order.order_number + '.',
        '',
        'ITEMS',
    ]
    for index, item in enumerate(items, start=1):
        lines.append(
            '%d. %s x%d — Rs %.0f' % (
                index, item.product.name, item.quantity, item.subtotal
            )
        )
    lines.extend([
        '',
        'Total: Rs %.0f' % order.total_amount,
        'Payment: ' + order.payment_status,
        '',
        'Shipping to:',
        order.shipping_address,
        '',
        'We will send you the tracking number when your order ships.',
        '',
        'Thank you,',
        'Shopping on Tuesday',
    ])
    return '\n'.join(lines)


def _tracking_email_body(order):
    """Plain-text shipping update for the buyer."""
    lines = [
        'Hi ' + order.customer_name + ',',
        '',
        'Your order ' + order.order_number + ' has a tracking number.',
        '',
        'Tracking number: ' + order.tracking_number,
    ]
    if order.tracking_courier:
        lines.append('Courier: ' + order.tracking_courier)
    lines.extend(['', 'Thank you,', 'Shopping on Tuesday'])
    return '\n'.join(lines)


def _get_or_create_cart():
    """Get or create a cart for the current user/session."""
    customer_id = _get_customer_id()
    if customer_id:
        cart = Cart.query.filter_by(customer_id=customer_id).first()
        if not cart:
            cart = Cart(customer_id=customer_id)
            db.session.add(cart)
            db.session.commit()
        # Merge guest cart into customer cart if session cart exists
        guest_sid = session.get('cart_session_id')
        if guest_sid:
            guest_cart = Cart.query.filter_by(session_id=guest_sid, customer_id=None).first()
            if guest_cart:
                for item in guest_cart.items.all():
                    existing = CartItem.query.filter_by(
                        cart_id=cart.id, product_id=item.product_id
                    ).first()
                    if existing:
                        existing.quantity += item.quantity
                    else:
                        # Copy into customer cart. Do NOT reassign item.cart_id:
                        # Cart.items uses delete-orphan cascade, so moving the
                        # item would mark it orphaned and delete it.
                        db.session.add(CartItem(
                            cart_id=cart.id,
                            product_id=item.product_id,
                            quantity=item.quantity,
                        ))
                # Deleting guest cart cascades away its own items (already merged)
                db.session.delete(guest_cart)
                db.session.commit()
                session.pop('cart_session_id', None)
    else:
        sid = session.get('cart_session_id')
        cart = None
        if sid:
            cart = Cart.query.filter_by(session_id=sid).first()
        if not cart:
            sid = str(uuid.uuid4())
            session['cart_session_id'] = sid
            cart = Cart(session_id=sid)
            db.session.add(cart)
            db.session.commit()
    return cart


@customer.route('/cart')
def cart():
    """View cart contents."""
    cart = _get_or_create_cart()
    items = cart.items.all()
    return render_template('customer/cart.html', cart=cart, items=items)


@customer.route('/cart/add/<int:product_id>', methods=['POST'])
def cart_add(product_id):
    """Add a product to the cart."""
    product = Product.query.get_or_404(product_id)
    cart = _get_or_create_cart()

    if (product.stock or 0) <= 0:
        flash(f'{product.name} is out of stock', 'error')
        return redirect(request.referrer or url_for('main.index'))

    # The product page sends a quantity. Other links send none, so default to 1.
    try:
        wanted = int(request.form.get('quantity', 1))
    except (TypeError, ValueError):
        wanted = 1
    wanted = max(1, wanted)

    # Check if item already in cart
    existing = CartItem.query.filter_by(cart_id=cart.id, product_id=product_id).first()
    already = existing.quantity if existing else 0

    # Never put more in the cart than the shelf holds.
    if already + wanted > product.stock:
        flash(f'Only {product.stock} of {product.name} in stock', 'error')
        return redirect(request.referrer or url_for('main.index'))

    if existing:
        existing.quantity += wanted
    else:
        item = CartItem(cart_id=cart.id, product_id=product_id, quantity=wanted)
        db.session.add(item)

    db.session.commit()
    flash(f'{product.name} added to cart', 'success')
    return redirect(request.referrer or url_for('main.index'))


@customer.route('/cart/remove/<int:item_id>', methods=['POST'])
def cart_remove(item_id):
    """Remove an item from the cart."""
    item = CartItem.query.get_or_404(item_id)
    cart = _get_or_create_cart()
    if item.cart_id != cart.id:
        flash('Unauthorized', 'error')
        return redirect(url_for('customer.cart'))

    product_name = item.product.name
    db.session.delete(item)
    db.session.commit()
    flash(f'{product_name} removed from cart', 'success')
    return redirect(url_for('customer.cart'))


@customer.route('/cart/update/<int:item_id>', methods=['POST'])
def cart_update(item_id):
    """Update item quantity in cart."""
    item = CartItem.query.get_or_404(item_id)
    cart = _get_or_create_cart()
    if item.cart_id != cart.id:
        flash('Unauthorized', 'error')
        return redirect(url_for('customer.cart'))

    try:
        quantity = int(request.form.get('quantity', 1))
    except (ValueError, TypeError):
        quantity = 1

    stock = item.product.stock or 0

    if quantity < 1 or stock <= 0:
        db.session.delete(item)
        flash('Item removed from cart', 'success')
    elif quantity > stock:
        item.quantity = stock
        flash(f'Only {stock} of {item.product.name} in stock', 'error')
    else:
        item.quantity = quantity
        flash('Cart updated', 'success')

    db.session.commit()
    return redirect(url_for('customer.cart'))


@customer.route('/checkout', methods=['GET', 'POST'])
def checkout():
    """Checkout page and place order."""
    cart = _get_or_create_cart()
    items = cart.items.all()

    if not items:
        flash('Your cart is empty', 'error')
        return redirect(url_for('customer.cart'))

    if request.method == 'POST':
        customer_name = request.form.get('customer_name', '').strip()
        customer_email = request.form.get('customer_email', '').strip()
        customer_phone = request.form.get('customer_phone', '').strip()
        shipping_address = request.form.get('shipping_address', '').strip()

        if not all([customer_name, customer_email, customer_phone, shipping_address]):
            flash('Please fill in all fields', 'error')
            return render_template('customer/checkout.html', cart=cart, items=items)

        # The shelf may have changed since the item went in the cart. This
        # check gives a clear message; take_stock() below is the real guard,
        # so two buyers who click at the same moment cannot both get the last
        # unit.
        short = [item.product.name for item in items if item.quantity > (item.product.stock or 0)]
        if short:
            flash('Not enough stock for: ' + ', '.join(short) + '. Please change the cart.', 'error')
            return render_template('customer/checkout.html', cart=cart, items=items)

        # Create order
        order = Order(
            order_number=Order.generate_order_number(),
            customer_id=_get_customer_id(),
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            total_amount=cart.total,
            status='pending',
            payment_status='unpaid',
            shipping_address=shipping_address,
        )
        db.session.add(order)
        db.session.flush()

        # Create order items from cart, and take the stock off the shelf.
        # Each take is one guarded UPDATE, and it writes a StockMove row.
        sale_ref = f'order:{order.id}:sale'
        for item in items:
            source = MeeshoProduct.query.filter_by(product_id=item.product_id).first()
            order_item = OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                quantity=item.quantity,
                price=item.product.selling_price,
                meesho_sku=source.meesho_sku if source else None,
                meesho_price=source.meesho_price if source else None,
                source_url=source.source_url if source else None,
            )
            db.session.add(order_item)

            if not take_stock(item.product_id, item.quantity, sale_ref):
                # Another buyer took the last unit first. Drop this order.
                name = item.product.name
                db.session.rollback()
                flash(
                    f'{name} sold out while you were paying. Please check your cart.',
                    'error',
                )
                return redirect(url_for('customer.cart'))

        # Clear cart
        db.session.query(CartItem).filter_by(cart_id=cart.id).delete()
        db.session.commit()

        _remember_placed_order(order.id)

        order_items = order.items.all()
        owner_email = (current_app.config.get('SITE_OWNER_EMAIL') or '').strip()
        if owner_email:
            admin_url = url_for(
                'customer.admin_order_detail', order_id=order.id, _external=True
            )
            send_email(
                owner_email,
                'New order ' + order.order_number + ' — ' + order.customer_name,
                build_order_sheet(order, order_items)
                + '\n\nAdmin order page: ' + admin_url,
            )
        if order.customer_email:
            send_email(
                order.customer_email,
                'Order ' + order.order_number + ' confirmed — Shopping on Tuesday',
                _buyer_email_body(order, order_items),
            )

        flash(f'Order {order.order_number} placed successfully!', 'success')
        return redirect(url_for('customer.order_detail', order_id=order.id))

    return render_template('customer/checkout.html', cart=cart, items=items)


@customer.route('/order/<int:order_id>')
def order_detail(order_id):
    """Order confirmation page."""
    order = Order.query.get_or_404(order_id)
    # Only the owner, an admin, or the guest who placed it in this session.
    # A 404 does not confirm that the order number exists.
    if not _can_view_order(order):
        abort(404)
    items = order.items.all()
    return render_template('customer/order_detail.html', order=order, items=items)


@customer.route('/orders')
@login_required
def orders():
    """Customer order history."""
    orders_list = Order.query.filter_by(customer_id=_get_customer_id()).order_by(Order.created_at.desc()).all()
    return render_template('customer/orders.html', orders=orders_list)


@customer.route('/admin/orders')
@admin_required
@login_required
def admin_orders():
    """Admin: list all orders."""
    orders_list = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=orders_list)


@customer.route('/admin/orders/<int:order_id>')
@admin_required
@login_required
def admin_order_detail(order_id):
    """Admin: order detail with a supplier handoff sheet."""
    order = Order.query.get_or_404(order_id)
    items = order.items.all()
    return render_template(
        'admin/order_detail.html',
        order=order,
        items=items,
        order_sheet=build_order_sheet(order, items),
        whatsapp_url=whatsapp_update_url(order),
    )


@customer.route('/admin/orders/<int:order_id>/status', methods=['POST'])
@admin_required
@login_required
def admin_update_order_status(order_id):
    """Admin: update order status."""
    order = Order.query.get_or_404(order_id)
    new_status = request.form.get('status', '').strip()
    valid_statuses = ['pending', 'paid', 'shipped', 'delivered', 'cancelled']

    if new_status not in valid_statuses:
        flash('Invalid status', 'error')
        return redirect(url_for('customer.admin_order_detail', order_id=order_id))

    was_cancelled = order.status == 'cancelled'
    order.status = new_status
    if new_status == 'paid':
        order.payment_status = 'paid'

    # A cancelled order gives its units back to the shelf, one time only.
    if new_status == 'cancelled' and not was_cancelled:
        release_stock(order, reason='cancel')

    db.session.commit()
    flash(f'Order {order.order_number} status updated to {new_status}', 'success')
    return redirect(url_for('customer.admin_order_detail', order_id=order_id))


@customer.route('/admin/orders/<int:order_id>/meesho', methods=['POST'])
@admin_required
@login_required
def admin_order_meesho(order_id):
    """Admin: save or clear the Meesho order number."""
    order = Order.query.get_or_404(order_id)
    number = request.form.get('meesho_order_number', '').strip()
    order.meesho_order_number = number or None
    order.bought_at = datetime.utcnow() if number else None
    db.session.commit()
    flash('Meesho order number saved' if number else 'Meesho order number cleared', 'success')
    return redirect(url_for('customer.admin_order_detail', order_id=order_id))


@customer.route('/admin/orders/<int:order_id>/tracking', methods=['POST'])
@admin_required
@login_required
def admin_order_tracking(order_id):
    """Admin: save the tracking number and mark the order shipped."""
    order = Order.query.get_or_404(order_id)
    number = request.form.get('tracking_number', '').strip()
    courier = request.form.get('tracking_courier', '').strip()
    if not number:
        flash('Enter a tracking number', 'error')
        return redirect(url_for('customer.admin_order_detail', order_id=order_id))
    order.tracking_number = number
    order.tracking_courier = courier or None
    order.shipped_at = datetime.utcnow()
    # A delivered or cancelled order keeps its status.
    if order.status in ('pending', 'paid'):
        order.status = 'shipped'
    db.session.commit()
    if order.customer_email:
        send_email(
            order.customer_email,
            'Tracking number for order ' + order.order_number + ' — Shopping on Tuesday',
            _tracking_email_body(order),
        )
    flash('Tracking number saved', 'success')
    return redirect(url_for('customer.admin_order_detail', order_id=order_id))
