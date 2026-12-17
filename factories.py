"""Small inserts used by the tests. Each one returns the new primary key."""

from app.db import execute


def make_customer(name="Aisha Khan", email="aisha.khan@example.com", phone="9876501001"):
    return execute(
        "INSERT INTO Customers (full_name, email, phone) VALUES (%s, %s, %s)",
        (name, email, phone),
    )


def make_genre(name="RPG"):
    return execute("INSERT INTO Genres (genre_name) VALUES (%s)", (name,))


def make_platform(name="PC"):
    return execute("INSERT INTO Platforms (platform_name) VALUES (%s)", (name,))


def make_game(title="Shadow Keep", genre_id=None, platform_id=None, year=2022):
    if genre_id is None:
        genre_id = make_genre()
    if platform_id is None:
        platform_id = make_platform()
    return execute(
        """
        INSERT INTO Games (title, release_year, genre_id, platform_id)
        VALUES (%s, %s, %s, %s)
        """,
        (title, year, genre_id, platform_id),
    )


def make_copy(game_id, code="CP-01", condition="Excellent", status="Active"):
    return execute(
        """
        INSERT INTO Game_Copies (game_id, copy_code, condition_rating, operational_status)
        VALUES (%s, %s, %s, %s)
        """,
        (game_id, code, condition, status),
    )
