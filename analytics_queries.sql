-- GameLoop analytics and SQL demonstrations for MySQL 8.4.
-- Run this in the gameloop database after sql/seed.sql.
-- Every statement is safe to run again. Changes in the transaction
-- demonstrations are rolled back.

-- ---------------------------------------------------------------------------
-- Basic SELECT, WHERE, ORDER BY and DISTINCT
-- ---------------------------------------------------------------------------

SELECT customer_id, full_name, email, phone
FROM Customers
WHERE phone IS NOT NULL
ORDER BY full_name;

SELECT DISTINCT condition_rating
FROM Game_Copies
ORDER BY condition_rating;

SELECT DISTINCT operational_status
FROM Game_Copies
ORDER BY operational_status;

-- ---------------------------------------------------------------------------
-- INSERT, UPDATE and DELETE
-- These three run inside transactions that roll back, so sample rows stay.
-- ---------------------------------------------------------------------------

START TRANSACTION;
INSERT INTO Customers (full_name, email, phone)
VALUES ('Delete Demo', 'delete.demo@example.com', '9000000099');
UPDATE Customers
SET phone = '9000000098'
WHERE email = 'delete.demo@example.com';
DELETE FROM Customers
WHERE email = 'delete.demo@example.com';
ROLLBACK;

START TRANSACTION;
UPDATE Customers
SET phone = '9000000000'
WHERE email = 'nisha.verma@example.com';
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Joins: INNER, LEFT and a six-table join
-- ---------------------------------------------------------------------------

SELECT c.full_name, g.title, ge.genre_name, p.platform_name, gc.copy_code, r.rental_fee
FROM Rentals AS r
INNER JOIN Customers AS c ON c.customer_id = r.customer_id
INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
INNER JOIN Games AS g ON g.game_id = gc.game_id
INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
ORDER BY r.rented_at DESC;

SELECT g.title, gc.copy_code
FROM Games AS g
LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
ORDER BY g.title, gc.copy_code;

SELECT gc.copy_code, g.title
FROM Game_Copies AS gc
LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
INNER JOIN Games AS g ON g.game_id = gc.game_id
WHERE r.rental_id IS NULL
ORDER BY g.title, gc.copy_code;

-- ---------------------------------------------------------------------------
-- Subqueries
-- Games rented more often than the average game, including games at zero.
-- The count for the current game is a correlated subquery.
-- ---------------------------------------------------------------------------

SELECT g.title,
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
ORDER BY rental_count DESC, g.title;

-- Customers whose recorded fees are above the average customer total.
-- The average is taken over customers who have at least one rental.

SELECT c.full_name, SUM(r.rental_fee) AS total_spent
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
ORDER BY total_spent DESC;

-- Games that have never been rented.

SELECT g.title, ge.genre_name, p.platform_name
FROM Games AS g
INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
WHERE NOT EXISTS (
    SELECT 1
    FROM Game_Copies AS gc
    INNER JOIN Rentals AS r ON r.copy_id = gc.copy_id
    WHERE gc.game_id = g.game_id
)
ORDER BY g.title;

-- ---------------------------------------------------------------------------
-- Aggregates, GROUP BY and HAVING
-- ---------------------------------------------------------------------------

SELECT
    COUNT(*) AS rental_count,
    SUM(rental_fee) AS total_fees,
    AVG(rental_fee) AS average_fee,
    MIN(rental_fee) AS lowest_fee,
    MAX(rental_fee) AS highest_fee
FROM Rentals;

SELECT ge.genre_name, COUNT(r.rental_id) AS rental_count
FROM Genres AS ge
LEFT JOIN Games AS g ON g.genre_id = ge.genre_id
LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
GROUP BY ge.genre_id, ge.genre_name
ORDER BY rental_count DESC, ge.genre_name;

SELECT ge.genre_name, COALESCE(SUM(r.rental_fee), 0) AS revenue
FROM Genres AS ge
LEFT JOIN Games AS g ON g.genre_id = ge.genre_id
LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
GROUP BY ge.genre_id, ge.genre_name
HAVING COALESCE(SUM(r.rental_fee), 0) > 0
ORDER BY revenue DESC;

SELECT c.full_name, COUNT(r.rental_id) AS rental_count
FROM Customers AS c
INNER JOIN Rentals AS r ON r.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
HAVING COUNT(r.rental_id) > 1
ORDER BY rental_count DESC, c.full_name;

SELECT
    COUNT(*) AS copies_rented_more_than_once,
    (SELECT COUNT(*) FROM Game_Copies) AS total_copies,
    ROUND(
        100 * COUNT(*) / NULLIF((SELECT COUNT(*) FROM Game_Copies), 0),
        1
    ) AS percentage_reused
FROM (
    SELECT copy_id
    FROM Rentals
    GROUP BY copy_id
    HAVING COUNT(*) > 1
) AS reused_copies;

-- ---------------------------------------------------------------------------
-- NULL handling and date calculations
-- ---------------------------------------------------------------------------

SELECT
    r.rental_id,
    CASE WHEN r.returned_at IS NULL THEN 'Still out' ELSE 'Returned' END AS return_state,
    IFNULL(c.phone, 'No phone on file') AS phone_display,
    COALESCE(r.returned_at, NOW()) AS reference_time,
    DATEDIFF(IFNULL(r.returned_at, NOW()), r.rented_at) AS days_out
