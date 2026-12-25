"""Product writes for the admin panel, in one place.

The add route and the edit route both call `save_product()`, so a fix lands
in one file and not two.

`published_query()` is the only way the shop asks for products. A draft
cannot show up in the shop by mistake.
"""

import re
import uuid

from app import db
from app.models import Product, ProductImage, StockMove

STATUS_DRAFT = 'draft'
STATUS_PUBLISHED = 'published'


def published_query():
    """Products a shopper may see."""
    return Product.query.filter(Product.status == STATUS_PUBLISHED)


def make_slug(name, exclude_id=None):
    """Turn a product name into a unique URL name, for example `anime-poster`."""

    slug = re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')[:90]
    if not slug:
        slug = 'product'

    candidate = slug
    number = 2
    while True:
        query = Product.query.filter(Product.slug == candidate)
        if exclude_id is not None:
            query = query.filter(Product.id != exclude_id)
        if query.first() is None:
            return candidate
        candidate = f'{slug}-{number}'
        number += 1


def save_product(
    form,
    product=None,
    image_urls=(),
    primary_index=0,
    new_image_urls=(),
    delete_image_ids=(),
    primary_image_id=None,
):
    """Create or update one product and its images. Return the product."""

    is_new = product is None
    if is_new:
        product = Product()
    old_stock = None if is_new else (product.stock or 0)

    product.name = form.name.data
    product.description = form.description.data
    product.stock = form.stock.data
    product.image_url = form.image_url.data
    product.original_price = form.original_price.data
    product.discount_percentage = form.discount_percentage.data
    product.category = form.category.data
    product.price = form.price.data
    product.highlights = form.highlights.data

    status = form.status.data if getattr(form, 'status', None) else None
    product.status = status or (product.status or STATUS_DRAFT)
    if is_new and not status:
        product.status = STATUS_DRAFT

    # A new name gets a new slug. A slug that a product already has stays.
    if not product.slug:
        product.slug = make_slug(product.name, exclude_id=product.id)

    db.session.add(product)
    db.session.flush()

    new_stock = product.stock or 0
    if old_stock is not None and old_stock != new_stock:
        db.session.add(
            StockMove(
                product_id=product.id,
                delta=new_stock - old_stock,
                reason='manual',
                ref=f'product:{product.id}:manual:{uuid.uuid4().hex[:12]}',
            )
        )

    for image_id in delete_image_ids:
        image = db.session.get(ProductImage, int(image_id))
        if image and image.product_id == product.id:
            db.session.delete(image)

    if is_new:
        for index, url in enumerate(image_urls):
            if url.strip():
                db.session.add(
                    ProductImage(
                        product_id=product.id,
                        image_url=url.strip(),
                        is_primary=(str(index) == str(primary_index)),
                        display_order=index,
                    )
                )
        if not any(url.strip() for url in image_urls) and form.image_url.data:
            product.image_url = form.image_url.data
    else:
        count = product.images.count()
        for index, url in enumerate(new_image_urls):
            if url.strip():
                db.session.add(
                    ProductImage(
                        product_id=product.id,
                        image_url=url.strip(),
                        is_primary=False,
                        display_order=count + index,
                    )
                )

    if not is_new and primary_image_id:
        for image in product.images:
            image.is_primary = False
        primary_image = db.session.get(ProductImage, int(primary_image_id))
        if primary_image and primary_image.product_id == product.id:
            primary_image.is_primary = True

    db.session.commit()
    return product
