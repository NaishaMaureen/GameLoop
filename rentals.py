"""Rental transactions.

Creating a rental follows one locked sequence:

1. Start a transaction.
2. Lock the selected Game_Copies row with SELECT ... FOR UPDATE.
3. Check that the customer exists.
4. Check that the copy is operationally Active.
5. Check that the copy is not already rented.
6. Validate the due date and the rental fee.
7. Insert the rental.
8. Commit. Any error rolls the transaction back.

A second active rental of the same copy also fails in MySQL. The generated
column active_copy_id is included in a UNIQUE index, and that index allows
many NULL values for rentals that have already been returned.
"""

from datetime import date, datetime
from decimal import Decimal

import mysql.connector

from app.db import get_connection


class RentalError(ValueError):
    """A business rule stopped the rental change. The message is safe to show."""


def create_rental(customer_id, copy_id, due_date, rental_fee):
    if isinstance(due_date, datetime):
        due_date = due_date.date()
    if not isinstance(due_date, date):
        raise RentalError("The due date is not a valid date.")

    try:
        fee = Decimal(str(rental_fee)).quantize(Decimal("0.01"))
    except (ArithmeticError, ValueError) as exc:
        raise RentalError("The rental fee is not a valid amount.") from exc

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        # Isolation is part of the concurrency control for this critical section.
        connection.start_transaction(isolation_level="REPEATABLE READ")

        cursor.execute(
            """
            SELECT copy_id, operational_status
            FROM Game_Copies
            WHERE copy_id = %s
            FOR UPDATE
            """,
            (copy_id,),
        )
        copy_row = cursor.fetchone()
        if copy_row is None:
            raise RentalError("That physical copy does not exist.")

        cursor.execute(
            "SELECT customer_id FROM Customers WHERE customer_id = %s",
            (customer_id,),
        )
        if cursor.fetchone() is None:
            raise RentalError("That customer does not exist.")

        if copy_row["operational_status"] != "Active":
            raise RentalError(
                f"This copy is marked {copy_row['operational_status']} and cannot be rented."
            )

        # Lock any open rental row as well. The unique index is the final guard
        # if two transactions reach the INSERT together.
        cursor.execute(
            """
            SELECT rental_id
            FROM Rentals
            WHERE copy_id = %s AND returned_at IS NULL
            FOR UPDATE
            """,
            (copy_id,),
        )
        if cursor.fetchone() is not None:
            raise RentalError("This copy already has an active rental.")

        cursor.execute("SELECT CURRENT_DATE AS today")
        today = cursor.fetchone()["today"]
        if isinstance(today, datetime):
            today = today.date()
        if due_date < today:
            raise RentalError("The due date cannot be earlier than today.")
        if fee <= 0 or fee > Decimal("999999.99"):
            raise RentalError("The rental fee must be greater than zero.")

        cursor.execute(
            """
            INSERT INTO Rentals (customer_id, copy_id, due_date, rental_fee)
            VALUES (%s, %s, %s, %s)
            """,
            (customer_id, copy_id, due_date, fee),
        )
        rental_id = cursor.lastrowid
        connection.commit()
        return rental_id
    except RentalError:
        connection.rollback()
        raise
    except mysql.connector.Error as exc:
        connection.rollback()
        errno = getattr(exc, "errno", None)
        if errno == 1062:
            raise RentalError(
                "This copy already has an active rental. The database rejected a second one."
            ) from exc
        if errno == 1213:
            raise RentalError(
                "This copy was being updated at the same time. Please try the rental again."
            ) from exc
        if errno == 3819:
            raise RentalError("The rental does not satisfy a database constraint.") from exc
        if errno == 1644:
            raise RentalError(getattr(exc, "msg", None) or "The database rejected this rental.") from exc
        raise
    finally:
        cursor.close()
        connection.close()


def return_rental(rental_id):
    """Mark one open rental as returned. The generated column then becomes NULL."""
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        connection.start_transaction(isolation_level="REPEATABLE READ")
        cursor.execute(
            """
            SELECT rental_id, returned_at, copy_id
            FROM Rentals
            WHERE rental_id = %s
            FOR UPDATE
            """,
            (rental_id,),
        )
        row = cursor.fetchone()
        if row is None:
            raise RentalError("That rental does not exist.")
        if row["returned_at"] is not None:
            raise RentalError("This rental has already been returned.")
        cursor.execute(
            "UPDATE Rentals SET returned_at = NOW() WHERE rental_id = %s",
            (rental_id,),
        )
        connection.commit()
    except RentalError:
        connection.rollback()
        raise
    except mysql.connector.Error:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()
