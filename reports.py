"""SQL that powers the dashboard and the analytics page.

Every figure is calculated in MySQL. Nothing on those pages is hardcoded.
Three of the queries read the views in sql/views.sql. The others use joins,
aggregates, GROUP BY, HAVING or subqueries directly.
"""

from app.db import execute, query_all, query_one


def _zero_int(value):
    return int(value or 0)


def _percent(part, whole):
    if not whole:
        return 0.0
    return round(100 * float(part) / float(whole), 1)


def get_summary():
    row = query_one(
        """
        SELECT
            (SELECT COUNT(*) FROM Games) AS total_games,
            (SELECT COUNT(*) FROM Game_Copies) AS total_copies,
            (SELECT COUNT(*) FROM Customers) AS total_customers,
            (SELECT COUNT(*) FROM Rentals) AS total_rentals,
            (SELECT COUNT(*) FROM Rentals WHERE returned_at IS NULL) AS active_rentals,
            (SELECT COUNT(*) FROM Rentals
             WHERE returned_at IS NULL AND due_date < CURRENT_DATE) AS overdue_rentals,
            (SELECT COALESCE(SUM(rental_fee), 0) FROM Rentals) AS total_fees
        """
    )
    return row


def recent_rentals(limit=8):
    return query_all(
        """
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
        ORDER BY r.rented_at DESC
        LIMIT %s
        """,
        (int(limit),),
    )


def fee_statistics():
    return query_one(
        """
        SELECT
            COUNT(*) AS rental_count,
            COALESCE(SUM(rental_fee), 0) AS total_fees,
            COALESCE(ROUND(AVG(rental_fee), 2), 0) AS average_fee,
            COALESCE(MIN(rental_fee), 0) AS lowest_fee,
            COALESCE(MAX(rental_fee), 0) AS highest_fee
        FROM Rentals
        """
    )


def most_rented_games():
    return query_all(
        """
        SELECT title, genre, platform, total_rental_count, total_recorded_rental_fees
        FROM v_game_rental_summary
        WHERE total_rental_count > 0
        ORDER BY total_rental_count DESC, title
        LIMIT 8
        """
    )


def games_rented_above_average():
    """Correlated subquery: each game is compared with the average game."""
    return query_all(
        """
        SELECT
            g.game_id,
            g.title,
            (
                SELECT COUNT(r.rental_id)
                FROM Game_Copies AS gc
                INNER JOIN Rentals AS r ON r.copy_id = gc.copy_id
                WHERE gc.game_id = g.game_id
            ) AS rental_count
        FROM Games AS g
        WHERE (
            SELECT COUNT(r.rental_id)
            FROM Game_Copies AS gc
            INNER JOIN Rentals AS r ON r.copy_id = gc.copy_id
            WHERE gc.game_id = g.game_id
        ) > (
            SELECT AVG(per_game.rental_count)
            FROM (
                SELECT g2.game_id, COUNT(r2.rental_id) AS rental_count
                FROM Games AS g2
                LEFT JOIN Game_Copies AS gc2 ON gc2.game_id = g2.game_id
                LEFT JOIN Rentals AS r2 ON r2.copy_id = gc2.copy_id
                GROUP BY g2.game_id
            ) AS per_game
        )
        ORDER BY rental_count DESC, g.title
        """
    )


def popular_genres():
    return query_all(
        """
        SELECT ge.genre_name, COUNT(r.rental_id) AS rental_count
        FROM Genres AS ge
        LEFT JOIN Games AS g ON g.genre_id = ge.genre_id
        LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
        LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
        GROUP BY ge.genre_id, ge.genre_name
        ORDER BY rental_count DESC, ge.genre_name
        """
    )


def revenue_by_genre():
    return query_all(
        """
        SELECT ge.genre_name, COALESCE(SUM(r.rental_fee), 0) AS revenue
        FROM Genres AS ge
        LEFT JOIN Games AS g ON g.genre_id = ge.genre_id
        LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
        LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
        GROUP BY ge.genre_id, ge.genre_name
        ORDER BY revenue DESC, ge.genre_name
        """
    )


def monthly_trends():
    return query_all(
        """
        SELECT
            rental_month,
            number_of_rentals,
            total_recorded_rental_fees,
            average_rental_fee
        FROM v_monthly_rental_revenue
        ORDER BY rental_month
        """
    )


def repeat_customers():
    return query_all(
        """
        SELECT
            c.customer_id,
            c.full_name,
            c.email,
            COUNT(r.rental_id) AS rental_count,
            SUM(r.rental_fee) AS total_fees
        FROM Customers AS c
        INNER JOIN Rentals AS r ON r.customer_id = c.customer_id
        GROUP BY c.customer_id, c.full_name, c.email
        HAVING COUNT(r.rental_id) > 1
        ORDER BY rental_count DESC, c.full_name
        """
    )


