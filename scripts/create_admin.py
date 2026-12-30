"""Create an admin account, or reset the password of the existing one.

The details come from the environment:

    ADMIN_USERNAME=yourname
    ADMIN_EMAIL=you@example.com
    ADMIN_PASSWORD=a-long-password

Run it against the live database:

    poetry run dotenv run -- python scripts/create_admin.py

The script needs `DATABASE_URL` to point at the database you want (Neon for
the live site). If `.env` already holds it, nothing more is needed.
"""

import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# This script reads and writes rows. It starts no web server, so the secret
# key is not needed. Set a dummy one so the production config can load.
os.environ['SECRET_KEY'] = 'create-admin-script-only-not-for-web-sessions'
os.environ.setdefault('PUBLIC_BASE_URL', 'https://shopping-on-tuesday.onrender.com')

# Run from the project root so `app` can be imported.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy.exc import OperationalError  # noqa: E402

from app import create_app, db  # noqa: E402 - needs the env loaded first
from app.models import User  # noqa: E402

MIN_PASSWORD_LENGTH = 8


def main() -> int:
    username = os.environ.get('ADMIN_USERNAME', '').strip()
    email = os.environ.get('ADMIN_EMAIL', '').strip()
    password = os.environ.get('ADMIN_PASSWORD', '')

    missing = [
        name for name, value in (
            ('ADMIN_USERNAME', username),
            ('ADMIN_EMAIL', email),
            ('ADMIN_PASSWORD', password),
        ) if not value
    ]
    if missing:
        print('Missing: ' + ', '.join(missing))
        return 1

    if '@' not in email:
        print('ADMIN_EMAIL must be an email address.')
        return 1

    if len(password) < MIN_PASSWORD_LENGTH:
        print(f'ADMIN_PASSWORD needs at least {MIN_PASSWORD_LENGTH} characters.')
        return 1

    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password) or '@' not in password:
        print("ADMIN_PASSWORD must contain a letter, a number and '@'.")
        return 1

    config_name = os.environ.get('FLASK_CONFIG') or 'production'
    app = create_app(config_name)

    with app.app_context():
        try:
            admin = User.query.filter_by(username=username, role=User.ROLE_ADMIN).first()
        except OperationalError:
            print('The database has no tables yet. Run scripts/init_db.py first.')
            return 1

        if admin is None:
            admin = User.query.filter_by(email=email, role=User.ROLE_ADMIN).first()

        if admin is not None:
            admin.username = username
            admin.email = email
            admin.set_password(password)
            db.session.commit()
            print(f"Admin '{username}' already existed. The name, email and password are updated.")
            return 0

        admin = User(username=username, email=email, role=User.ROLE_ADMIN)
        admin.set_password(password)
        # The script proves the address; the first login still asks for the code.
        admin.email_verified_at = datetime.utcnow()
        db.session.add(admin)
        db.session.commit()
        print(f"Admin '{username}' ({email}) is ready. Log in at /auth/login.")
        print('The first login asks you to turn on the 6-digit code.')
        return 0


if __name__ == '__main__':
    raise SystemExit(main())
