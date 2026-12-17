"""Game catalogue, plus the genre and platform lookup values games depend on."""

import mysql.connector
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.auth import login_required
from app.db import execute, like_contains, optional_int, query_all, query_one
from app.forms import DeleteForm, GameForm, GenreForm, PlatformForm

bp = Blueprint("games", __name__, url_prefix="/games")
bp.before_request(login_required)


def _choice_rows(sql):
    return [(row["id"], row["label"]) for row in query_all(sql)]


def _prepare_game_form(form):
    form.genre_id.choices = _choice_rows(
        "SELECT genre_id AS id, genre_name AS label FROM Genres ORDER BY genre_name"
    )
    form.platform_id.choices = _choice_rows(
        "SELECT platform_id AS id, platform_name AS label FROM Platforms ORDER BY platform_name"
    )
    return form


def _save_game(form, game_id=None):
    if query_one("SELECT genre_id FROM Genres WHERE genre_id = %s", (form.genre_id.data,)) is None:
        form.genre_id.errors.append("Choose a genre that exists.")
        return None
    if query_one("SELECT platform_id FROM Platforms WHERE platform_id = %s", (form.platform_id.data,)) is None:
        form.platform_id.errors.append("Choose a platform that exists.")
        return None
    params = (form.title.data, form.release_year.data, form.genre_id.data, form.platform_id.data)
    try:
        if game_id is None:
            return execute(
                """
                INSERT INTO Games (title, release_year, genre_id, platform_id)
                VALUES (%s, %s, %s, %s)
                """,
                params,
            )
        execute(
            """
            UPDATE Games
            SET title = %s, release_year = %s, genre_id = %s, platform_id = %s
            WHERE game_id = %s
            """,
            (*params, game_id),
        )
        return game_id
    except mysql.connector.IntegrityError as exc:
        if getattr(exc, "errno", None) == 1452:
            form.genre_id.errors.append("The genre or platform is no longer available.")
            return None
        raise


@bp.get("/")
def index():
    term = request.args.get("q", "")
    genre_id = optional_int(request.args.get("genre_id"))
    platform_id = optional_int(request.args.get("platform_id"))
    pattern = like_contains(term)
    sql = """
        SELECT
            g.game_id,
            g.title,
            g.release_year,
            ge.genre_name,
            p.platform_name,
            (SELECT COUNT(*) FROM Game_Copies AS gc WHERE gc.game_id = g.game_id) AS copy_count
        FROM Games AS g
        INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
        INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
        WHERE 1 = 1
    """
    params = []
    if pattern:
        sql += " AND g.title LIKE %s"
        params.append(pattern)
    if genre_id is not None:
        sql += " AND g.genre_id = %s"
        params.append(genre_id)
    if platform_id is not None:
        sql += " AND g.platform_id = %s"
        params.append(platform_id)
    sql += " ORDER BY g.title"
    games = query_all(sql, params)
    genres = query_all("SELECT genre_id, genre_name FROM Genres ORDER BY genre_name")
    platforms = query_all("SELECT platform_id, platform_name FROM Platforms ORDER BY platform_name")
    return render_template(
        "games/list.html",
        games=games,
        genres=genres,
        platforms=platforms,
        term=term,
        genre_id=genre_id,
        platform_id=platform_id,
    )


@bp.route("/new", methods=["GET", "POST"])
def create():
    form = _prepare_game_form(GameForm())
    if not form.genre_id.choices or not form.platform_id.choices:
        flash("Add at least one genre and one platform before adding a game.", "warning")
        return redirect(url_for("games.lookups"))
    if form.validate_on_submit():
        game_id = _save_game(form)
        if game_id is not None:
            flash("Game added.", "success")
            return redirect(url_for("games.detail", game_id=game_id))
    return render_template("games/form.html", form=form, heading="Add game")


@bp.route("/<int:game_id>/edit", methods=["GET", "POST"])
def edit(game_id):
    game = query_one(
        """
        SELECT game_id, title, release_year, genre_id, platform_id
        FROM Games
        WHERE game_id = %s
        """,
        (game_id,),
    )
    if game is None:
        abort(404)
    form = _prepare_game_form(GameForm())
    if form.validate_on_submit():
        saved = _save_game(form, game_id)
        if saved is not None:
            flash("Game updated.", "success")
            return redirect(url_for("games.detail", game_id=game_id))
    elif request.method == "GET":
        form.title.data = game["title"]
        form.release_year.data = int(game["release_year"]) if game["release_year"] is not None else None
        form.genre_id.data = game["genre_id"]
        form.platform_id.data = game["platform_id"]
    return render_template("games/form.html", form=form, heading="Edit game", game=game)


