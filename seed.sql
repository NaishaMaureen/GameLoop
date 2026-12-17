-- Fictional sample data for GameLoop.
-- Safe to run more than once. Customers, games and copies are matched on
-- natural keys. The rental batch is inserted once, then recorded in Seed_Log.
-- Dates are relative to the current date so overdue and active rows stay meaningful.

START TRANSACTION;

INSERT IGNORE INTO Genres (genre_name) VALUES
    ('Action'),
    ('Adventure'),
    ('Horror'),
    ('Puzzle'),
    ('RPG'),
    ('Racing'),
    ('Sports'),
    ('Strategy');

INSERT IGNORE INTO Platforms (platform_name) VALUES
    ('Nintendo Switch'),
    ('PC'),
    ('PlayStation 4'),
    ('PlayStation 5'),
    ('Xbox Series X');

INSERT IGNORE INTO Customers (full_name, email, phone) VALUES
    ('Aisha Khan', 'aisha.khan@example.com', '9876501001'),
    ('Rohan Mehta', 'rohan.mehta@example.com', '9876501002'),
    ('Sara Dsouza', 'sara.dsouza@example.com', '9876501003'),
    ('Kabir Shah', 'kabir.shah@example.com', '9876501004'),
    ('Meera Iyer', 'meera.iyer@example.com', '9876501005'),
    ('Arjun Nair', 'arjun.nair@example.com', NULL),
    ('Leah Fernandes', 'leah.fernandes@example.com', '9876501007'),
    ('Vikram Rao', 'vikram.rao@example.com', '9876501008'),
    ('Tara Bose', 'tara.bose@example.com', '9876501009'),
    ('Neil Kapoor', 'neil.kapoor@example.com', '9876501010'),
    ('Zara Qureshi', 'zara.qureshi@example.com', '9876501011'),
    ('Nisha Verma', 'nisha.verma@example.com', '9876501012');

INSERT INTO Games (title, release_year, genre_id, platform_id)
SELECT src.title, src.release_year, ge.genre_id, p.platform_id
FROM (
    SELECT 'Neon Racer' AS title, 2023 AS release_year, 'Racing' AS genre_name, 'PlayStation 5' AS platform_name
    UNION ALL SELECT 'Shadow Keep', 2022, 'RPG', 'PlayStation 5'
    UNION ALL SELECT 'Pixel Farm', 2021, 'Adventure', 'Nintendo Switch'
    UNION ALL SELECT 'Goal Strike', 2024, 'Sports', 'Xbox Series X'
    UNION ALL SELECT 'Circuit Dawn', 2020, 'Racing', 'PC'
    UNION ALL SELECT 'Luna Puzzle', 2019, 'Puzzle', 'Nintendo Switch'
    UNION ALL SELECT 'Iron Protocol', 2024, 'Action', 'PlayStation 5'
    UNION ALL SELECT 'Harbor Tactics', 2018, 'Strategy', 'PC'
    UNION ALL SELECT 'Echo Manor', 2022, 'Horror', 'PlayStation 4'
    UNION ALL SELECT 'Sky Caravan', 2023, 'Adventure', 'Xbox Series X'
    UNION ALL SELECT 'Quiet Orbit', 2025, 'Strategy', 'PC'
) AS src
INNER JOIN Genres AS ge ON ge.genre_name = src.genre_name
INNER JOIN Platforms AS p ON p.platform_name = src.platform_name
WHERE NOT EXISTS (
    SELECT 1
    FROM (SELECT title, platform_id FROM Games) AS existing
    WHERE existing.title = src.title
      AND existing.platform_id = p.platform_id
);

INSERT INTO Games (title, release_year, genre_id, platform_id)
SELECT 'Lost Cartridge', NULL, ge.genre_id, p.platform_id
FROM Genres AS ge
INNER JOIN Platforms AS p ON p.platform_name = 'PlayStation 4'
WHERE ge.genre_name = 'Adventure'
  AND NOT EXISTS (
      SELECT 1
      FROM (SELECT title, platform_id FROM Games) AS existing
      WHERE existing.title = 'Lost Cartridge'
        AND existing.platform_id = p.platform_id
  );

