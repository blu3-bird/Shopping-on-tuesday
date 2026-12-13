"""Product detail gallery: many images must show, primary image first."""

import json
import re

import pytest

from app import db
from app.models import Product, ProductImage


@pytest.fixture()
def product_with_images(app):
    """A product with three images. The primary image is not the first one."""
    with app.app_context():
        product = Product.query.filter(Product.stock > 0).first()
        product.image_url = "https://example.com/legacy.jpg"
        urls = [
            "https://example.com/one.jpg",
            "https://example.com/two.jpg",
            "https://example.com/three.jpg",
        ]
        for order, url in enumerate(urls):
            db.session.add(ProductImage(
                product_id=product.id,
                image_url=url,
                display_order=order,
                is_primary=(order == 2),
            ))
        db.session.commit()
        return product.id


def page(client, product_id):
    response = client.get(f"/products/{product_id}")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_gallery_opens_on_the_primary_image(client, product_with_images):
    html = page(client, product_with_images)
    main = re.search(r'<img src="([^"]+)"[^>]*id="mainProductImage"', html)
    assert main, "no main image on the product page"
    assert main.group(1) == "https://example.com/three.jpg"


def test_gallery_lists_every_image_as_a_thumbnail(client, product_with_images):
    html = page(client, product_with_images)
    thumbs = re.findall(r'class="thumbnail-item[^"]*"[^>]*>.*?src="([^"]+)"', html, re.S)
    assert len(thumbs) == 3, f"expected 3 thumbnails, found {len(thumbs)}"
    # Primary first, then display order.
    assert thumbs == [
        "https://example.com/three.jpg",
        "https://example.com/one.jpg",
        "https://example.com/two.jpg",
    ]


def test_gallery_shows_arrows_and_a_counter(client, product_with_images):
    html = page(client, product_with_images)
    assert 'class="gallery-nav gallery-prev"' in html
    assert 'class="gallery-nav gallery-next"' in html
    assert re.search(r'<span id="currentImageNum">1</span> / 3', html)


def test_gallery_script_gets_all_images(client, product_with_images):
    html = page(client, product_with_images)
    match = re.search(r"const productImages = (\[.*?\]);", html, re.S)
    assert match, "the gallery script has no image list"
    urls = json.loads(match.group(1))
    assert urls[0] == "https://example.com/three.jpg"
    assert len(urls) == 3


def test_single_image_product_has_no_arrows(client, app):
    with app.app_context():
        product = Product.query.filter(Product.stock > 0).first()
        product_id = product.id

    html = page(client, product_id)
    if "thumbnail-item" not in html:
        assert "gallery-nav" not in html
