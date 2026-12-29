"""Tests for the Meesho clips, staging list and post action."""

import json

from app import db
from app.models import MeeshoProduct, Product
from app.services import meesho


CLIP = {
    "title": "MADHUBANI PRINT SAREE",
    "description": "Soft cotton saree with a madhubani print.",
    "brand": "MS Shila pal",
    "sku": "1nnri7",
    "price": 420,
    "rating": 4.1,
    "review_count": 215,
    "images": [
        "https://images.meesho.com/images/products/100206079/liprw_512.avif",
        "https://images.meesho.com/images/products/100206079/tpjfy_512.avif",
    ],
    "source_url": "https://www.meesho.com/madhubani-print-saree/p/1nnri7",
    "category": "Saree",
    "metadata": {"sku": "1nnri7", "brand": {"name": "MS Shila pal"}},
}


def test_save_clip_keeps_all_fields_and_metadata(app):
    with app.app_context():
        row, created = meesho.save_clip(CLIP)

        assert created is True
        assert row.meesho_sku == "1nnri7"
        assert row.title == "MADHUBANI PRINT SAREE"
        assert row.meesho_price == 420
        assert row.rating == 4.1
        assert row.review_count == 215
        assert row.images_list == CLIP["images"]
        assert row.metadata_dict["brand"]["name"] == "MS Shila pal"
        assert row.source_url == CLIP["source_url"]


def test_save_clip_updates_same_sku_without_duplicate(app):
    with app.app_context():
        meesho.save_clip(CLIP)
        changed = dict(CLIP, price=399, title="MADHUBANI SAREE NEW")
        row, created = meesho.save_clip(changed)

        assert created is False
        assert MeeshoProduct.query.count() == 1
        assert row.meesho_price == 399
        assert row.title == "MADHUBANI SAREE NEW"


def test_parse_clip_rejects_bad_data():
    for patch in (
        {"title": ""},
        {"source_url": "https://example.com/p/abc"},
        {"price": None},
    ):
        try:
            meesho.parse_clip(dict(CLIP, **patch))
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for {patch}")


def test_clip_page_requires_admin(client):
    response = client.get("/admin/meesho/clip")

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_clip_post_saves_and_returns_id(client, auth):
    auth()
    response = client.post("/admin/meesho/clip", json=CLIP)

    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    assert body["created"] is True

    bad = client.post("/admin/meesho/clip", json={"title": "No price"})
    assert bad.status_code == 400
    assert bad.get_json()["ok"] is False


def test_list_page_shows_bookmarklet_and_rows(client, auth, app):
    with app.app_context():
        meesho.save_clip(CLIP)

    auth()
    response = client.get("/admin/meesho")

    assert response.status_code == 200
    body = response.data
    assert b"Clip to Shop" in body
    assert b"javascript:" in body
    assert b"MADHUBANI PRINT SAREE" in body
    assert b"1nnri7" in body


