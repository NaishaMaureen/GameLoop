"""Operational home page. Counts come from MySQL, not from the template."""

from flask import Blueprint, render_template, url_for

from app.auth import login_required
from app.services.reports import get_summary, monthly_trends, recent_rentals

bp = Blueprint("dashboard", __name__)
bp.before_request(login_required)


def _money(value):
    return f"₹{value:,.2f}"


@bp.get("/")
def index():
    summary = get_summary()
    cards = [
        {"label": "Games", "value": summary["total_games"], "href": url_for("games.index")},
        {"label": "Physical copies", "value": summary["total_copies"], "href": url_for("inventory.index")},
        {"label": "Customers", "value": summary["total_customers"], "href": url_for("customers.index")},
        {"label": "Rentals", "value": summary["total_rentals"], "href": url_for("rentals.index", view="all")},
        {"label": "Active rentals", "value": summary["active_rentals"], "href": url_for("rentals.index", view="active")},
        {
            "label": "Overdue",
            "value": summary["overdue_rentals"],
            "href": url_for("rentals.index", view="overdue"),
            "alert": summary["overdue_rentals"] > 0,
        },
        {"label": "Recorded fees", "value": _money(summary["total_fees"]), "href": url_for("analytics.index")},
    ]
    monthly = monthly_trends()
    chart = {
        "labels": [row["rental_month"] for row in monthly],
        "fees": [float(row["total_recorded_rental_fees"] or 0) for row in monthly],
    }
    return render_template("dashboard.html", cards=cards, recent=recent_rentals(), chart=chart)
