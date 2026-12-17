"""Physical copies. Availability is calculated, never stored."""

import mysql.connector
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.auth import login_required
from app.db import execute, like_contains, query_all, query_one
from app.forms import CopyForm, CopyUpdateForm

bp = Blueprint("inventory", __name__, url_prefix="/inventory")
bp.before_request(login_required)

_COPY_SELECT = """
    SELECT
        gc.copy_id,
        gc.copy_code,
        gc.condition_rating,
        gc.operational_status,
        g.game_id,
        g.title,
        CASE
            WHEN gc.operational_status <> 'Active' THEN 'Unavailable'
            WHEN open_rental.rental_id IS NOT NULL THEN 'Rented'
            ELSE 'Available'
        END AS availability
    FROM Game_Copies AS gc
    INNER JOIN Games AS g ON g.game_id = gc.game_id
    LEFT JOIN Rentals AS open_rental
        ON open_rental.copy_id = gc.copy_id
       AND open_rental.returned_at IS NULL
"""


def _game_choices():
    return [
        (row["game_id"], f"{row['title']} ({row['platform_name']})")
        for row in query_all(
            """
            SELECT g.game_id, g.title, p.platform_name
            FROM Games AS g
            INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
            ORDER BY g.title, p.platform_name
            """
        )
    ]


@bp.get("/")
def index():
    term = request.args.get("q", "")
    status = request.args.get("status", "")
    availability = request.args.get("availability", "")
    pattern = like_contains(term)
    sql = _COPY_SELECT + " WHERE 1 = 1"
    params = []
    if status in {"Active", "Maintenance", "Retired"}:
        sql += " AND gc.operational_status = %s"
        params.append(status)
    if availability == "Available":
        sql += " AND gc.operational_status = 'Active' AND open_rental.rental_id IS NULL"
    elif availability == "Rented":
        sql += " AND open_rental.rental_id IS NOT NULL"
    elif availability == "Unavailable":
        sql += " AND gc.operational_status <> 'Active'"
    if pattern:
        sql += " AND (gc.copy_code LIKE %s OR g.title LIKE %s)"
        params.extend([pattern, pattern])
    sql += " ORDER BY g.title, gc.copy_code"
    copies = query_all(sql, params)
    return render_template(
        "inventory/list.html",
        copies=copies,
        term=term,
        status=status,
        availability=availability,
    )


@bp.route("/new", methods=["GET", "POST"])
def create():
    form = CopyForm()
    form.game_id.choices = _game_choices()
    if not form.game_id.choices:
        flash("Add a game before registering a physical copy.", "warning")
        return redirect(url_for("games.create"))
    if form.validate_on_submit():
        if query_one("SELECT game_id FROM Games WHERE game_id = %s", (form.game_id.data,)) is None:
            form.game_id.errors.append("Choose a game that exists.")
        else:
            try:
                execute(
                    """
                    INSERT INTO Game_Copies (game_id, copy_code, condition_rating, operational_status)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        form.game_id.data,
                        form.copy_code.data,
                        form.condition_rating.data,
                        form.operational_status.data,
                    ),
                )
            except mysql.connector.IntegrityError as exc:
                if getattr(exc, "errno", None) == 1062:
                    form.copy_code.errors.append("That copy code is already in use.")
                else:
                    flash("The database rejected this copy.", "danger")
            else:
                flash("Physical copy added.", "success")
                return redirect(url_for("inventory.index"))
    return render_template("inventory/form.html", form=form, heading="Add physical copy", mode="create")


@bp.route("/<int:copy_id>/edit", methods=["GET", "POST"])
def edit(copy_id):
    copy = query_one(_COPY_SELECT + " WHERE gc.copy_id = %s", (copy_id,))
    if copy is None:
        abort(404)
    form = CopyUpdateForm()
    if form.validate_on_submit():
        execute(
            """
            UPDATE Game_Copies
            SET condition_rating = %s, operational_status = %s
            WHERE copy_id = %s
            """,
            (form.condition_rating.data, form.operational_status.data, copy_id),
        )
        if copy["availability"] == "Rented" and form.operational_status.data != "Active":
            flash(
                "Status updated. This copy still has an open rental, so record the return when the customer brings it back.",
                "warning",
            )
        else:
            flash("Copy updated.", "success")
        return redirect(url_for("inventory.index"))
    if request.method == "GET":
        form.condition_rating.data = copy["condition_rating"]
        form.operational_status.data = copy["operational_status"]
    return render_template(
        "inventory/form.html",
        form=form,
        heading="Edit physical copy",
        copy=copy,
        mode="edit",
    )