def test_post_selected_creates_drafts_with_markup_and_images(app, client, auth):
    with app.app_context():
        row, _ = meesho.save_clip(CLIP)
        row_id = row.id

    auth()
    response = client.post(
        "/admin/meesho/post",
        data={"selected": [str(row_id)], "markup_percentage": "20"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"posted as drafts" in response.data

    with app.app_context():
        row = db.session.get(MeeshoProduct, row_id)
        product = db.session.get(Product, row.product_id)
        assert product is not None
        assert product.status == "draft"
        assert product.price == 504.0  # 420 + 20%
        assert product.meesho_price == 420
        assert product.markup_percentage == 20
        assert product.is_imported is True
        assert product.source_url == CLIP["source_url"]
        assert product.images.count() == 2
        assert product.primary_image.image_url == CLIP["images"][0]
        assert row.is_posted is True

    # A second post of the same row makes no new product.
    client.post(
        "/admin/meesho/post",
        data={"selected": [str(row_id)], "markup_percentage": "20"},
    )
    with app.app_context():
        assert Product.query.filter(Product.is_imported.is_(True)).count() == 1


def test_post_uses_mrp_as_original_price_and_default_category(app):
    with app.app_context():
        row, _ = meesho.save_clip(dict(CLIP, category="Saree", mrp=999))
        meesho.post_selected([row.id], 10)

        product = Product.query.filter(Product.is_imported.is_(True)).one()
        assert product.price == 462.0
        assert product.original_price == 999
        assert product.category == "general"

    with app.app_context():
        row, _ = meesho.save_clip(dict(CLIP, sku="nb1", category="Notebooks"))
        meesho.post_selected([row.id], 10)
        product = Product.query.filter_by(category="stationery").order_by(Product.id.desc()).first()
        assert product.name == "MADHUBANI PRINT SAREE"


def test_clip_out_of_stock_sets_stock_zero(app):
    with app.app_context():
        row, _ = meesho.save_clip(dict(CLIP, availability="https://schema.org/OutOfStock"))
        assert row.stock == 0
        row_in, _ = meesho.save_clip(dict(CLIP, sku="instock", availability="https://schema.org/InStock"))
        assert row_in.stock == 1


def test_post_keeps_out_of_stock_and_sets_posted_stock(app):
    with app.app_context():
        row, _ = meesho.save_clip(dict(CLIP, availability="https://schema.org/OutOfStock"))
        meesho.post_selected([row.id], 20)
        product = db.session.get(Product, row.product_id)
        assert product.stock == 0
        assert row.posted_stock == 0


def test_reclip_price_change_shows_and_sync_pushes(app, client, auth):
    with app.app_context():
        row, _ = meesho.save_clip(CLIP)
        meesho.post_selected([row.id], 20)
        row_id = row.id
        assert meesho.product_changes(row) == []

        row, _ = meesho.save_clip(dict(CLIP, price=500))
        assert meesho.product_changes(row) == ["price"]
        product = db.session.get(Product, row.product_id)
        assert product.price == 504.0  # not pushed yet

    auth()
    page = client.get("/admin/meesho")
    assert b"Changed: price" in page.data
    assert b"Push changes" in page.data

    response = client.post(f"/admin/meesho/{row_id}/sync", follow_redirects=True)
    assert response.status_code == 200
    assert b"Shop product updated from Meesho" in response.data

    with app.app_context():
        row = db.session.get(MeeshoProduct, row_id)
        product = db.session.get(Product, row.product_id)
        assert product.meesho_price == 500
        assert product.price == 600.0  # 500 + 20%
        assert meesho.product_changes(row) == []


def test_batch_clip_saves_many_and_reports_bad_rows(client, auth):
    auth()
    second = dict(
        CLIP,
        sku="2bbcd8",
        title="SECOND MEESHO PRODUCT",
        source_url="https://www.meesho.com/second-product/p/2bbcd8",
    )
    response = client.post(
        "/admin/meesho/clip/batch",
        json={"products": [CLIP, second, {"title": "Broken product"}]},
    )

    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    assert body["saved"] == 2
    assert body["created"] == 2
    assert body["updated"] == 0
    assert len(body["failed"]) == 1
    assert body["failed"][0]["title"] == "Broken product"

    with client.application.app_context():
        assert MeeshoProduct.query.count() == 2
        assert MeeshoProduct.query.filter_by(meesho_sku="1nnri7").one().title == "MADHUBANI PRINT SAREE"


def test_batch_clip_updates_known_sku_and_checks_input(client, auth):
    auth()
    with client.application.app_context():
        meesho.save_clip(CLIP)

    response = client.post(
        "/admin/meesho/clip/batch",
        json={"products": [dict(CLIP, price=450)]},
    )
    body = response.get_json()
    assert response.status_code == 200
    assert body["created"] == 0
    assert body["updated"] == 1
    with client.application.app_context():
        assert MeeshoProduct.query.count() == 1
        assert MeeshoProduct.query.filter_by(meesho_sku="1nnri7").one().meesho_price == 450

    empty = client.post("/admin/meesho/clip/batch", json={"products": []})
    assert empty.status_code == 400
    assert empty.get_json()["ok"] is False

    too_many = client.post(
        "/admin/meesho/clip/batch",
        json={"products": [CLIP] * (meesho.MAX_BATCH_CLIPS + 1)},
    )
    assert too_many.status_code == 400
    assert "at most" in too_many.get_json()["error"]


def test_batch_clip_requires_admin(client):
    response = client.post("/admin/meesho/clip/batch", json={"products": [CLIP]})

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_clip_page_supports_batch_preview(client, auth):
    auth()
    response = client.get("/admin/meesho/clip")

    body = response.data
    assert response.status_code == 200
    assert b"data-batch-url" in body
    assert b"batch-preview" in body
    assert b"batch-save" in body
    assert b"meesho_clip.js" in body


def test_extension_files_are_present():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    folder = root / "extension" / "meesho-batch-clipper"
    for name in ("manifest.json", "popup.html", "popup.js", "extractor.js", "README.md"):
        assert (folder / name).is_file(), f"missing extension file: {name}"
    for name in ("icon16.png", "icon48.png", "icon128.png"):
        assert (folder / "icons" / name).is_file(), f"missing extension icon: {name}"

    import json
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 3
    assert manifest["action"]["default_popup"] == "popup.html"
    assert "scripting" in manifest["permissions"]


def test_out_of_stock_reclip_zeroes_linked_product(app):
    with app.app_context():
        row, _ = meesho.save_clip(CLIP)
        meesho.post_selected([row.id], 20)
        product = db.session.get(Product, row.product_id)
        assert product.stock == 1

        row, _ = meesho.save_clip(dict(CLIP, availability="https://schema.org/OutOfStock"))
        assert product.stock == 0
        assert row.posted_stock == 0
        assert meesho.product_changes(row) == []

        row, _ = meesho.save_clip(dict(CLIP, availability="https://schema.org/InStock"))
        assert meesho.product_changes(row) == ["stock"]
