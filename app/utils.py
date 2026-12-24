from flask import request , make_response
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo
import json

from app.constants import (
    DELIVERY_MAX_WORKING_DAYS,
    DELIVERY_MIN_WORKING_DAYS,
    DISPATCH_CUTOFF_HOUR,
)

IST = ZoneInfo('Asia/Kolkata')


def get_recently_viewed():
    """
    To get the recently viewed product ids and convert them to python list.
    """
    cookies_values = request.cookies.get('recently_viewed')

    if cookies_values:
        try:
            product_id = json.loads(cookies_values)
            return product_id
        except:
            return[]

    return[]

def _next_working_day(day):
    """Return day if it is Monday-Friday, else the next Monday."""
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _add_working_days(start, days):
    """Add working days (Mon-Fri) to a date."""
    current = start
    added = 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


def delivery_window(now=None):
    """Estimate dispatch and arrival dates for a new order.

    The supplier dispatches on working days. An order placed before the
    cutoff (4 pm IST) can dispatch the same day, otherwise the next working
    day. Delivery is counted in working days after dispatch.

    This is an estimate until the supplier sends real dispatch data.
    """
    now = now or datetime.now(IST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=IST)

    cutoff = now.replace(
        hour=DISPATCH_CUTOFF_HOUR, minute=0, second=0, microsecond=0
    )
    same_day = now < cutoff and now.weekday() < 5

    dispatch = now.date()
    if not same_day:
        dispatch += timedelta(days=1)
    dispatch = _next_working_day(dispatch)

    earliest = _add_working_days(dispatch, DELIVERY_MIN_WORKING_DAYS)
    latest = _add_working_days(dispatch, DELIVERY_MAX_WORKING_DAYS)

    cutoff_label = str(DISPATCH_CUTOFF_HOUR % 12 or 12) + (' am' if DISPATCH_CUTOFF_HOUR < 12 else ' pm')

    return {
        'dispatch': dispatch,
        'earliest': earliest,
        'latest': latest,
        'same_day': same_day,
        'cutoff_hour': DISPATCH_CUTOFF_HOUR,
        'cutoff_label': cutoff_label,
        'dispatch_label': 'Dispatches ' + dispatch.strftime('%a, %d %b'),
        'arrival_label': earliest.strftime('%a, %d %b') + ' – ' + latest.strftime('%a, %d %b'),
    }


def format_rupees(value):
    """Format rupees with paise only when they are not zero."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 'Rs ' + str(value)
    if number.is_integer():
        return 'Rs %d' % int(number)
    return 'Rs %.2f' % number


def build_order_sheet(order, items):
    """Build a plain-text sheet for placing the order with the supplier."""
    placed = order.created_at
    if placed is not None:
        if placed.tzinfo is None:
            placed = placed.replace(tzinfo=timezone.utc)
        placed = placed.astimezone(IST)

    lines = [
        'ORDER ' + order.order_number,
        'Placed: ' + (placed.strftime('%d %b %Y, %I:%M %p IST') if placed else '—'),
        'Customer: ' + order.customer_name + ' / ' + order.customer_phone,
        'Email: ' + order.customer_email,
        'Address: ' + ' '.join(order.shipping_address.split()),
        '',
        'ITEMS',
    ]

    cost_total = 0
    has_cost = False
    for index, item in enumerate(items, start=1):
        source = item.source_url or item.product.source_url or 'no supplier link'
        sku = item.meesho_sku
        linked = item.product.meesho_source[0] if item.product.meesho_source else None
        if not sku and linked:
            sku = linked.meesho_sku
        cost = item.meesho_price
        if cost is None:
            cost = item.product.meesho_price
        name = item.product_name or item.product.name
        line = str(index) + '. ' + name + ' x' + str(item.quantity)
        if sku:
            line += ' | SKU ' + sku
        if cost is not None:
            has_cost = True
            cost_total += cost * item.quantity
            line += ' | Meesho ' + format_rupees(cost) + ' x %d = ' % item.quantity + format_rupees(cost * item.quantity)
        lines.append(line + ' — ' + source)

    lines.append('')
    if order.meesho_order_number:
        lines.append('Meesho order: ' + order.meesho_order_number)
    if has_cost:
        lines.append('Meesho cost: ' + format_rupees(cost_total))
        lines.append('Margin: ' + format_rupees(order.total_amount - cost_total))
    lines.append('Total: ' + format_rupees(order.total_amount))
    return '\n'.join(lines)


def whatsapp_update_url(order):
    """Return a wa.me link with a short order update, or None without a phone."""
    digits = ''.join(ch for ch in (order.customer_phone or '') if ch.isdigit())
    if len(digits) == 10:
        digits = '91' + digits
    elif len(digits) == 11 and digits.startswith('0'):
        digits = '91' + digits[1:]
    if len(digits) < 10:
        return None

    message = (
        'Hi ' + order.customer_name + ', update on your order '
        + order.order_number + ': ' + order.status + '.'
    )
    if order.tracking_number:
        message += ' Tracking number: ' + order.tracking_number
        if order.tracking_courier:
            message += ' (' + order.tracking_courier + ')'
        message += '.'
    return 'https://wa.me/' + digits + '?text=' + quote(message, safe='')


#another helper function
def add_to_recently_viewed(response,product_id):
    """
    Docstring for add_to_recently_viewed
    remove duplicate,insert new, limit to 8 product ids
    
    :param response: A flask response obj
    :param product_id: new recently viewed product id.
    """
    current_recently_viewed = get_recently_viewed()

    #removing duplicated ids
    if product_id in current_recently_viewed:
        current_recently_viewed.remove(product_id)
    
    #inserting new ids
    current_recently_viewed.insert(0,product_id)

    #limiting to 8 product ids
    current_recently_viewed = current_recently_viewed[:8]

    #converting to json string
    cookies_values = json.dumps(current_recently_viewed)

    #set the cookies
    response.set_cookie(
        'recently_viewed',
        cookies_values,
        max_age = 30 * 24 * 30 * 30 # 30 days
    )

    return response