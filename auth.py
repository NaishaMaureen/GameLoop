"""Administrator login and logout."""

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.auth import safe_next
from app.db import query_one
from app.forms import LoginForm

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_id"):
        return redirect(url_for("dashboard.index"))

    form = LoginForm()
    if form.validate_on_submit():
        admin = query_one(
            """
            SELECT admin_id, username, password_hash
            FROM Administrators
            WHERE username = %s
            """,
            (form.username.data,),
        )
        if admin and check_password_hash(admin["password_hash"], form.password.data):
            session.clear()
            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]
            session.permanent = True
            destination = safe_next(request.form.get("next") or request.args.get("next"))
            return redirect(destination or url_for("dashboard.index"))
        flash("Those credentials were not recognised.", "danger")

    return render_template("login.html", form=form, next_url=request.args.get("next", ""))


@bp.post("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))
