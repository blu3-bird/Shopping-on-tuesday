"""Put a few demo products in the database, so the shop is not empty.

Run it on a fresh database (Neon, or local SQLite):

    DATABASE_URL=postgresql://... SECRET_KEY=... python scripts/seed_demo_products.py

It skips a product whose name is already in the database, so you can run it
again without making copies.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
os.environ['SECRET_KEY'] = 'seed-demo-only-not-for-web-sessions'
os.environ.setdefault('PUBLIC_BASE_URL', 'https://shopping-on-tuesday.onrender.com')
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, db  # noqa: E402 - needs the env loaded first
from app.models import Product  # noqa: E402

DEMO_PRODUCTS = [
    {
        "name": "Naruto Sage Scroll Tee",
        "category": "anime",
        "price": 799,
        "original_price": 1099,
        "stock": 8,
        "description": "Heavy cotton tee with a sage-mode print on the back.",
        "highlights": "100% cotton\nUnisex fit\nScreen print",
        "image_url": "https://picsum.photos/seed/sot-tee-1/800/800",
    },
    {
        "name": "One Piece Crew Enamel Pin",
        "category": "anime",
        "price": 249,
        "original_price": 399,
        "stock": 24,
        "description": "Hard enamel pin of the straw hat crew flag.",
        "highlights": "Hard enamel\nGold plating\nRubber back",
        "image_url": "https://picsum.photos/seed/sot-pin-1/800/800",
    },
    {
        "name": "Demon Slayer Katana Keychain",
        "category": "anime",
        "price": 299,
        "original_price": 449,
        "stock": 15,
        "description": "Metal keychain shaped like a nichirin blade.",
        "highlights": "Zinc alloy\n7 cm\nGift box",
        "image_url": "https://picsum.photos/seed/sot-key-1/800/800",
    },
    {
        "name": "Studio Ghibli Night Poster",
        "category": "anime",
        "price": 449,
        "original_price": 649,
        "stock": 6,
        "description": "Night scene art print on matte 300 gsm paper.",
        "highlights": "A3 size\nMatte paper\nFade resistant ink",
        "image_url": "https://picsum.photos/seed/sot-poster-1/800/800",
    },
    {
        "name": "Chainsaw Man Pochita Sticker Pack",
        "category": "anime",
        "price": 179,
        "original_price": 249,
        "stock": 40,
        "description": "Twelve vinyl stickers that survive a water bottle.",
        "highlights": "12 stickers\nWaterproof\nNo residue",
        "image_url": "https://picsum.photos/seed/sot-sticker-1/800/800",
    },
    {
        "name": "Tuesday Grid Notebook A5",
        "category": "stationery",
        "price": 349,
        "original_price": 499,
        "stock": 30,
        "description": "A5 notebook with dot grid pages and a soft cover.",
        "highlights": "160 pages\n100 gsm paper\nLay-flat binding",
        "image_url": "https://picsum.photos/seed/sot-note-1/800/800",
    },
    {
        "name": "Gel Pen Set, Six Colours",
        "category": "stationery",
        "price": 199,
        "original_price": 279,
        "stock": 50,
        "description": "Quick-dry 0.5 mm gel pens for notes and art.",
        "highlights": "0.5 mm tip\nQuick dry ink\n6 colours",
        "image_url": "https://picsum.photos/seed/sot-pen-1/800/800",
    },
    {
        "name": "Brass Bookmark Clip",
        "category": "stationery",
        "price": 149,
        "original_price": 199,
        "stock": 35,
        "description": "Solid brass clip that keeps the page open.",
        "highlights": "Solid brass\nLaser etched\nCotton pouch",
        "image_url": "https://picsum.photos/seed/sot-mark-1/800/800",
    },
    {
        "name": "Desk Washi Tape, Three Rolls",
        "category": "stationery",
        "price": 229,
        "original_price": 319,
        "stock": 22,
        "description": "Paper washi tape for planners and parcels.",
        "highlights": "3 rolls\n10 mm width\nEasy to tear",
        "image_url": "https://picsum.photos/seed/sot-tape-1/800/800",
    },
]


def main() -> int:
    config_name = os.environ.get("FLASK_CONFIG") or "production"
    app = create_app(config_name)

    added = 0
    with app.app_context():
        for row in DEMO_PRODUCTS:
            if Product.query.filter_by(name=row["name"]).first():
                continue
            db.session.add(Product(**row))
            added += 1
        db.session.commit()
        total = Product.query.count()

    print(f"Demo products added: {added}. Products in database: {total}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
