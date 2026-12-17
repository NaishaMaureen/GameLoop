"""Analytics page. Chart.js draws the rows returned by the report queries."""

from pathlib import Path

from flask import Blueprint, flash, redirect, render_template, url_for

from app.auth import login_required
from app.services.reports import database_objects, load_analytics, record_snapshot

bp = Blueprint("analytics", __name__, url_prefix="/analytics")
bp.before_request(login_required)

_SQL_FILES = ("schema.sql", "triggers.sql", "views.sql", "analytics_queries.sql", "seed.sql")


@bp.get("/")
def index():
    return render_template("analytics/index.html", report=load_analytics())


@bp.post("/snapshot")
def snapshot():
    record_snapshot("manual")
    flash(
        "Snapshot saved. The event ev_daily_rental_snapshot runs this same insert once a day.",
        "success",
    )
    return redirect(url_for("analytics.index") + "#snapshots")


@bp.get("/sql")
def sql_library():
    root = Path(__file__).resolve().parents[2] / "sql"
    files = [{"name": name, "body": (root / name).read_text(encoding="utf-8")} for name in _SQL_FILES]
    return render_template("analytics/sql.html", files=files, objects=database_objects())
