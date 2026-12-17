"""Pytest fixtures. They talk only to the database named gameloop_test."""

import os

import mysql.connector
import pytest
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()
os.environ["DATABASE_URL"] = ""
os.environ["MYSQL_DATABASE"] = "gameloop_test"
# TEST_MYSQL_USER lets a developer point tests at an account that can create
# databases, without changing the account the application itself uses.
if os.environ.get("TEST_MYSQL_USER"):
    os.environ["MYSQL_USER"] = os.environ["TEST_MYSQL_USER"]
    if "TEST_MYSQL_PASSWORD" in os.environ:
        os.environ["MYSQL_PASSWORD"] = os.environ["TEST_MYSQL_PASSWORD"]
elif os.environ.get("MYSQL_ROOT_PASSWORD"):
    os.environ["MYSQL_USER"] = os.environ.get("MYSQL_ROOT_USER", "root")
    os.environ["MYSQL_PASSWORD"] = os.environ["MYSQL_ROOT_PASSWORD"]

TEST_DATABASE = "gameloop_test"


def _assert_test_database():
    from app.db import connection_params, query_one

    name = connection_params()["database"]
    if name != TEST_DATABASE:
        raise RuntimeError(f"Refusing to modify database '{name}'.")
    current = query_one("SELECT DATABASE() AS name")
    if current["name"] != TEST_DATABASE:
        raise RuntimeError(f"Connected to '{current['name']}' instead of {TEST_DATABASE}.")


@pytest.fixture(scope="session", autouse=True)
def prepare_database():
    from app.db import connection_params, get_connection
    from scripts.init_db import init_database

    if connection_params()["database"] != TEST_DATABASE:
        raise RuntimeError("Test setup refused to continue because the database name is not gameloop_test.")

    connection = get_connection(with_database=False)
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(f"DROP DATABASE IF EXISTS `{TEST_DATABASE}`")
            connection.commit()
        except mysql.connector.Error as exc:
            # The application account may not be allowed to drop databases.
            # Continuing is safe when gameloop_test already exists for this project.
            if getattr(exc, "errno", None) not in {1044, 1045}:
                raise
        cursor.close()
    finally:
        connection.close()

    init_database()
    _assert_test_database()
    yield


def reset_tables():
    from app.db import get_connection

    _assert_test_database()
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in (
            "Rentals",
            "Rental_Snapshots",
            "Game_Copies",
            "Games",
            "Customers",
            "Genres",
            "Platforms",
            "Seed_Log",
            "Administrators",
        ):
            cursor.execute(f"TRUNCATE TABLE `{table}`")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        connection.commit()
        cursor.close()
    finally:
        connection.close()


@pytest.fixture
def db():
    reset_tables()
    yield


@pytest.fixture
def client(db):
    from app import create_app

    application = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-secret",
        }
    )
    return application.test_client()


@pytest.fixture
def admin(db):
    from app.db import execute

    execute(
        "INSERT INTO Administrators (username, password_hash) VALUES (%s, %s)",
        ("admin", generate_password_hash("Admin@12345")),
    )


@pytest.fixture
def logged_in(client, admin):
    response = client.post(
        "/login",
        data={"username": "admin", "password": "Admin@12345"},
    )
    assert response.status_code == 302
    return client
