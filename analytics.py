"""Analytics page. Chart.js draws the rows returned by the report queries."""

from flask import Blueprint, render_template

from app.auth import login_required
from app.services.reports import load_analytics

bp = Blueprint("analytics", __name__, url_prefix="/analytics")
bp.before_request(login_required)


@bp.get("/")
def index():
    return render_template("analytics/index.html", report=load_analytics())
