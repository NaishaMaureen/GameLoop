from datetime import datetime
from decimal import Decimal

from app.db import execute, get_connection, query_one
from app.services.reports import (
    copies_never_rented,
    games_never_rented,
    load_analytics,
    most_rented_games,
    repeat_customers,
)
from scripts.sql_runner import execute_sql_file
from tests.factories import make_copy, make_customer, make_game


ROOT_SQL = __import__("pathlib").Path(__file__).resolve().parents[1] / "sql"


def _rental(customer_id, copy_id, rented_at, due_date, returned_at, fee):
    execute(
        """
        INSERT INTO Rentals (customer_id, copy_id, rented_at, due_date, returned_at, rental_fee)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (customer_id, copy_id, rented_at, due_date, returned_at, fee),
    )


def test_game_summary_view_does_not_fan_out_counts(db):
    customer_id = make_customer()
    game_a = make_game(title="Shadow Keep")
    copy_a = make_copy(game_a, code="CP-A1")
    make_copy(game_a, code="CP-A2")
    _rental(customer_id, copy_a, datetime(2026, 1, 5, 10, 0), "2026-01-12", datetime(2026, 1, 11, 10, 0), Decimal("10.00"))
    _rental(customer_id, copy_a, datetime(2026, 2, 2, 10, 0), "2026-02-09", None, Decimal("15.00"))

    game_b = make_game(
        title="Quiet Orbit",
        genre_id=query_one("SELECT genre_id FROM Games WHERE game_id = %s", (game_a,))["genre_id"],
        platform_id=query_one("SELECT platform_id FROM Games WHERE game_id = %s", (game_a,))["platform_id"],
    )
    summary = query_one(
        """
        SELECT total_physical_copies, total_rental_count, total_recorded_rental_fees
        FROM v_game_rental_summary
        WHERE game_id = %s
        """,
        (game_a,),
    )
    assert summary["total_physical_copies"] == 2
    assert summary["total_rental_count"] == 2
    assert summary["total_recorded_rental_fees"] == Decimal("25.00")

    empty = query_one(
        """
        SELECT total_physical_copies, total_rental_count, total_recorded_rental_fees
        FROM v_game_rental_summary
        WHERE game_id = %s
        """,
        (game_b,),
    )
    assert empty["total_physical_copies"] == 0
    assert empty["total_rental_count"] == 0
    assert empty["total_recorded_rental_fees"] == Decimal("0.00")

    months = query_one(
        """
        SELECT number_of_rentals, total_recorded_rental_fees
        FROM v_monthly_rental_revenue
        WHERE rental_month = '2026-01'
        """
    )
    assert months["number_of_rentals"] == 1
    assert months["total_recorded_rental_fees"] == Decimal("10.00")


def test_reuse_view_counts_completed_rentals(db):
    customer_id = make_customer()
    copy_id = make_copy(make_game(), code="CP-REUSE")
    _rental(customer_id, copy_id, datetime(2026, 3, 1, 9, 0), "2026-03-08", datetime(2026, 3, 7, 9, 0), Decimal("20"))
    _rental(customer_id, copy_id, datetime(2026, 4, 1, 9, 0), "2026-04-08", None, Decimal("20"))
    row = query_one(
        "SELECT total_rentals, completed_rentals FROM v_copy_reuse_summary WHERE copy_id = %s",
        (copy_id,),
    )
    assert row["total_rentals"] == 2
    assert row["completed_rentals"] == 1


def test_analytics_lists_match_the_sample_rules(db):
    customer_a = make_customer(name="Aisha Khan", email="aisha.khan@example.com")
    customer_b = make_customer(name="Arjun Nair", email="arjun.nair@example.com", phone=None)
    genre_id = query_one("SELECT genre_id FROM Genres LIMIT 1")
    # genre table was truncated, so create through the game helper
    game_rented = make_game(title="Neon Racer")
    genre_id = query_one("SELECT genre_id FROM Games WHERE game_id = %s", (game_rented,))["genre_id"]
    platform_id = query_one("SELECT platform_id FROM Games WHERE game_id = %s", (game_rented,))["platform_id"]
    game_idle = make_game(title="Quiet Orbit", genre_id=genre_id, platform_id=platform_id)
    busy = make_copy(game_rented, code="CP-BUSY")
    make_copy(game_idle, code="CP-IDLE")
    _rental(customer_a, busy, datetime(2026, 5, 1, 12, 0), "2026-05-08", datetime(2026, 5, 6, 12, 0), Decimal("100"))
    _rental(customer_a, busy, datetime(2026, 6, 1, 12, 0), "2026-06-08", datetime(2026, 6, 6, 12, 0), Decimal("120"))
    _unused = customer_b

    report = load_analytics()
    assert most_rented_games()[0]["title"] == "Neon Racer"
    assert report["reuse"]["copies_rented_more_than_once"] == 1
    assert report["reuse"]["reuse_pct"] == 50.0
    assert report["reuse"]["completed_rentals"] == 2
    assert [row["title"] for row in games_never_rented()] == ["Quiet Orbit"]
    assert [row["copy_code"] for row in copies_never_rented()] == ["CP-IDLE"]
    assert repeat_customers()[0]["full_name"] == "Aisha Khan"
    assert report["summary"]["total_rentals"] == 2


def test_seed_and_analytics_script_are_safe_to_rerun(db):
    from scripts.seed_db import run_seed

    assert query_one("SELECT DATABASE() AS name")["name"] == "gameloop_test"
    first = run_seed()
    second = run_seed()
    assert first == 34
    assert second == 34
    assert query_one("SELECT COUNT(*) AS n FROM Customers")["n"] == 12
    assert query_one("SELECT COUNT(*) AS n FROM Games")["n"] == 12
    assert query_one("SELECT COUNT(*) AS n FROM Game_Copies")["n"] == 19
    assert query_one("SELECT COUNT(*) AS n FROM Rentals WHERE returned_at IS NULL")["n"] == 5
    assert query_one(
        "SELECT COUNT(*) AS n FROM Rentals WHERE returned_at IS NULL AND due_date < CURRENT_DATE"
    )["n"] == 2
    assert query_one(
        """
        SELECT COUNT(r.rental_id) AS n
        FROM Customers AS c
        LEFT JOIN Rentals AS r ON r.customer_id = c.customer_id
        WHERE c.email = 'nisha.verma@example.com'
        GROUP BY c.customer_id
        """
    )["n"] == 0
    never = query_one(
        """
        SELECT g.title
        FROM Games AS g
        WHERE g.title = 'Quiet Orbit'
          AND NOT EXISTS (
              SELECT 1 FROM Game_Copies AS gc
              INNER JOIN Rentals AS r ON r.copy_id = gc.copy_id
              WHERE gc.game_id = g.game_id
          )
        """
    )
    assert never["title"] == "Quiet Orbit"

    connection = get_connection()
    try:
        connection.autocommit = False
        execute_sql_file(connection, ROOT_SQL / "analytics_queries.sql")
        connection.commit()
    finally:
        connection.close()

    phone = query_one(
        "SELECT phone FROM Customers WHERE email = 'nisha.verma@example.com'"
    )["phone"]
    assert phone == "9876501012"
    demo = query_one(
        "SELECT COUNT(*) AS n FROM Customers WHERE email = 'delete.demo@example.com'"
    )["n"]
    assert demo == 0
    assert query_one("SELECT COUNT(*) AS n FROM Rentals")["n"] == 34

    index = query_one(
        """
        SELECT NON_UNIQUE
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = 'Rentals'
          AND INDEX_NAME = 'uq_rentals_active_copy'
        """
    )
    assert index["NON_UNIQUE"] == 0
