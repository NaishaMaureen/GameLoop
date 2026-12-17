"""MySQL connections for GameLoop.

Credentials come from the environment. DATABASE_URL wins when it is set.
Otherwise the MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD and
MYSQL_DATABASE variables are used. No password is written in this file.
"""

import os
import re
from contextlib import contextmanager
from urllib.parse import unquote, urlparse

import mysql.connector

_IDENTIFIER = re.compile(r"^[A-Za-z0-9_]+$")
_TIME_ZONE = re.compile(r"^[+-]\d{2}:\d{2}$")
_STRICT_MODE = (
    "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,"
    "NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
)


def connection_params(database=None):
    """Return host, account and database name from the environment."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        parsed = urlparse(url)
        if parsed.scheme not in {"mysql", "mysql+mysqlconnector"}:
            raise ValueError("DATABASE_URL must start with mysql://")
        params = {
            "host": parsed.hostname or "127.0.0.1",
            "port": parsed.port or 3306,
            "user": unquote(parsed.username or ""),
            "password": unquote(parsed.password or ""),
            "database": (database or parsed.path.lstrip("/")),
        }
    else:
        params = {
            "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
            "port": int(os.environ.get("MYSQL_PORT", "3306")),
            "user": os.environ.get("MYSQL_USER", "gameloop"),
            "password": os.environ.get("MYSQL_PASSWORD", ""),
            "database": database or os.environ.get("MYSQL_DATABASE", "gameloop"),
        }
    if params["database"] and not _IDENTIFIER.fullmatch(params["database"]):
        raise ValueError("The database name contains unsupported characters.")
    return params


def get_connection(database=None, with_database=True):
    """Open one MySQL connection. The caller closes it."""
    params = connection_params(database=database)
    db_name = params.pop("database")
    kwargs = {
        "host": params["host"],
        "port": int(params["port"]),
        "user": params["user"],
        "password": params["password"],
        "autocommit": True,
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
        "use_pure": True,
    }
    if with_database:
        if not db_name:
            raise ValueError("No MySQL database name is configured.")
        kwargs["database"] = db_name
    connection = mysql.connector.connect(**kwargs)
    cursor = connection.cursor()
    time_zone = os.environ.get("MYSQL_TIME_ZONE", "+05:30")
    if not _TIME_ZONE.fullmatch(time_zone):
        time_zone = "+05:30"
    cursor.execute(f"SET time_zone = '{time_zone}'")
    cursor.execute(f"SET SESSION sql_mode = '{_STRICT_MODE}'")
    cursor.close()
    return connection


@contextmanager
def db_cursor(dictionary=True):
    """Run one unit of work and commit it. Roll back if it raises."""
    connection = get_connection()
    cursor = connection.cursor(dictionary=dictionary)
    try:
        yield connection, cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


def query_all(sql, params=None):
    with db_cursor() as (_, cursor):
        cursor.execute(sql, params or ())
        return cursor.fetchall()


def query_one(sql, params=None):
    with db_cursor() as (_, cursor):
        cursor.execute(sql, params or ())
        return cursor.fetchone()


def execute(sql, params=None):
    with db_cursor() as (_, cursor):
        cursor.execute(sql, params or ())
        return cursor.lastrowid


def like_contains(term):
    """Build a LIKE pattern. Percent and underscore from the user are removed."""
    cleaned = (term or "").replace("\\", "").replace("%", "").replace("_", "").strip()
    if not cleaned:
        return None
    return f"%{cleaned}%"


def optional_int(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
