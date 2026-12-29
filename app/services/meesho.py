"""Meesho dropshipping pipeline: clip a product, keep it, post it to the shop.

The admin clips a Meesho product from the browser. `parse_clip()` checks the
data. `save_clip()` puts it in `meesho_product`, matched on the Meesho SKU.
`post_selected()` turns picked rows into draft products with our markup.
"""

import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlparse

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import MeeshoProduct, Product, ProductImage
from app.services.products import make_slug
from app.services.stock import set_stock

DEFAULT_MARKUP = 20.0
MAX_IMAGES = 10
MAX_BATCH_CLIPS = 200

# Meesho words in a category or title -> one of our shop categories.
_CATEGORY_WORDS = {
    'anime': 'anime',
    'naruto': 'anime',
    'stationery': 'stationery',
    'notebook': 'stationery',
    'journal': 'stationery',
    'pen': 'stationery',
    'pencil': 'stationery',
    'sticker': 'stationery',
}


def shop_category(meesho_category):
    """Pick our shop category for a Meesho category. Default: general."""
    text = (meesho_category or '').lower()
    for word, category in _CATEGORY_WORDS.items():
        if word in text:
            return category
    return 'general'


def _text(value, limit):
    return str(value or '').strip()[:limit]


def _number(value):
    if value is None or value == '':
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_meesho_url(url):
    host = urlparse(url or '').netloc.lower()
    return host == 'meesho.com' or host.endswith('.meesho.com')


def _sku_from_url(url):
    parts = [p for p in urlparse(url or '').path.split('/') if p]
    if not parts:
        return ''
    return parts[-1][:80]


def parse_clip(data):
    """Check clipped Meesho data and return clean fields.

    Raise ValueError with a short message when the data cannot be used.
    """
    if not isinstance(data, dict):
        raise ValueError('The clip data is not a JSON object.')

    title = _text(data.get('title'), 300)
    if not title:
        raise ValueError('The product has no title.')

    source_url = _text(data.get('source_url') or data.get('url'), 500)
    if not _is_meesho_url(source_url):
        raise ValueError('The product link is not from meesho.com.')

    price = _number(data.get('price'))
    if price is None or price <= 0:
        raise ValueError('The product has no price.')

    sku = _text(data.get('sku') or data.get('meesho_sku'), 80) or _sku_from_url(source_url)
    if not sku:
        raise ValueError('The product has no Meesho code.')

    images = []
    raw_images = data.get('images') or []
    if isinstance(raw_images, str):
        raw_images = [raw_images]
    for url in raw_images:
        url = _text(url, 500)
        if url.startswith('http://') or url.startswith('https://'):
            images.append(url)
    images = images[:MAX_IMAGES]

    mrp = _number(data.get('mrp'))
    availability = str(data.get('availability') or '').lower().replace(' ', '')
    stock = 0 if 'outofstock' in availability else 1
    rating = _number(data.get('rating'))
    review_count = _number(data.get('review_count'))
    metadata = data.get('metadata')
    if not isinstance(metadata, dict):
        metadata = {}
    metadata_json = json.dumps(metadata)[:20000]

    return {
        'meesho_sku': sku,
        'title': title,
        'description': _text(data.get('description'), 5000),
        'brand': _text(data.get('brand'), 120),
        'category': _text(data.get('category'), 120),
        'mrp': mrp,
        'meesho_price': price,
        'rating': rating,
        'review_count': int(review_count) if review_count is not None else None,
        'stock': stock,
        'images_json': json.dumps(images),
        'metadata_json': metadata_json,
        'source_url': source_url,
    }


def save_clip(data):
    """Save clipped data. Return (row, created). A known SKU updates the row."""
    clean = parse_clip(data)
    row = MeeshoProduct.query.filter_by(meesho_sku=clean['meesho_sku']).first()
    created = row is None
    if created:
        row = MeeshoProduct(meesho_sku=clean['meesho_sku'])

    for key, value in clean.items():
        if key != 'meesho_sku':
            setattr(row, key, value)

    # An out-of-stock clip takes the linked shop product out of stock at once.
    if row.product_id and row.stock == 0 and row.product:
        set_stock(row.product_id, 0, reason='supplier')
        row.posted_stock = 0

    db.session.add(row)
    db.session.commit()
    return row, created


