from datetime import date, timedelta
from decimal import Decimal
import threading

import mysql.connector
import pytest

from app.db import execute, query_one
from app.services.rentals import RentalError, create_rental, return_rental
from app.services.reports import overdue_analysis
from tests.factories import make_copy, make_customer, make_game


def _due():
    return date.today() + timedelta(days=7)


def test_rental_can_be_created_and_returned(db):
    customer_id = make_customer()
    copy_id = make_copy(make_game())
    rental_id = create_rental(customer_id, copy_id, _due(), Decimal("149.00"))
    active = query_one(
        "SELECT active_copy_id, returned_at FROM Rentals WHERE rental_id = %s",
        (rental_id,),
    )
    assert active["returned_at"] is None
    assert active["active_copy_id"] == copy_id

    return_rental(rental_id)
    returned = query_one(
        "SELECT active_copy_id, returned_at FROM Rentals WHERE rental_id = %s",
        (rental_id,),
    )
    assert returned["returned_at"] is not None
    assert returned["active_copy_id"] is None

    second = create_rental(customer_id, copy_id, _due(), Decimal("99.00"))
    assert second != rental_id


def test_maintenance_and_retired_copies_cannot_be_rented(db):
    customer_id = make_customer()
    game_id = make_game()
    maintenance = make_copy(game_id, code="CP-M", status="Maintenance")
    retired = make_copy(game_id, code="CP-R", status="Retired")
    with pytest.raises(RentalError, match="Maintenance"):
        create_rental(customer_id, maintenance, _due(), Decimal("50"))
    with pytest.raises(RentalError, match="Retired"):
        create_rental(customer_id, retired, _due(), Decimal("50"))


def test_second_active_rental_is_rejected_by_the_service_and_the_index(db):
    customer_id = make_customer()
    copy_id = make_copy(make_game())
    create_rental(customer_id, copy_id, _due(), Decimal("80"))
    with pytest.raises(RentalError, match="active rental"):
        create_rental(customer_id, copy_id, _due(), Decimal("80"))

    with pytest.raises(mysql.connector.IntegrityError):
        execute(
            """
            INSERT INTO Rentals (customer_id, copy_id, due_date, rental_fee)
            VALUES (%s, %s, %s, %s)
            """,
            (customer_id, copy_id, _due(), Decimal("80")),
        )
    open_rentals = query_one(
        "SELECT COUNT(*) AS n FROM Rentals WHERE copy_id = %s AND returned_at IS NULL",
        (copy_id,),
    )
    assert open_rentals["n"] == 1


def test_past_due_date_is_rejected_for_a_new_rental(db):
    with pytest.raises(RentalError, match="due date"):
        create_rental(
            make_customer(),
            make_copy(make_game()),
            date.today() - timedelta(days=1),
            Decimal("40"),
        )


def test_overdue_is_calculated_and_not_stored(db):
    customer_id = make_customer()
    game_id = make_game()
    overdue_copy = make_copy(game_id, code="CP-OVER")
    future_copy = make_copy(game_id, code="CP-FUTURE")
    returned_copy = make_copy(game_id, code="CP-DONE")
    execute(
        """
        INSERT INTO Rentals (customer_id, copy_id, rented_at, due_date, returned_at, rental_fee)
        VALUES (%s, %s, DATE_SUB(NOW(), INTERVAL 10 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 2 DAY), NULL, 50)
        """,
        (customer_id, overdue_copy),
    )
    execute(
        """
        INSERT INTO Rentals (customer_id, copy_id, rented_at, due_date, returned_at, rental_fee)
        VALUES (%s, %s, NOW(), DATE_ADD(CURRENT_DATE, INTERVAL 4 DAY), NULL, 60)
        """,
        (customer_id, future_copy),
    )
    execute(
        """
        INSERT INTO Rentals (customer_id, copy_id, rented_at, due_date, returned_at, rental_fee)
        VALUES (%s, %s, DATE_SUB(NOW(), INTERVAL 12 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 5 DAY), NOW(), 70)
        """,
        (customer_id, returned_copy),
    )
    overdue = overdue_analysis()
    codes = {row["copy_code"] for row in overdue}
    assert codes == {"CP-OVER"}
    assert overdue[0]["days_overdue"] >= 2


def test_concurrent_rentals_of_one_copy_allow_only_one_winner(db):
    customer_id = make_customer()
    copy_id = make_copy(make_game())
    barrier = threading.Barrier(2)
    outcomes = []
    lock = threading.Lock()

    def attempt():
        barrier.wait(timeout=10)
        try:
            create_rental(customer_id, copy_id, _due(), Decimal("55.00"))
            outcome = "ok"
        except RentalError:
            outcome = "blocked"
        with lock:
            outcomes.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes) == ["blocked", "ok"]
    open_rentals = query_one(
        "SELECT COUNT(*) AS n FROM Rentals WHERE copy_id = %s AND returned_at IS NULL",
        (copy_id,),
    )
    assert open_rentals["n"] == 1