FROM Rentals AS r
INNER JOIN Customers AS c ON c.customer_id = r.customer_id
ORDER BY r.rental_id;

SELECT
    DATE_FORMAT(rented_at, '%Y-%m') AS rental_month,
    YEAR(rented_at) AS rental_year,
    MONTH(rented_at) AS rental_month_number,
    COUNT(*) AS rentals,
    SUM(rental_fee) AS fees
FROM Rentals
GROUP BY DATE_FORMAT(rented_at, '%Y-%m'), YEAR(rented_at), MONTH(rented_at)
ORDER BY rental_month;

SELECT
    r.rental_id,
    c.full_name,
    g.title,
    gc.copy_code,
    r.due_date,
    DATEDIFF(CURRENT_DATE, r.due_date) AS days_overdue
FROM Rentals AS r
INNER JOIN Customers AS c ON c.customer_id = r.customer_id
INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
INNER JOIN Games AS g ON g.game_id = gc.game_id
WHERE r.returned_at IS NULL
  AND r.due_date < CURRENT_DATE
ORDER BY days_overdue DESC;

-- ---------------------------------------------------------------------------
-- Views
-- ---------------------------------------------------------------------------

SELECT title, genre, platform, total_physical_copies, total_rental_count, total_recorded_rental_fees
FROM v_game_rental_summary
ORDER BY total_rental_count DESC, title;

SELECT copy_code, game_title, total_rentals, completed_rentals
FROM v_copy_reuse_summary
ORDER BY total_rentals DESC, copy_code;

SELECT rental_month, number_of_rentals, total_recorded_rental_fees, average_rental_fee
FROM v_monthly_rental_revenue
ORDER BY rental_month;

-- ---------------------------------------------------------------------------
-- Transactions and row locks
-- The lock is released by ROLLBACK. Nothing is changed.
-- ---------------------------------------------------------------------------

START TRANSACTION;
SELECT copy_id, copy_code, operational_status
FROM Game_Copies
WHERE copy_code = 'CP-NR-01'
FOR UPDATE;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Constraints and indexes currently registered
-- ---------------------------------------------------------------------------

SELECT TABLE_NAME, CONSTRAINT_NAME, CONSTRAINT_TYPE
FROM information_schema.TABLE_CONSTRAINTS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('Customers', 'Genres', 'Platforms', 'Games', 'Game_Copies', 'Rentals')
ORDER BY TABLE_NAME, CONSTRAINT_TYPE, CONSTRAINT_NAME;

SELECT INDEX_NAME, NON_UNIQUE, COLUMN_NAME
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = 'Rentals'
ORDER BY INDEX_NAME, SEQ_IN_INDEX;

EXPLAIN SELECT rental_id
FROM Rentals
WHERE returned_at IS NULL
  AND due_date < CURRENT_DATE;

-- ---------------------------------------------------------------------------
-- Join across all six business tables
-- One row per rental: who borrowed which copy of which game, and its genre
-- and platform. INNER JOIN drops nothing here because every foreign key is
-- required.
-- ---------------------------------------------------------------------------

SELECT
    r.rental_id,
    c.full_name,
    g.title,
    ge.genre_name,
    p.platform_name,
    gc.copy_code,
    r.rental_fee
FROM Rentals AS r
INNER JOIN Customers AS c ON c.customer_id = r.customer_id
INNER JOIN Game_Copies AS gc ON gc.copy_id = r.copy_id
INNER JOIN Games AS g ON g.game_id = gc.game_id
INNER JOIN Genres AS ge ON ge.genre_id = g.genre_id
INNER JOIN Platforms AS p ON p.platform_id = g.platform_id
ORDER BY r.rented_at DESC, r.rental_id DESC;

-- ---------------------------------------------------------------------------
-- Left join: every copy, plus the customer who currently holds it
-- Copies with no open rental keep a NULL customer. That NULL is availability.
-- ---------------------------------------------------------------------------

SELECT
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
ORDER BY g.title, gc.copy_code;

-- ---------------------------------------------------------------------------
-- Join plus GROUP BY: fees recorded for each platform
-- Platforms with no rentals stay in the list because the joins are LEFT JOINs.
-- COUNT(r.rental_id) ignores the NULL rental produced for an unused platform.
-- ---------------------------------------------------------------------------

SELECT
    p.platform_name,
    COUNT(r.rental_id) AS rental_count,
    COALESCE(SUM(r.rental_fee), 0) AS recorded_fees
FROM Platforms AS p
LEFT JOIN Games AS g ON g.platform_id = p.platform_id
LEFT JOIN Game_Copies AS gc ON gc.game_id = g.game_id
LEFT JOIN Rentals AS r ON r.copy_id = gc.copy_id
GROUP BY p.platform_id, p.platform_name
ORDER BY recorded_fees DESC, p.platform_name;

-- ---------------------------------------------------------------------------
-- Join plus HAVING: customers who rented the same genre more than once
-- ---------------------------------------------------------------------------

SELECT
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
ORDER BY times_rented DESC, c.full_name, ge.genre_name;

-- ---------------------------------------------------------------------------
-- Scheduled snapshots written by ev_daily_rental_snapshot
-- ---------------------------------------------------------------------------

SELECT
    snapshot_id,
    captured_at,
    active_rentals,
    overdue_rentals,
    recorded_fees,
    source_note
FROM Rental_Snapshots
ORDER BY captured_at DESC, snapshot_id DESC;