def top_spending_customers():
    return query_all(
        """
        SELECT
            c.customer_id,
            c.full_name,
            c.email,
            COUNT(r.rental_id) AS rental_count,
            SUM(r.rental_fee) AS total_fees
        FROM Customers AS c
        INNER JOIN Rentals AS r ON r.customer_id = c.customer_id
        GROUP BY c.customer_id, c.full_name, c.email
        ORDER BY total_fees DESC, c.full_name
        LIMIT 8
        """
    )


def customers_above_average_spend():
    return query_all(
        """
        SELECT c.customer_id, c.full_name, SUM(r.rental_fee) AS total_spent
        FROM Customers AS c
        INNER JOIN Rentals AS r ON r.customer_id = c.customer_id
        GROUP BY c.customer_id, c.full_name
        HAVING SUM(r.rental_fee) > (
            SELECT AVG(customer_spend.total_spent)
            FROM (
                SELECT SUM(rental_fee) AS total_spent
                FROM Rentals
                GROUP BY customer_id
            ) AS customer_spend
        )
        ORDER BY total_spent DESC, c.full_name
        """
    )


def overdue_analysis():
    return query_all(
        """
        SELECT
            r.rental_id,
            c.customer_id,
            c.full_name,
            g.title,
            gc.copy_code,
            r.due_date,
            r.rental_fee,
            DATEDIFF(CURRENT_DATE, r.due_date) AS days_overdue
        FROM Rentals AS r
        INNER JOIN Customers AS c ON c.customer_id = r.customer_id
        INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        WHERE r.returned_at IS NULL
          AND r.due_date < CURRENT_DATE
        ORDER BY days_overdue DESC, r.rental_id
        """
    )


def inventory_utilisation():
    row = query_one(
        """
        SELECT
            COALESCE(SUM(CASE WHEN gc.operational_status = 'Active' THEN 1 ELSE 0 END), 0) AS active_copies,
            COALESCE(SUM(CASE WHEN gc.operational_status = 'Maintenance' THEN 1 ELSE 0 END), 0) AS maintenance_copies,
            COALESCE(SUM(CASE WHEN gc.operational_status = 'Retired' THEN 1 ELSE 0 END), 0) AS retired_copies,
            COALESCE(SUM(CASE
                WHEN gc.operational_status = 'Active' AND open_rental.copy_id IS NOT NULL THEN 1
                ELSE 0
            END), 0) AS currently_rented
        FROM Game_Copies AS gc
        LEFT JOIN (
            SELECT DISTINCT copy_id
            FROM Rentals
            WHERE returned_at IS NULL
        ) AS open_rental ON open_rental.copy_id = gc.copy_id
        """
    )
    active = _zero_int(row["active_copies"])
    rented = _zero_int(row["currently_rented"])
    return {
        "active_copies": active,
        "maintenance_copies": _zero_int(row["maintenance_copies"]),
        "retired_copies": _zero_int(row["retired_copies"]),
        "currently_rented": rented,
        "available": max(active - rented, 0),
        "utilisation_pct": _percent(rented, active),
    }


def games_never_rented():
    return query_all(
        """
        SELECT g.game_id, g.title, ge.genre_name, p.platform_name
        FROM Games AS g
        INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
        INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
        WHERE NOT EXISTS (
            SELECT 1
            FROM Game_Copies AS gc
            INNER JOIN Rentals AS r ON r.copy_id = gc.copy_id
            WHERE gc.game_id = g.game_id
        )
        ORDER BY g.title
        """
    )


def copies_never_rented():
    return query_all(
        """
        SELECT gc.copy_id, gc.copy_code, g.title, gc.condition_rating, gc.operational_status
        FROM Game_Copies AS gc
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
        WHERE r.rental_id IS NULL
        ORDER BY g.title, gc.copy_code
        """
    )


def highest_reuse_copies():
    return query_all(
        """
        SELECT copy_id, copy_code, game_title, total_rentals, completed_rentals
        FROM v_copy_reuse_summary
        WHERE total_rentals > 0
        ORDER BY total_rentals DESC, copy_code
        LIMIT 8
        """
    )


