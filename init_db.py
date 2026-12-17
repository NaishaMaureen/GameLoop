"""Create the database, tables and views. Safe to run more than once."""

import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import connection_params, get_connection  # noqa: E402
from scripts.sql_runner import execute_sql_file  # noqa: E402


def ensure_database():
    params = connection_params()
    db_name = params["database"]
    connection = get_connection(with_database=False)
    try:
        cursor = connection.cursor()
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        connection.commit()
        cursor.close()
    finally:
        connection.close()


def init_database():
    """Apply schema.sql and views.sql to the configured database."""
    try:
        ensure_database()
    except mysql.connector.Error:
        # The application account may not be allowed to create databases.
        # That is fine when MySQL, or the hosting provider, already created it.
        get_connection().close()

    connection = get_connection()
    try:
        execute_sql_file(connection, ROOT / "sql" / "schema.sql")
        connection.commit()
        execute_sql_file(connection, ROOT / "sql" / "views.sql")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main():
    load_dotenv(ROOT / ".env")
    init_database()
    name = connection_params()["database"]
    print(f"Schema and views are ready in database '{name}'.")


if __name__ == "__main__":
    main()