@bp.get("/<int:game_id>")
def detail(game_id):
    game = query_one(
        """
        SELECT
            g.game_id,
            g.title,
            g.release_year,
            ge.genre_name,
            p.platform_name,
            s.total_physical_copies,
            s.total_rental_count,
            s.total_recorded_rental_fees
        FROM Games AS g
        INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
        INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
        INNER JOIN v_game_rental_summary AS s ON s.game_id = g.game_id
        WHERE g.game_id = %s
        """,
        (game_id,),
    )
    if game is None:
        abort(404)
    copies = query_all(
        """
        SELECT
            gc.copy_id,
            gc.copy_code,
            gc.condition_rating,
            gc.operational_status,
            CASE
                WHEN gc.operational_status <> 'Active' THEN 'Unavailable'
                WHEN open_rental.rental_id IS NOT NULL THEN 'Rented'
                ELSE 'Available'
            END AS availability
        FROM Game_Copies AS gc
        LEFT JOIN Rentals AS open_rental
            ON open_rental.copy_id = gc.copy_id
           AND open_rental.returned_at IS NULL
        WHERE gc.game_id = %s
        ORDER BY gc.copy_code
        """,
        (game_id,),
    )
    return render_template("games/detail.html", game=game, copies=copies)


@bp.route("/lookups", methods=["GET", "POST"])
def lookups():
    genre_form = GenreForm()
    platform_form = PlatformForm()
    delete_form = DeleteForm()

    if request.method == "POST" and request.form.get("action") == "add-genre" and genre_form.validate_on_submit():
        try:
            execute("INSERT INTO Genres (genre_name) VALUES (%s)", (genre_form.genre_name.data,))
            flash("Genre added.", "success")
            return redirect(url_for("games.lookups"))
        except mysql.connector.IntegrityError:
            genre_form.genre_name.errors.append("That genre already exists.")

    if request.method == "POST" and request.form.get("action") == "add-platform" and platform_form.validate_on_submit():
        try:
            execute(
                "INSERT INTO Platforms (platform_name) VALUES (%s)",
                (platform_form.platform_name.data,),
            )
            flash("Platform added.", "success")
            return redirect(url_for("games.lookups"))
        except mysql.connector.IntegrityError:
            platform_form.platform_name.errors.append("That platform already exists.")

    genres = query_all(
        """
        SELECT ge.genre_id, ge.genre_name, COUNT(g.game_id) AS game_count
        FROM Genres AS ge
        LEFT JOIN Games AS g ON g.genre_id = ge.genre_id
        GROUP BY ge.genre_id, ge.genre_name
        ORDER BY ge.genre_name
        """
    )
    platforms = query_all(
        """
        SELECT p.platform_id, p.platform_name, COUNT(g.game_id) AS game_count
        FROM Platforms AS p
        LEFT JOIN Games AS g ON g.platform_id = p.platform_id
        GROUP BY p.platform_id, p.platform_name
        ORDER BY p.platform_name
        """
    )
    return render_template(
        "games/lookups.html",
        genre_form=genre_form,
        platform_form=platform_form,
        delete_form=delete_form,
        genres=genres,
        platforms=platforms,
    )


@bp.post("/genres/<int:genre_id>/delete")
def delete_genre(genre_id):
    form = DeleteForm()
    if not form.validate_on_submit():
        abort(400)
    try:
        execute("DELETE FROM Genres WHERE genre_id = %s", (genre_id,))
        flash("Genre removed.", "success")
    except mysql.connector.IntegrityError:
        flash("This genre is used by at least one game, so the database blocked the delete.", "warning")
    return redirect(url_for("games.lookups"))


@bp.post("/platforms/<int:platform_id>/delete")
def delete_platform(platform_id):
    form = DeleteForm()
    if not form.validate_on_submit():
        abort(400)
    try:
        execute("DELETE FROM Platforms WHERE platform_id = %s", (platform_id,))
        flash("Platform removed.", "success")
    except mysql.connector.IntegrityError:
        flash("This platform is used by at least one game, so the database blocked the delete.", "warning")
    return redirect(url_for("games.lookups"))