def reuse_stats():
    row = query_one(
        """
        SELECT
            (SELECT COUNT(*) FROM Game_Copies) AS total_copies,
            (
                SELECT COUNT(*)
                FROM (
                    SELECT copy_id
                    FROM Rentals
                    GROUP BY copy_id
                    HAVING COUNT(*) > 1
                ) AS reused
            ) AS copies_rented_more_than_once,
            (SELECT COUNT(*) FROM Rentals WHERE returned_at IS NOT NULL) AS completed_rentals
        """
    )
    total = _zero_int(row["total_copies"])
    reused = _zero_int(row["copies_rented_more_than_once"])
    return {
        "total_copies": total,
        "copies_rented_more_than_once": reused,
        "reuse_pct": _percent(reused, total),
        "completed_rentals": _zero_int(row["completed_rentals"]),
    }


def most_reused_games():
    return query_all(
        """
        SELECT g.title, COUNT(r.rental_id) AS times_rented
        FROM Games AS g
        INNER JOIN Game_Copies AS gc ON gc.game_id = g.game_id
        INNER JOIN Rentals AS r ON r.copy_id = gc.copy_id
        GROUP BY g.game_id, g.title
        HAVING COUNT(r.rental_id) > 1
        ORDER BY times_rented DESC, g.title
        LIMIT 5
        """
    )


def game_catalogue_summary():
    return query_all(
        """
        SELECT
            game_id,
            title,
            genre,
            platform,
            total_physical_copies,
            total_rental_count,
            total_recorded_rental_fees
        FROM v_game_rental_summary
        ORDER BY total_rental_count DESC, title
        """
    )


def rental_register_join(limit=12):
    """One row per rental, joined through all six business tables."""
    return query_all(
        """
        SELECT
            r.rental_id,
            c.full_name,
            c.customer_id,
            g.game_id,
            g.title,
            ge.genre_name,
            p.platform_name,
            gc.copy_code,
            r.rental_fee,
            r.rented_at
        FROM Rentals AS r
        INNER JOIN Customers AS c ON c.customer_id = r.customer_id
        INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
        INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
        ORDER BY r.rented_at DESC, r.rental_id DESC
        LIMIT %s
        """,
        (int(limit),),
    )


def copy_availability_join():
    """Every copy, with the customer who holds it when a rental is still open."""
    return query_all(
        """
        SELECT
            gc.copy_id,
            gc.copy_code,
            g.title,
            p.platform_name,
            gc.operational_status,
            c.full_name AS held_by,
            CASE
                WHEN gc.operational_status <> 'Active' THEN 'Unavailable'
                WHEN r.rental_id IS NULL THEN 'Available'
                ELSE 'Out on loan'
            END AS availability
        FROM Game_Copies AS gc
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
        LEFT JOIN Rentals AS r
            ON r.copy_id = gc.copy_id
           AND r.returned_at IS NULL
        LEFT JOIN Customers AS c ON c.customer_id = r.customer_id
        ORDER BY
            CASE
                WHEN gc.operational_status <> 'Active' THEN 2
                WHEN r.rental_id IS NULL THEN 0
                ELSE 1
            END,
            g.title,
            gc.copy_code
        """
    )


def platform_revenue():
    """Recorded fees by platform. Platforms with no rentals remain, at zero."""
    return query_all(
        """
        SELECT
            p.platform_name,
            COUNT(r.rental_id) AS rental_count,
            COALESCE(SUM(r.rental_fee), 0) AS recorded_fees
        FROM Platforms AS p
        LEFT JOIN Games AS g ON g.platform_id = p.platform_id
        LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
        LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
        GROUP BY p.platform_id, p.platform_name
        ORDER BY recorded_fees DESC, p.platform_name
        """
    )


def customer_genre_join():
    """Customers who have rented one genre at least twice."""
    return query_all(
        """
        SELECT
            c.customer_id,
            c.full_name,
            ge.genre_name,
            COUNT(r.rental_id) AS times_rented
        FROM Customers AS c
        INNER JOIN Rentals AS r ON r.customer_id = c.customer_id
        INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
        INNER JOIN Games AS g ON g.game_id = gc.game_id
        INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
        GROUP BY c.customer_id, c.full_name, ge.genre_id, ge.genre_name
        HAVING COUNT(r.rental_id) >= 2
        ORDER BY times_rented DESC, c.full_name, ge.genre_name
        LIMIT 12
        """
    )


def rental_snapshots(limit=8):
    return query_all(
        """
        SELECT snapshot_id, captured_at, active_rentals, overdue_rentals, recorded_fees, source_note
        FROM Rental_Snapshots
        ORDER BY captured_at DESC, snapshot_id DESC
        LIMIT %s
        """,
        (int(limit),),
    )


