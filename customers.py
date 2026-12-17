"""Customer maintenance and rental history."""

import mysql.connector
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.auth import login_required
from app.db import execute, like_contains, query_all, query_one
from app.forms import CustomerForm

bp = Blueprint("customers", __name__, url_prefix="/customers")
bp.before_request(login_required)


def _save_customer(form, customer_id=None):
    phone = form.phone.data or None
    params = (form.full_name.data, form.email.data, phone)
    try:
        if customer_id is None:
            return execute(
                """
                INSERT INTO Customers (full_name, email, phone)
                VALUES (%s, %s, %s)
                """,
                params,
            )
        execute(
            """
            UPDATE Customers
            SET full_name = %s, email = %s, phone = %s
            WHERE customer_id = %s
            """,
            (*params, customer_id),
        )
        return customer_id
    except mysql.connector.Error as exc:
        errno = getattr(exc, "errno", None)
        if errno == 1062:
            form.email.errors.append("A customer with this email already exists.")
            return None
        if errno == 1644:
            message = getattr(exc, "msg", None) or "The database rejected this customer."
            if "phone" in message.lower():
                form.phone.errors.append(message)
            elif "email" in message.lower():
                form.email.errors.append(message)
            else:
                form.full_name.errors.append(message)
            return None
        raise


@bp.get("/")
def index():
    term = request.args.get("q", "")
    pattern = like_contains(term)
    sql = """
        SELECT
            c.customer_id,
            c.full_name,
            c.email,
            c.phone,
            c.created_at,
            COUNT(r.rental_id) AS rental_count
        FROM Customers AS c
        LEFT JOIN Rentals AS r ON r.customer_id = c.customer_id
    """
    params = ()
    if pattern:
        sql += """
            WHERE c.full_name LIKE %s
               OR c.email LIKE %s
               OR IFNULL(c.phone, '') LIKE %s
        """
        params = (pattern, pattern, pattern)
    sql += """
        GROUP BY c.customer_id, c.full_name, c.email, c.phone, c.created_at
        ORDER BY c.full_name
    """
    customers = query_all(sql, params)
    return render_template("customers/list.html", customers=customers, term=term)


@bp.route("/new", methods=["GET", "POST"])
def create():
    form = CustomerForm()
    if form.validate_on_submit():
        customer_id = _save_customer(form)
        if customer_id is not None:
            flash("Customer added.", "success")
            return redirect(url_for("customers.detail", customer_id=customer_id))
    return render_template("customers/form.html", form=form, heading="Add customer")


@bp.route("/<int:customer_id>/edit", methods=["GET", "POST"])
def edit(customer_id):
    customer = query_one(
        "SELECT customer_id, full_name, email, phone FROM Customers WHERE customer_id = %s",
        (customer_id,),
    )
    if customer is None:
        abort(404)
    form = CustomerForm()
    if form.validate_on_submit():
        saved = _save_customer(form, customer_id)
        if saved is not None:
            flash("Customer updated.", "success")
            return redirect(url_for("customers.detail", customer_id=customer_id))
    elif request.method == "GET":
        form.full_name.data = customer["full_name"]
        form.email.data = customer["email"]
        form.phone.data = customer["phone"] or ""
    return render_template(
        "customers/form.html",
        form=form,
        heading="Edit customer",
        customer=customer,
    )


@bp.get("/<int:customer_id>")
def detail(customer_id):
    customer = query_one(
        """
        SELECT
            c.customer_id,
            c.full_name,
            c.email,
            c.phone,
            c.created_at,
            COUNT(r.rental_id) AS rental_count,
            COALESCE(SUM(r.rental_fee), 0) AS total_fees
        FROM Customers AS c
        LEFT JOIN Rentals AS r ON r.customer_id = c.customer_id
        WHERE c.customer_id = %s
        GROUP BY c.customer_id, c.full_name, c.email, c.phone, c.created_at
        """,
        (customer_id,),
    )
    if customer is None:
        abort(404)
    history = query_all(
        """
        SELECT
            r.rental_id,
            r.rented_at,
            r.due_date,
            r.returned_at,
            r.rental_fee,
            g.title,
            gc.copy_code,
            CASE
                WHEN r.returned_at IS NOT NULL THEN 'Returned'
                WHEN r.due_date < CURRENT_DATE THEN 'Overdue'
                ELSE 'Active'
            END AS rental_state
        FROM Rentals AS r
        INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        WHERE r.customer_id = %s
        ORDER BY r.rented_at DESC
        """,
        (customer_id,),
    )
    return render_template("customers/detail.html", customer=customer, history=history)
