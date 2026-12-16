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

from app import db
from app.models import MeeshoProduct, Product, ProductImage
from app.services.products import make_slug

DEFAULT_MARKUP = 20.0
MAX_IMAGES = 10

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
        'stock': 1,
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

    db.session.add(row)
    db.session.commit()
    return row, created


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
        images = row.images_list
        product = Product(
            name=row.title[:200],
            price=price,
            original_price=row.mrp if row.mrp and row.mrp > price else None,
            description=row.description,
            stock=row.stock or 1,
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
        created.append(product)

    db.session.commit()
    return created


def bookmarklet_href(clip_url):
    """Build the `javascript:` link for the bookmarks bar."""
    path = Path(current_app.static_folder) / 'js' / 'meesho_bookmarklet.js'
    script = path.read_text(encoding='utf-8').replace('__CLIP_URL__', clip_url)
    return 'javascript:' + quote(script, safe='')