def save_clips(items):
    """Save a batch of clipped products. One bad row does not stop the rest."""
    if not isinstance(items, list) or not items:
        raise ValueError('Send a list of Meesho products.')
    if len(items) > MAX_BATCH_CLIPS:
        raise ValueError(f'Clip at most {MAX_BATCH_CLIPS} products at once.')

    created_count = 0
    updated_count = 0
    failed = []

    for item in items:
        label = ''
        if isinstance(item, dict):
            label = _text(item.get('title') or item.get('sku') or '', 120)
        try:
            _, created = save_clip(item)
        except ValueError as err:
            failed.append({'title': label, 'error': str(err)})
        except SQLAlchemyError:
            db.session.rollback()
            failed.append({'title': label, 'error': 'Could not save this product.'})
        else:
            if created:
                created_count += 1
            else:
                updated_count += 1

    return {
        'saved': created_count + updated_count,
        'created': created_count,
        'updated': updated_count,
        'failed': failed,
    }


def selling_price(meesho_price, markup_percentage):
    """Our shop price: Meesho price plus the markup percent."""
    if not meesho_price:
        return 0
    return round(float(meesho_price) * (1 + float(markup_percentage) / 100), 2)


def post_selected(ids, markup_percentage=DEFAULT_MARKUP):
    """Create draft shop products for the selected Meesho rows.

    Rows that are already posted stay as they are. Return the new products.
    """
    markup_percentage = float(markup_percentage)
    rows = MeeshoProduct.query.filter(MeeshoProduct.id.in_(list(ids))).all()
    created = []

    for row in rows:
        if row.product_id:
            continue
        price = selling_price(row.meesho_price, markup_percentage)
        stock = row.stock if row.stock is not None else 1
        images = row.images_list
        product = Product(
            name=row.title[:200],
            price=price,
            original_price=row.mrp if row.mrp and row.mrp > price else None,
            description=row.description,
            stock=stock,
            category=shop_category(row.category or row.title),
            image_url=images[0] if images else None,
            source_url=row.source_url,
            meesho_price=row.meesho_price,
            markup_percentage=markup_percentage,
            last_synced=datetime.utcnow(),
            is_imported=True,
            status='draft',
        )
        product.slug = make_slug(product.name)
        db.session.add(product)
        db.session.flush()

        for index, url in enumerate(images):
            db.session.add(
                ProductImage(
                    product_id=product.id,
                    image_url=url,
                    is_primary=(index == 0),
                    display_order=index,
                )
            )

        row.product_id = product.id
        row.posted_stock = stock
        created.append(product)

    db.session.commit()
    return created


def product_changes(row):
    """Short labels for Meesho price or stock not yet on the shop product."""
    if not row.product_id or row.product is None:
        return []
    product = row.product
    changes = []
    if row.meesho_price is not None and product.meesho_price != row.meesho_price:
        changes.append('price')
    posted_stock = row.posted_stock if row.posted_stock is not None else product.stock
    if row.stock is not None and row.stock != posted_stock:
        changes.append('stock')
    return changes


def sync_product(row):
    """Push the Meesho price and a changed availability to the shop product.

    A price-only push leaves stock unchanged, so a sold-out product keeps its
    stock count. Stock is copied only when the clip stock differs from the
    stock posted last time.
    """
    if not row.product_id or row.product is None:
        return None
    product = row.product
    if row.meesho_price:
        product.meesho_price = row.meesho_price
        markup = product.markup_percentage if product.markup_percentage is not None else DEFAULT_MARKUP
        product.price = selling_price(row.meesho_price, markup)
    posted_stock = row.posted_stock if row.posted_stock is not None else (product.stock or 0)
    if row.stock is not None and row.stock != posted_stock:
        set_stock(product.id, row.stock, reason='supplier')
        row.posted_stock = row.stock
    elif row.posted_stock is None:
        row.posted_stock = posted_stock
    product.last_synced = datetime.utcnow()
    db.session.commit()
    return product


def bookmarklet_href(clip_url):
    """Build the `javascript:` link for the bookmarks bar."""
    path = Path(current_app.static_folder) / 'js' / 'meesho_bookmarklet.js'
    script = path.read_text(encoding='utf-8').replace('__CLIP_URL__', clip_url)
    return 'javascript:' + quote(script, safe='')