INSERT IGNORE INTO Game_Copies (game_id, copy_code, condition_rating, operational_status)
SELECT g.game_id, src.copy_code, src.condition_rating, src.operational_status
FROM (
    SELECT 'Neon Racer' AS title, 'PlayStation 5' AS platform_name, 'CP-NR-01' AS copy_code, 'Excellent' AS condition_rating, 'Active' AS operational_status
    UNION ALL SELECT 'Neon Racer', 'PlayStation 5', 'CP-NR-02', 'Good', 'Active'
    UNION ALL SELECT 'Shadow Keep', 'PlayStation 5', 'CP-SK-01', 'Excellent', 'Active'
    UNION ALL SELECT 'Shadow Keep', 'PlayStation 5', 'CP-SK-02', 'Fair', 'Maintenance'
    UNION ALL SELECT 'Pixel Farm', 'Nintendo Switch', 'CP-PF-01', 'Good', 'Active'
    UNION ALL SELECT 'Pixel Farm', 'Nintendo Switch', 'CP-PF-02', 'Excellent', 'Active'
    UNION ALL SELECT 'Goal Strike', 'Xbox Series X', 'CP-GS-01', 'Excellent', 'Active'
    UNION ALL SELECT 'Circuit Dawn', 'PC', 'CP-CD-01', 'Good', 'Active'
    UNION ALL SELECT 'Circuit Dawn', 'PC', 'CP-CD-02', 'Poor', 'Retired'
    UNION ALL SELECT 'Luna Puzzle', 'Nintendo Switch', 'CP-LP-01', 'Excellent', 'Active'
    UNION ALL SELECT 'Iron Protocol', 'PlayStation 5', 'CP-IP-01', 'Excellent', 'Active'
    UNION ALL SELECT 'Iron Protocol', 'PlayStation 5', 'CP-IP-02', 'Good', 'Active'
    UNION ALL SELECT 'Harbor Tactics', 'PC', 'CP-HT-01', 'Good', 'Active'
    UNION ALL SELECT 'Harbor Tactics', 'PC', 'CP-HT-02', 'Fair', 'Active'
    UNION ALL SELECT 'Echo Manor', 'PlayStation 4', 'CP-EM-01', 'Good', 'Active'
    UNION ALL SELECT 'Echo Manor', 'PlayStation 4', 'CP-EM-02', 'Excellent', 'Active'
    UNION ALL SELECT 'Sky Caravan', 'Xbox Series X', 'CP-SC-01', 'Good', 'Active'
    UNION ALL SELECT 'Quiet Orbit', 'PC', 'CP-QO-01', 'Excellent', 'Active'
    UNION ALL SELECT 'Lost Cartridge', 'PlayStation 4', 'CP-LC-01', 'Good', 'Active'
) AS src
INNER JOIN Platforms AS p ON p.platform_name = src.platform_name
INNER JOIN Games AS g ON g.title = src.title AND g.platform_id = p.platform_id;

SET @load_rentals := (
    SELECT IF(COUNT(*) = 0, 1, 0)
    FROM Seed_Log
    WHERE seed_key = 'sample-rentals-v1'
);

