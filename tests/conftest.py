"""Shared fixtures: a test app on an in-memory SQLite database."""

import os

# A developer's .env may hold a real REDIS_URL. Tests must not reach it.
# An empty value wins over .env, because dotenv never replaces a set key.
os.environ["REDIS_URL"] = ""

import pytest  # noqa: E402 - after the env fix on purpose

from app import create_app, db  # noqa: E402
from app.models import Admin, Customer, Product

PRODUCTS = [
    {
        "name": "Naruto Akatsuki Keychain",
        "price": 199,
        "original_price": 299,
        "description": "Hand-painted metal keychain.",
        "stock": 12,
        "category": "anime",
        "image_url": "https://example.com/naruto.jpg",
        "source_url": "https://www.meesho.com/naruto-keychain/p/abc123",
    },
    {
        "name": "Attack on Titan Poster",
        "price": 249,
        "description": "A2 matte poster, ships rolled.",
        "stock": 5,
        "category": "anime",
        "image_url": "https://example.com/aot.jpg",
    },
    {
        "name": "Studio Ghibli Notebook",
        "price": 149,
        "original_price": 199,
        "description": "A5 dotted notebook, 120 pages.",
        "stock": 0,
        "category": "stationery",
        "image_url": "https://example.com/ghibli.jpg",
    },
    {
        "name": "Anime Sticker Pack",
        "price": 99,
        "description": "Set of 20 vinyl stickers.",
        "stock": 30,
        "category": "anime",
        "image_url": "https://example.com/stickers.jpg",
    },
    {
        "name": "Pastel Gel Pens",
        "price": 179,
        "original_price": 229,
        "description": "Quick-dry 0.5mm gel pens.",
        "stock": 18,
        "category": "stationery",
        "image_url": "https://example.com/pens.jpg",
    },
    {
        "name": "A5 Dot Grid Journal",
        "price": 289,
        "original_price": 349,
        "description": "Hard cover, lay-flat binding.",
        "stock": 9,
        "category": "stationery",
        "image_url": "https://example.com/journal.jpg",
    },
]


@pytest.fixture()
def app():
    application = create_app("testing")

    with application.app_context():
        db.create_all()

        for fields in PRODUCTS:
            db.session.add(Product(**fields))

        admin = Admin(username="admin", email="admin@example.com")
        admin.set_password("adminpass")
        customer = Customer(username="buyer", email="buyer@example.com")
        customer.set_password("buyerpass")
        db.session.add_all([admin, customer])
        db.session.commit()

        yield application

        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth(client):
    """Log in as the seeded admin."""

    def login(username="admin", password="adminpass"):
        return client.post(
            "/auth/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )

    return login
