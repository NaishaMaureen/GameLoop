"""Triggers reject invalid customers and open rentals of copies that are not Active."""

import mysql.connector
import pytest

from scripts.sql_runner import split_sql
from tests.factories import make_copy, make_customer, make_game


def test_trigger_script_stays_one_statement_per_object():
    script = """
    DROP PROCEDURE IF EXISTS sp_validate_customer;
    CREATE PROCEDURE sp_validate_customer()
    BEGIN
        IF 1 = 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No; not this';
        END IF;
    END;
    SELECT 1;
    """
    statements = split_sql(script)
    assert len(statements) == 3
    assert "END IF" in statements[1]
    assert statements[1].rstrip().endswith("END")
    assert statements[2] == "SELECT 1"


def test_phone_without_digits_is_rejected(db):
    with pytest.raises(mysql.connector.Error) as caught:
        make_customer(phone="-------")
    assert caught.value.errno == 1644
    assert "phone" in caught.value.msg.lower()


def test_open_rental_of_maintenance_copy_is_rejected(db):
    from app.db import execute

    customer_id = make_customer(email="trigger.customer@example.com")
    game_id = make_game(title="Trigger Game")
    copy_id = make_copy(game_id, code="CP-TR-01", status="Maintenance")
    with pytest.raises(mysql.connector.Error) as caught:
        execute(
            """
            INSERT INTO Rentals (customer_id, copy_id, due_date, rental_fee)
            VALUES (%s, %s, DATE_ADD(CURRENT_DATE, INTERVAL 7 DAY), 100.00)
            """,
            (customer_id, copy_id),
        )
    assert caught.value.errno == 1644
    assert "Active" in caught.value.msg


def test_returned_rental_of_maintenance_copy_is_history(db):
    from app.db import execute, query_one

    customer_id = make_customer(email="history.customer@example.com")
    game_id = make_game(title="History Game")
    copy_id = make_copy(game_id, code="CP-TR-02", status="Retired")
    rental_id = execute(
        """
        INSERT INTO Rentals (customer_id, copy_id, rented_at, due_date, returned_at, rental_fee)
        VALUES (
            %s, %s,
            DATE_SUB(NOW(), INTERVAL 10 DAY),
            DATE_SUB(CURRENT_DATE, INTERVAL 3 DAY),
            DATE_SUB(NOW(), INTERVAL 2 DAY),
            80.00
        )
        """,
        (customer_id, copy_id),
    )
    row = query_one("SELECT returned_at FROM Rentals WHERE rental_id = %s", (rental_id,))
    assert row["returned_at"] is not None
