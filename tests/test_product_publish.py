"""Checks for draft products, publish and the preview page."""

from app import db
from app.models import Product
from app.services.products import make_slug

NEW_PRODUCT = {
    "name": "Indigo Mood Lamp",
    "price": "499",
    "category": "anime",
    "stock": "4",
    "status": "draft",
}


def test_a_draft_stays_out_of_the_shop(app, client):
    with app.app_context():
        db.session.get(Product, 1).status = "draft"
        db.session.commit()

    listing = client.get("/products")
    assert b"Naruto Akatsuki Keychain" not in listing.data
    assert b"Anime Sticker Pack" in listing.data

    home = client.get("/")
    assert b"Naruto Akatsuki Keychain" not in home.data

    detail = client.get("/products/1")
    assert detail.status_code == 404


def test_a_published_product_shows_again(app, client):
    with app.app_context():
        product = db.session.get(Product, 1)
        product.status = "draft"
        db.session.commit()

        assert client.get("/products/1").status_code == 404

        product.status = "published"
        db.session.commit()

    assert client.get("/products/1").status_code == 200


def test_the_new_product_form_saves_a_draft(app, client, auth):
    auth()
    reloaded = client.post("/admin/add-product", data=NEW_PRODUCT, follow_redirects=True)
    assert b"Indigo Mood Lamp" in reloaded.data

    with app.app_context():
        product = Product.query.filter_by(name="Indigo Mood Lamp").one()
        assert product.status == "draft"
        assert product.slug == "indigo-mood-lamp"

    # The shop does not show it yet.
    assert b"Indigo Mood Lamp" not in client.get("/products").data


def test_the_form_can_publish_at_once(app, client, auth):
    auth()
    data = dict(NEW_PRODUCT, status="published")
    client.post("/admin/add-product", data=data, follow_redirects=True)

    with app.app_context():
        assert Product.query.filter_by(name="Indigo Mood Lamp").one().is_published

    assert b"Indigo Mood Lamp" in client.get("/products").data


def test_two_products_with_one_name_get_two_slugs(app):
    with app.app_context():
        first = db.session.get(Product, 2)
        second = db.session.get(Product, 4)

        first.slug = make_slug("Anime Poster Set", exclude_id=first.id)
        second.slug = make_slug("Anime Poster Set", exclude_id=second.id)

        assert first.slug == "anime-poster-set"
        assert second.slug == "anime-poster-set-2"


def test_only_an_admin_can_open_a_preview(app, client, auth):
    with app.app_context():
        db.session.get(Product, 1).status = "draft"
        db.session.commit()

    guest = client.get("/admin/products/1/preview", follow_redirects=False)
    assert guest.status_code == 302

    auth()
    page = client.get("/admin/products/1/preview")
    assert page.status_code == 200
    assert b"Naruto Akatsuki Keychain" in page.data
