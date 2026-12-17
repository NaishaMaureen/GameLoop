-- GameLoop analytical views.
-- CREATE OR REPLACE keeps this file safe to run more than once.
-- Counts and fees are aggregated before they are joined so a game with
-- many copies cannot multiply another game's rental total.

CREATE OR REPLACE VIEW v_game_rental_summary AS
SELECT
    g.game_id,
    g.title,
    ge.genre_name AS genre,
    p.platform_name AS platform,
    COALESCE(copy_totals.total_physical_copies, 0) AS total_physical_copies,
    COALESCE(rental_totals.total_rental_count, 0) AS total_rental_count,
    COALESCE(rental_totals.total_recorded_rental_fees, 0) AS total_recorded_rental_fees
FROM Games AS g
INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
LEFT JOIN (
    SELECT game_id, COUNT(*) AS total_physical_copies
    FROM Game_Copies
    GROUP BY game_id
) AS copy_totals ON copy_totals.game_id = g.game_id
LEFT JOIN (
    SELECT
        gc.game_id,
        COUNT(r.rental_id) AS total_rental_count,
        COALESCE(SUM(r.rental_fee), 0) AS total_recorded_rental_fees
    FROM Game_Copies AS gc
    LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
    GROUP BY gc.game_id
) AS rental_totals ON rental_totals.game_id = g.game_id;

CREATE OR REPLACE VIEW v_copy_reuse_summary AS
SELECT
    gc.copy_id,
    gc.copy_code,
    g.title AS game_title,
    COUNT(r.rental_id) AS total_rentals,
    COALESCE(SUM(CASE WHEN r.returned_at IS NOT NULL THEN 1 ELSE 0 END), 0) AS completed_rentals
FROM Game_Copies AS gc
INNER JOIN Games AS g ON g.game_id = gc.game_id
LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
GROUP BY gc.copy_id, gc.copy_code, g.title;

CREATE OR REPLACE VIEW v_monthly_rental_revenue AS
SELECT
    DATE_FORMAT(rented_at, '%Y-%m') AS rental_month,
    COUNT(*) AS number_of_rentals,
    SUM(rental_fee) AS total_recorded_rental_fees,
    AVG(rental_fee) AS average_rental_fee
FROM Rentals
GROUP BY DATE_FORMAT(rented_at, '%Y-%m');
