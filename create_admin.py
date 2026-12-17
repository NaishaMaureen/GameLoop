"""Create the first administrator. An existing username is left unchanged."""

import getpass
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import get_connection  # noqa: E402

_USERNAME = re.compile(r"^[A-Za-z0-9._-]{3,50}$")
_SAMPLE_PASSWORD = "Admin@12345"


def create_admin(username, password):
    username = (username or "").strip()
    if not _USERNAME.fullmatch(username):
        raise ValueError("Username must be 3 to 50 letters, numbers, dots, underscores or hyphens.")
    if len(password or "") < 8:
        raise ValueError("Password must be at least 8 characters.")
    if os.environ.get("FLASK_ENV") == "production" and password == _SAMPLE_PASSWORD:
        raise ValueError("The sample administrator password cannot be used in production.")

    password_hash = generate_password_hash(password)
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT admin_id FROM Administrators WHERE username = %s",
            (username,),
        )
        if cursor.fetchone():
            print(f"Administrator '{username}' already exists. The password was left unchanged.")
            cursor.close()
            return False
        cursor.execute(
            "INSERT INTO Administrators (username, password_hash) VALUES (%s, %s)",
            (username, password_hash),
        )
        connection.commit()
        cursor.close()
    finally:
        connection.close()
    print(f"Administrator '{username}' created.")
    return True


def ensure_admin_from_env():
    username = os.environ.get("ADMIN_USERNAME", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not username or not password:
        print("ADMIN_USERNAME or ADMIN_PASSWORD is empty, so no administrator was created.")
        return False
    return create_admin(username, password)


def main():
    load_dotenv(ROOT / ".env")
    username = os.environ.get("ADMIN_USERNAME", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not sys.stdin.isatty():
        if not username or not password:
            raise SystemExit("Set ADMIN_USERNAME and ADMIN_PASSWORD in the environment.")
        create_admin(username, password)
        return

    if not username:
        username = input("Administrator username [admin]: ").strip() or "admin"
    if not password:
        password = getpass.getpass("Administrator password: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            raise SystemExit("The passwords did not match.")
    create_admin(username, password)


if __name__ == "__main__":
    main()
