"""SEO checks for the public pages, robots.txt and sitemap.xml.

These tests fail when a page loses its title, description, canonical link,
social preview tags, structured data, or when a crawler rule goes missing.
"""

import json
import re

import pytest

from app import db
from app.models import Product


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def product_id(app):
    with app.app_context():
        product = Product.query.filter(Product.stock > 0).first()
        return product.id


def page(client, path):
    response = client.get(path)
    assert response.status_code == 200, f"{path} returned {response.status_code}"
    return response.get_data(as_text=True)


def head(html):
    return html.split("</head>", 1)[0]


def paths(client, product_id):
    return ["/", "/products", f"/products/{product_id}"]


def test_public_pages_have_one_non_empty_title(client, product_id):
    for path in paths(client, product_id):
        titles = re.findall(r"<title>(.*?)</title>", head(page(client, path)), re.S)
        assert len(titles) == 1, f"{path}: expected one title tag, found {len(titles)}"
        assert titles[0].strip(), f"{path}: title is empty"
        assert len(titles[0]) <= 70, f"{path}: title is longer than 70 characters"


def test_public_pages_have_one_h1(client, product_id):
    for path in paths(client, product_id):
        h1s = re.findall(r"<h1[\s>]", page(client, path))
        assert len(h1s) == 1, f"{path}: expected one h1, found {len(h1s)}"


def test_public_pages_have_a_meta_description(client, product_id):
    for path in paths(client, product_id):
        html = head(page(client, path))
        match = re.search(r'<meta name="description" content="([^"]*)"', html)
        assert match, f"{path}: no meta description"
        text = match.group(1).strip()
        assert 50 <= len(text) <= 160, f"{path}: description is {len(text)} characters"


def test_public_pages_have_a_canonical_url(client, product_id):
    for path in paths(client, product_id):
        html = head(page(client, path))
        match = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        assert match, f"{path}: no canonical link"
        assert match.group(1).startswith("http"), f"{path}: canonical is not an absolute URL"


def test_public_pages_have_social_preview_tags(client, product_id):
    required = ["og:type", "og:title", "og:description", "og:url", "og:image", "og:site_name"]
    for path in paths(client, product_id):
        html = head(page(client, path))
        for name in required:
            assert f'property="{name}"' in html, f"{path}: missing {name}"
        assert 'name="twitter:card"' in html, f"{path}: missing twitter:card"


def test_product_page_has_product_structured_data(client, product_id):
    html = page(client, f"/products/{product_id}")
    blocks = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.S
    )
    assert blocks, "product page has no JSON-LD block"

    data = None
    for block in blocks:
        parsed = json.loads(block)
        if parsed.get("@type") == "Product":
            data = parsed
            break

    assert data is not None, "no Product JSON-LD on the product page"
    assert data.get("name"), "structured data has no name"
    assert data.get("image"), "structured data has no image"
    offers = data.get("offers") or {}
    assert offers.get("@type") == "Offer", "structured data has no Offer"
    assert offers.get("priceCurrency") == "INR", "offer currency is not INR"
    assert float(offers.get("price", 0)) > 0, "offer price is missing"
    assert offers.get("availability", "").startswith("https://schema.org/"), (
        "offer availability is not a schema.org value"
    )


def test_robots_txt_blocks_private_paths(client):
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert response.mimetype == "text/plain"

    body = response.get_data(as_text=True)
    assert "User-agent: *" in body
    for path in ["/admin", "/auth", "/cart", "/checkout", "/orders"]:
        assert f"Disallow: {path}" in body, f"robots.txt does not disallow {path}"
    assert "Sitemap: http" in body, "robots.txt does not list the sitemap"


def test_sitemap_lists_public_urls(client, product_id):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "xml" in response.mimetype

    body = response.get_data(as_text=True)
    assert body.lstrip().startswith("<?xml"), "sitemap is not XML"
    assert "<urlset" in body
    for path in ["/", "/products", f"/products/{product_id}"]:
        assert f"<loc>http" in body and path in body, f"sitemap is missing {path}"
    assert "/admin" not in body, "sitemap lists an admin URL"


def test_public_images_have_alt_text(client, product_id):
    for path in paths(client, product_id):
        html = page(client, path)
        for tag in re.findall(r"<img\b[^>]*>", html):
            assert "alt=" in tag, f"{path}: image without alt text: {tag[:80]}"
