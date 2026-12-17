-- GameLoop triggers, one stored procedure, and one scheduled event.
-- Safe to run again: each object is dropped and then created.
-- Semicolons inside BEGIN ... END belong to that one statement.

DROP TRIGGER IF EXISTS trg_customers_before_insert;
DROP TRIGGER IF EXISTS trg_customers_before_update;
DROP TRIGGER IF EXISTS trg_rentals_before_insert;
DROP TRIGGER IF EXISTS trg_rentals_before_update;
DROP PROCEDURE IF EXISTS sp_validate_customer;
DROP PROCEDURE IF EXISTS sp_require_active_copy;
DROP EVENT IF EXISTS ev_daily_rental_snapshot;

-- Reject a customer row whose name, email or phone is not usable.
-- The website form checks this too. The procedure still runs for any
-- INSERT or UPDATE, including one typed directly in MySQL.
CREATE PROCEDURE sp_validate_customer(
    IN p_name VARCHAR(100),
    IN p_email VARCHAR(150),
    IN p_phone VARCHAR(20)
)
BEGIN
    IF CHAR_LENGTH(TRIM(IFNULL(p_name, ''))) < 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A customer name needs at least 2 characters.';
    END IF;
    IF IFNULL(p_email, '') NOT LIKE '%_@_%._%' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Enter an email address with a name, @ sign, and domain.';
    END IF;
    IF p_phone IS NOT NULL AND TRIM(p_phone) <> ''
       AND (p_phone REGEXP '[A-Za-z]' OR p_phone NOT REGEXP '[0-9]') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'A phone number must contain digits and cannot contain letters.';
    END IF;
END;

CREATE TRIGGER trg_customers_before_insert
BEFORE INSERT ON Customers
FOR EACH ROW
BEGIN
    CALL sp_validate_customer(NEW.full_name, NEW.email, NEW.phone);
END;

CREATE TRIGGER trg_customers_before_update
BEFORE UPDATE ON Customers
FOR EACH ROW
BEGIN
    CALL sp_validate_customer(NEW.full_name, NEW.email, NEW.phone);
END;

-- An open rental may use only an Active copy. A returned rental of a copy
-- that was later marked Maintenance or Retired is still allowed, because
-- that row is history. NEW.returned_at IS NULL means the rental is open.
CREATE PROCEDURE sp_require_active_copy(
    IN p_copy_id INT,
    IN p_returned_at DATETIME
)
BEGIN
    DECLARE copy_status VARCHAR(20);
    IF p_returned_at IS NULL THEN
        SELECT operational_status INTO copy_status
        FROM Game_Copies
        WHERE copy_id = p_copy_id;
        IF copy_status IS NULL THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'That physical copy does not exist.';
        END IF;
        IF copy_status <> 'Active' THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Only an Active copy can be rented. Maintenance and Retired copies are blocked.';
        END IF;
    END IF;
END;

CREATE TRIGGER trg_rentals_before_insert
BEFORE INSERT ON Rentals
FOR EACH ROW
BEGIN
    CALL sp_require_active_copy(NEW.copy_id, NEW.returned_at);
END;

CREATE TRIGGER trg_rentals_before_update
BEFORE UPDATE ON Rentals
FOR EACH ROW
BEGIN
    CALL sp_require_active_copy(NEW.copy_id, NEW.returned_at);
END;

-- Once a day, store the live totals. The analytics page reads Rental_Snapshots.
-- It does not use this table to decide who is overdue.
CREATE EVENT ev_daily_rental_snapshot
ON SCHEDULE EVERY 1 DAY
STARTS CURRENT_TIMESTAMP + INTERVAL 1 DAY
ON COMPLETION PRESERVE
ENABLE
COMMENT 'Daily totals of active rentals, overdue rentals and recorded fees'
DO
    INSERT INTO Rental_Snapshots (active_rentals, overdue_rentals, recorded_fees, source_note)
    SELECT
        COALESCE(SUM(returned_at IS NULL), 0),
        COALESCE(SUM(returned_at IS NULL AND due_date < CURRENT_DATE), 0),
        COALESCE(SUM(rental_fee), 0),
        'scheduler'
    FROM Rentals;

INSERT INTO Rental_Snapshots (active_rentals, overdue_rentals, recorded_fees, source_note)
SELECT
    COALESCE(SUM(returned_at IS NULL), 0),
    COALESCE(SUM(returned_at IS NULL AND due_date < CURRENT_DATE), 0),
    COALESCE(SUM(rental_fee), 0),
    'install'
FROM Rentals
WHERE NOT EXISTS (SELECT 1 FROM Rental_Snapshots);
