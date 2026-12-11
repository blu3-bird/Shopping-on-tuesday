"""The 404 page: short, friendly, and it uses the shared layout."""

def test_unknown_url_shows_the_friendly_page(client):
    response = client.get("/no-such-page")

    assert response.status_code == 404
    body = response.data
    assert b"This page is not here." in body
    assert b"Return to homepage" in body
    assert b"Browse the shop" in body


def test_404_page_uses_the_shared_layout(client):
    body = client.get("/no-such-page").data

    assert b'id="navMenu"' in body
    assert b"css/not_found.css" in body


def test_404_page_links_back_to_the_store(client):
    body = client.get("/no-such-page").data

    assert b'href="/"' in body
    assert b'href="/products"' in body


def test_unknown_product_uses_the_same_page(client):
    body = client.get("/products/9999").data

    assert b"This page is not here." in body
