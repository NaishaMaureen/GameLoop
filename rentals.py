"""Create rentals, list them, and record returns."""

from datetime import date, timedelta
from decimal import Decimal

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from app.auth import login_required
from app.db import query_all, query_one
from app.forms import RentalForm
from app.services.rentals import RentalError, create_rental, return_rental

bp = Blueprint("rentals", __name__, url_prefix="/rentals")
bp.before_request(login_required)

_FILTERS = {
    "active": "r.returned_at IS NULL",
    "overdue": "r.returned_at IS NULL AND r.due_date < CURRENT_DATE",
    "returned": "r.returned_at IS NOT NULL",
    "all": "1 = 1",
}

_RENTAL_SQL = """
    SELECT
        r.rental_id,
        r.rented_at,
        r.due_date,
        r.returned_at,
        r.rental_fee,
        c.customer_id,
        c.full_name,
        g.game_id,
        g.title,
        gc.copy_id,
        gc.copy_code,
        CASE
            WHEN r.returned_at IS NOT NULL THEN 'Returned'
            WHEN r.due_date < CURRENT_DATE THEN 'Overdue'
            ELSE 'Active'
        END AS rental_state
    FROM Rentals AS r
    INNER JOIN Customers AS c ON c.customer_id = r.customer_id
    INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
    INNER JOIN Games AS g ON g.game_id = gc.game_id
"""


def _counts():
    row = query_one(
        """
        SELECT
            COALESCE(SUM(CASE WHEN returned_at IS NULL THEN 1 ELSE 0 END), 0) AS active_count,
            COALESCE(SUM(CASE WHEN returned_at IS NULL AND due_date < CURRENT_DATE THEN 1 ELSE 0 END), 0) AS overdue_count,
            COALESCE(SUM(CASE WHEN returned_at IS NOT NULL THEN 1 ELSE 0 END), 0) AS returned_count,
            COUNT(*) AS all_count
        FROM Rentals
        """
    )
    return row


@bp.get("/")
def index():
    selected = request.args.get("view", "active")
    if selected not in _FILTERS:
        selected = "active"
    rentals = query_all(
        _RENTAL_SQL + f" WHERE {_FILTERS[selected]} ORDER BY r.rented_at DESC"
    )
    return render_template(
        "rentals/list.html",
        rentals=rentals,
        selected=selected,
        counts=_counts(),
    )


@bp.route("/new", methods=["GET", "POST"])
def create():
    form = RentalForm()
    customers = query_all(
        "SELECT customer_id, full_name, email FROM Customers ORDER BY full_name"
    )
    copies = query_all(
        """
        SELECT gc.copy_id, gc.copy_code, gc.condition_rating, g.title
        FROM Game_Copies AS gc
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        WHERE gc.operational_status = 'Active'
          AND NOT EXISTS (
              SELECT 1
              FROM Rentals AS r
              WHERE r.copy_id = gc.copy_id AND r.returned_at IS NULL
          )
        ORDER BY g.title, gc.copy_code
        """
    )
    form.customer_id.choices = [
        (row["customer_id"], f"{row['full_name']} ({row['email']})") for row in customers
    ]
    form.copy_id.choices = [
        (row["copy_id"], f"{row['copy_code']} — {row['title']} ({row['condition_rating']})")
        for row in copies
    ]
    if request.method == "GET":
        form.due_date.data = date.today() + timedelta(days=7)
        form.rental_fee.data = Decimal("149.00")

    if form.validate_on_submit():
        try:
            create_rental(
                form.customer_id.data,
                form.copy_id.data,
                form.due_date.data,
                form.rental_fee.data,
            )
        except RentalError as exc:
            flash(str(exc), "danger")
        except Exception:
            current_app.logger.exception("Rental creation failed")
            flash("The rental could not be saved.", "danger")
        else:
            flash("Rental recorded.", "success")
            return redirect(url_for("rentals.index", view="active"))

    return render_template(
        "rentals/form.html",
        form=form,
        has_customers=bool(customers),
        has_copies=bool(copies),
    )


@bp.post("/<int:rental_id>/return")
def return_one(rental_id):
    try:
        return_rental(rental_id)
    except RentalError as exc:
        flash(str(exc), "danger")
    except Exception:
        current_app.logger.exception("Rental return failed")
        flash("The return could not be saved.", "danger")
    else:
        flash("Return recorded. The copy can be rented again if it is still Active.", "success")
    return redirect(url_for("rentals.index", view="active"))
