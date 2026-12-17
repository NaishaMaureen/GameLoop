"""Container startup: wait for MySQL, prepare the schema, then run Gunicorn."""

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.db import get_connection  # noqa: E402
from scripts.create_admin import ensure_admin_from_env  # noqa: E402
from scripts.init_db import init_database  # noqa: E402
from scripts.seed_db import run_seed  # noqa: E402


def wait_for_database(timeout=90):
    deadline = time.time() + timeout
    last_error = "no attempt yet"
    while time.time() < deadline:
        try:
            connection = get_connection(with_database=False)
            connection.close()
            return
        except Exception as exc:  # noqa: BLE001 - startup should report any connection failure
            last_error = str(exc)
            time.sleep(2)
    raise SystemExit(f"MySQL did not become ready in time: {last_error}")


def main():
    if os.environ.get("FLASK_ENV") == "production" and os.environ.get("FLASK_DEBUG") == "1":
        raise SystemExit("Refusing to start with the debugger enabled in production.")

    print("Waiting for MySQL...")
    wait_for_database()
    print("Applying schema and views...")
    init_database()

    if os.environ.get("SEED_ON_START") == "1":
        print("Loading sample data if this database does not already have it...")
        rentals = run_seed()
        print(f"Sample rentals available: {rentals}.")
    else:
        print("SEED_ON_START is not 1, so sample data was not loaded.")

    ensure_admin_from_env()

    bind = os.environ.get("GUNICORN_BIND", "0.0.0.0:8000")
    workers = os.environ.get("WEB_CONCURRENCY", "2")
    print(f"Starting Gunicorn on {bind} with {workers} workers.")
    os.execvp(
        "gunicorn",
        [
            "gunicorn",
            "--bind",
            bind,
            "--workers",
            workers,
            "--timeout",
            "60",
            "wsgi:app",
        ],
    )


if __name__ == "__main__":
    main()
