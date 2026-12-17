"""Load fictional sample rows. Running this again does not duplicate them."""

import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import get_connection, query_one  # noqa: E402
from scripts.sql_runner import execute_sql_file  # noqa: E402


def run_seed():
    connection = get_connection()
    try:
        # The SQL file opens its own transaction. Autocommit is turned off
        # so a failure before COMMIT does not leave a partial rental batch.
        connection.autocommit = False
        execute_sql_file(connection, ROOT / "sql" / "seed.sql")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    rentals = query_one("SELECT COUNT(*) AS n FROM Rentals")["n"]
    if rentals < 30:
        connection = get_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM Seed_Log WHERE seed_key = 'sample-rentals-v1'")
            connection.commit()
            cursor.close()
        finally:
            connection.close()
        raise SystemExit(
            f"Sample seed stopped after {rentals} rentals. Expected at least 30. "
            "The rental batch marker was cleared so the seed can be corrected and run again."
        )
    return rentals


def main():
    load_dotenv(ROOT / ".env")
    rentals = run_seed()
    print(f"Sample data is ready. Rentals in the database: {rentals}.")


if __name__ == "__main__":
    main()
