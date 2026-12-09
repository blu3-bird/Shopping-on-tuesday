"""Ping the production database so a free Postgres tier does not pause.

Run by the `DB keepalive` workflow every two days. It connects with
DATABASE_URL and runs a tiny query. A missing URL is not an error, so the
workflow stays green before the secret is set.
"""

import os
import sys


def main() -> int:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        print("DATABASE_URL is not set; nothing to ping.")
        return 0

    # SQLAlchemy URLs carry a driver suffix (postgresql+psycopg2://).
    # psycopg2 wants a plain postgresql:// URL.
    url = url.replace("postgresql+psycopg2://", "postgresql://", 1)

    try:
        import psycopg2
    except ImportError:
        print("psycopg2 is not installed.", file=sys.stderr)
        return 1

    try:
        conn = psycopg2.connect(url, connect_timeout=15)
        try:
            with conn.cursor() as cur:
                cur.execute("select 1")
                print("Database ping ok:", cur.fetchone()[0])
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 - report the provider error as-is
        print("Database ping failed:", exc, file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
