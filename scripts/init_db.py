"""Create the tables in a new database, then mark the migrations as applied.

The migration history starts with a column change, not with the tables. So a
fresh database (Neon, or any empty Postgres) gets its schema from the models,
and then the history is stamped at head.

Run it once per new database:

    DATABASE_URL=postgresql://... SECRET_KEY=... python scripts/init_db.py
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from flask_migrate import stamp

load_dotenv()

os.environ['SECRET_KEY'] = 'init-db-script-only-not-for-web-sessions'
os.environ.setdefault('PUBLIC_BASE_URL', 'https://shopping-on-tuesday.onrender.com')

# Run from the project root so `app` can be imported.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, db  # noqa: E402 - needs the env loaded first


def main() -> int:
    config_name = os.environ.get("FLASK_CONFIG") or "production"
    app = create_app(config_name)

    with app.app_context():
        db.create_all()
        stamp()
        tables = sorted(db.metadata.tables)
        print(f"Tables ready ({len(tables)}): {', '.join(tables)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