INSERT INTO Rentals (customer_id, copy_id, rented_at, due_date, returned_at, rental_fee)
SELECT c.customer_id, gc.copy_id, src.rented_at, src.due_date, src.returned_at, src.rental_fee
FROM (
    SELECT 'aisha.khan@example.com' AS email, 'CP-NR-01' AS copy_code, DATE_SUB(NOW(), INTERVAL 90 DAY) AS rented_at, DATE_SUB(CURRENT_DATE, INTERVAL 83 DAY) AS due_date, DATE_SUB(NOW(), INTERVAL 82 DAY) AS returned_at, 149.00 AS rental_fee
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-NR-01', DATE_SUB(NOW(), INTERVAL 60 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 53 DAY), DATE_SUB(NOW(), INTERVAL 52 DAY), 149.00
    UNION ALL SELECT 'rohan.mehta@example.com', 'CP-NR-01', DATE_SUB(NOW(), INTERVAL 20 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 13 DAY), DATE_SUB(NOW(), INTERVAL 12 DAY), 129.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-NR-02', DATE_SUB(NOW(), INTERVAL 55 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 48 DAY), DATE_SUB(NOW(), INTERVAL 47 DAY), 149.00
    UNION ALL SELECT 'sara.dsouza@example.com', 'CP-NR-02', DATE_SUB(NOW(), INTERVAL 25 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 18 DAY), DATE_SUB(NOW(), INTERVAL 17 DAY), 149.00
    UNION ALL SELECT 'rohan.mehta@example.com', 'CP-SK-01', DATE_SUB(NOW(), INTERVAL 70 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 63 DAY), DATE_SUB(NOW(), INTERVAL 61 DAY), 199.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-SK-01', DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 23 DAY), DATE_SUB(NOW(), INTERVAL 22 DAY), 199.00
    UNION ALL SELECT 'kabir.shah@example.com', 'CP-SK-02', DATE_SUB(NOW(), INTERVAL 45 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 38 DAY), DATE_SUB(NOW(), INTERVAL 36 DAY), 99.00
    UNION ALL SELECT 'meera.iyer@example.com', 'CP-PF-01', DATE_SUB(NOW(), INTERVAL 35 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 28 DAY), DATE_SUB(NOW(), INTERVAL 27 DAY), 99.00
    UNION ALL SELECT 'sara.dsouza@example.com', 'CP-PF-01', DATE_SUB(NOW(), INTERVAL 15 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 8 DAY), DATE_SUB(NOW(), INTERVAL 7 DAY), 99.00
    UNION ALL SELECT 'rohan.mehta@example.com', 'CP-GS-01', DATE_SUB(NOW(), INTERVAL 50 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 43 DAY), DATE_SUB(NOW(), INTERVAL 42 DAY), 179.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-GS-01', DATE_SUB(NOW(), INTERVAL 22 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 15 DAY), DATE_SUB(NOW(), INTERVAL 14 DAY), 179.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-CD-01', DATE_SUB(NOW(), INTERVAL 100 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 93 DAY), DATE_SUB(NOW(), INTERVAL 92 DAY), 129.00
    UNION ALL SELECT 'kabir.shah@example.com', 'CP-CD-01', DATE_SUB(NOW(), INTERVAL 33 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 26 DAY), DATE_SUB(NOW(), INTERVAL 25 DAY), 129.00
    UNION ALL SELECT 'rohan.mehta@example.com', 'CP-CD-01', DATE_SUB(NOW(), INTERVAL 12 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 5 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY), 119.00
    UNION ALL SELECT 'neil.kapoor@example.com', 'CP-CD-02', DATE_SUB(NOW(), INTERVAL 80 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 73 DAY), DATE_SUB(NOW(), INTERVAL 71 DAY), 79.00
    UNION ALL SELECT 'tara.bose@example.com', 'CP-LP-01', DATE_SUB(NOW(), INTERVAL 28 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 21 DAY), DATE_SUB(NOW(), INTERVAL 20 DAY), 89.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-LP-01', DATE_SUB(NOW(), INTERVAL 10 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 3 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 89.00
    UNION ALL SELECT 'vikram.rao@example.com', 'CP-IP-01', DATE_SUB(NOW(), INTERVAL 48 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 41 DAY), DATE_SUB(NOW(), INTERVAL 40 DAY), 199.00
    UNION ALL SELECT 'leah.fernandes@example.com', 'CP-IP-02', DATE_SUB(NOW(), INTERVAL 18 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 11 DAY), DATE_SUB(NOW(), INTERVAL 10 DAY), 179.00
    UNION ALL SELECT 'rohan.mehta@example.com', 'CP-HT-02', DATE_SUB(NOW(), INTERVAL 42 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 35 DAY), DATE_SUB(NOW(), INTERVAL 34 DAY), 109.00
    UNION ALL SELECT 'rohan.mehta@example.com', 'CP-HT-02', DATE_SUB(NOW(), INTERVAL 16 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 9 DAY), DATE_SUB(NOW(), INTERVAL 8 DAY), 109.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-EM-01', DATE_SUB(NOW(), INTERVAL 38 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 31 DAY), DATE_SUB(NOW(), INTERVAL 30 DAY), 159.00
    UNION ALL SELECT 'kabir.shah@example.com', 'CP-EM-01', DATE_SUB(NOW(), INTERVAL 14 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 7 DAY), DATE_SUB(NOW(), INTERVAL 6 DAY), 159.00
    UNION ALL SELECT 'zara.qureshi@example.com', 'CP-EM-02', DATE_SUB(NOW(), INTERVAL 26 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 19 DAY), DATE_SUB(NOW(), INTERVAL 18 DAY), 149.00
    UNION ALL SELECT 'aisha.khan@example.com', 'CP-SC-01', DATE_SUB(NOW(), INTERVAL 58 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 51 DAY), DATE_SUB(NOW(), INTERVAL 49 DAY), 139.00
    UNION ALL SELECT 'meera.iyer@example.com', 'CP-SC-01', DATE_SUB(NOW(), INTERVAL 24 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 17 DAY), DATE_SUB(NOW(), INTERVAL 16 DAY), 139.00
    UNION ALL SELECT 'sara.dsouza@example.com', 'CP-SC-01', DATE_SUB(NOW(), INTERVAL 9 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY), 139.00
    UNION ALL SELECT 'leah.fernandes@example.com', 'CP-NR-02', DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 5 DAY), CAST(NULL AS DATETIME), 149.00
    UNION ALL SELECT 'vikram.rao@example.com', 'CP-GS-01', DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 6 DAY), CAST(NULL AS DATETIME), 179.00
    UNION ALL SELECT 'tara.bose@example.com', 'CP-EM-01', DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_ADD(CURRENT_DATE, INTERVAL 4 DAY), CAST(NULL AS DATETIME), 159.00
    UNION ALL SELECT 'neil.kapoor@example.com', 'CP-SK-01', DATE_SUB(NOW(), INTERVAL 14 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 3 DAY), CAST(NULL AS DATETIME), 199.00
    UNION ALL SELECT 'zara.qureshi@example.com', 'CP-IP-01', DATE_SUB(NOW(), INTERVAL 11 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 2 DAY), CAST(NULL AS DATETIME), 199.00
    UNION ALL SELECT 'arjun.nair@example.com', 'CP-LC-01', DATE_SUB(NOW(), INTERVAL 21 DAY), DATE_SUB(CURRENT_DATE, INTERVAL 14 DAY), DATE_SUB(NOW(), INTERVAL 13 DAY), 69.00
) AS src
INNER JOIN Customers AS c ON c.email = src.email
INNER JOIN Game_Copies AS gc ON gc.copy_code = src.copy_code
WHERE @load_rentals = 1;

INSERT INTO Seed_Log (seed_key)
SELECT 'sample-rentals-v1'
WHERE @load_rentals = 1;

COMMIT;