def record_snapshot(source_note):
    """Insert one snapshot using the same totals as ev_daily_rental_snapshot."""
    if source_note not in {"manual", "scheduler", "install"}:
        raise ValueError("Unknown snapshot source.")
    execute(
        """
        INSERT INTO Rental_Snapshots (active_rentals, overdue_rentals, recorded_fees, source_note)
        SELECT
            COALESCE(SUM(returned_at IS NULL), 0),
            COALESCE(SUM(returned_at IS NULL AND due_date < CURRENT_DATE), 0),
            COALESCE(SUM(rental_fee), 0),
            %s
        FROM Rentals
        """,
        (source_note,),
    )


def database_objects():
    """Trigger, procedure and event definitions stored in this database."""
    scheduler = query_one("SELECT @@event_scheduler AS scheduler")
    triggers = query_all(
        """
        SELECT
            TRIGGER_NAME AS object_name,
            CONCAT(ACTION_TIMING, ' ', EVENT_MANIPULATION) AS timing,
            EVENT_OBJECT_TABLE AS on_table
        FROM information_schema.TRIGGERS
        WHERE TRIGGER_SCHEMA = DATABASE()
        ORDER BY EVENT_OBJECT_TABLE, TRIGGER_NAME
        """
    )
    procedures = query_all(
        """
        SELECT ROUTINE_NAME AS object_name
        FROM information_schema.ROUTINES
        WHERE ROUTINE_SCHEMA = DATABASE()
          AND ROUTINE_TYPE = 'PROCEDURE'
        ORDER BY ROUTINE_NAME
        """
    )
    events = query_all(
        """
        SELECT
            EVENT_NAME AS object_name,
            STATUS AS status,
            CONCAT(INTERVAL_VALUE, ' ', INTERVAL_FIELD) AS cadence,
            EVENT_DEFINITION AS definition
        FROM information_schema.EVENTS
        WHERE EVENT_SCHEMA = DATABASE()
        ORDER BY EVENT_NAME
        """
    )
    return {
        "scheduler": scheduler["scheduler"] if scheduler else "OFF",
        "triggers": triggers,
        "procedures": procedures,
        "events": events,
    }


def load_analytics():
    stats = reuse_stats()
    utilisation = inventory_utilisation()
    data = {
        "summary": get_summary(),
        "fee_stats": fee_statistics(),
        "most_rented": most_rented_games(),
        "above_average_games": games_rented_above_average(),
        "genres": popular_genres(),
        "revenue_by_genre": revenue_by_genre(),
        "monthly": monthly_trends(),
        "repeat_customers": repeat_customers(),
        "top_spenders": top_spending_customers(),
        "above_average_spenders": customers_above_average_spend(),
        "overdue": overdue_analysis(),
        "utilisation": utilisation,
        "never_rented_games": games_never_rented(),
        "never_rented_copies": copies_never_rented(),
        "highest_reuse": highest_reuse_copies(),
        "reuse": stats,
        "reused_games": most_reused_games(),
        "catalogue": game_catalogue_summary(),
        "register": rental_register_join(),
        "availability": copy_availability_join(),
        "platforms": platform_revenue(),
        "genre_loyalty": customer_genre_join(),
        "snapshots": rental_snapshots(),
        "objects": database_objects(),
    }
    data["charts"] = _chart_payload(data)
    return data


def _pairs(rows, label_key, value_key, skip_zero=False):
    labels = []
    values = []
    for row in rows:
        value = float(row[value_key] or 0)
        if skip_zero and value == 0:
            continue
        labels.append(row[label_key])
        values.append(value)
    return {"labels": labels, "values": values}


def _chart_payload(data):
    monthly = data["monthly"]
    utilisation = data["utilisation"]
    return {
        "mostRented": _pairs(data["most_rented"], "title", "total_rental_count"),
        "genres": _pairs(data["genres"], "genre_name", "rental_count", skip_zero=True),
        "revenue": _pairs(data["revenue_by_genre"], "genre_name", "revenue", skip_zero=True),
        "monthly": {
            "labels": [row["rental_month"] for row in monthly],
            "fees": [float(row["total_recorded_rental_fees"] or 0) for row in monthly],
            "counts": [int(row["number_of_rentals"]) for row in monthly],
        },
        "spenders": _pairs(data["top_spenders"], "full_name", "total_fees"),
        "reuse": _pairs(data["highest_reuse"], "copy_code", "total_rentals"),
        "utilisation": {
            "labels": ["Currently rented", "Available"],
            "values": [utilisation["currently_rented"], utilisation["available"]],
        },
        "platforms": _pairs(data["platforms"], "platform_name", "recorded_fees", skip_zero=True),
    }
