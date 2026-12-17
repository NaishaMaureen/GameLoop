-- GameLoop relational schema for MySQL 8.4 (also valid on MySQL 8.0.16+).
-- Engine: InnoDB. Safe to run again: existing tables are left in place.
--
-- Six business tables: Customers, Genres, Platforms, Games, Game_Copies, Rentals.
-- Administrators and Seed_Log are operational tables. They are not part of the
-- rental ER model. Administrators stores the staff login. Seed_Log remembers
-- which sample batch has already been inserted.

CREATE TABLE IF NOT EXISTS Customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    phone VARCHAR(20) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_customers_email (email),
    KEY idx_customers_name (full_name),
    CONSTRAINT chk_customers_email CHECK (email LIKE '%_@_%._%'),
    CONSTRAINT chk_customers_name CHECK (CHAR_LENGTH(TRIM(full_name)) >= 2)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Genres (
    genre_id INT AUTO_INCREMENT PRIMARY KEY,
    genre_name VARCHAR(60) NOT NULL,
    UNIQUE KEY uq_genres_name (genre_name),
    CONSTRAINT chk_genres_name CHECK (CHAR_LENGTH(TRIM(genre_name)) >= 2)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Platforms (
    platform_id INT AUTO_INCREMENT PRIMARY KEY,
    platform_name VARCHAR(60) NOT NULL,
    UNIQUE KEY uq_platforms_name (platform_name),
    CONSTRAINT chk_platforms_name CHECK (CHAR_LENGTH(TRIM(platform_name)) >= 2)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Games (
    game_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    release_year YEAR NULL,
    genre_id INT NOT NULL,
    platform_id INT NOT NULL,
    KEY idx_games_genre (genre_id),
    KEY idx_games_platform (platform_id),
    KEY idx_games_title (title),
    CONSTRAINT chk_games_title CHECK (CHAR_LENGTH(TRIM(title)) >= 2),
    CONSTRAINT chk_games_year CHECK (
        release_year IS NULL OR (release_year BETWEEN 1970 AND 2100)
    ),
    CONSTRAINT fk_games_genre
        FOREIGN KEY (genre_id) REFERENCES Genres (genre_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_games_platform
        FOREIGN KEY (platform_id) REFERENCES Platforms (platform_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Game_Copies (
    copy_id INT AUTO_INCREMENT PRIMARY KEY,
    game_id INT NOT NULL,
    copy_code VARCHAR(50) NOT NULL,
    condition_rating ENUM('Excellent', 'Good', 'Fair', 'Poor') NOT NULL,
    operational_status ENUM('Active', 'Maintenance', 'Retired') NOT NULL DEFAULT 'Active',
    UNIQUE KEY uq_copies_code (copy_code),
    KEY idx_copies_game (game_id),
    KEY idx_copies_status (operational_status),
    CONSTRAINT chk_copies_code CHECK (CHAR_LENGTH(TRIM(copy_code)) >= 3),
    CONSTRAINT fk_copies_game
        FOREIGN KEY (game_id) REFERENCES Games (game_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;

-- active_copy_id is a stored generated column used only to enforce
-- "one active rental per physical copy". MySQL unique indexes allow many
-- NULLs, so finished rentals (returned_at IS NOT NULL) do not collide.
-- Availability, overdue status and rental duration are NOT stored.
CREATE TABLE IF NOT EXISTS Rentals (
    rental_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    copy_id INT NOT NULL,
    rented_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date DATE NOT NULL,
    returned_at DATETIME NULL,
    rental_fee DECIMAL(8, 2) NOT NULL,
    active_copy_id INT GENERATED ALWAYS AS (
        CASE
            WHEN returned_at IS NULL THEN copy_id
            ELSE NULL
        END
    ) STORED,
    UNIQUE KEY uq_rentals_active_copy (active_copy_id),
    KEY idx_rentals_customer (customer_id),
    KEY idx_rentals_copy (copy_id),
    KEY idx_rentals_rented_at (rented_at),
    KEY idx_rentals_open_due (returned_at, due_date),
    CONSTRAINT chk_rentals_fee CHECK (rental_fee > 0),
    CONSTRAINT chk_rentals_due CHECK (due_date >= DATE(rented_at)),
    CONSTRAINT chk_rentals_return CHECK (returned_at IS NULL OR returned_at >= rented_at),
    CONSTRAINT fk_rentals_customer
        FOREIGN KEY (customer_id) REFERENCES Customers (customer_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_rentals_copy
        FOREIGN KEY (copy_id) REFERENCES Game_Copies (copy_id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Administrators (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL,
    password_hash VARCHAR(512) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_administrators_username (username),
    CONSTRAINT chk_administrators_username CHECK (CHAR_LENGTH(username) >= 3)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Seed_Log (
    seed_key VARCHAR(100) PRIMARY KEY,
    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- Written by the scheduled event ev_daily_rental_snapshot and by the
-- "Record snapshot" button. These rows are a history of totals. They are
-- not the source of the live overdue or availability figures.
CREATE TABLE IF NOT EXISTS Rental_Snapshots (
    snapshot_id INT AUTO_INCREMENT PRIMARY KEY,
    captured_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active_rentals INT NOT NULL,
    overdue_rentals INT NOT NULL,
    recorded_fees DECIMAL(12, 2) NOT NULL,
    source_note VARCHAR(20) NOT NULL,
    CONSTRAINT chk_snapshots_source CHECK (source_note IN ('scheduler', 'manual', 'install')),
    CONSTRAINT chk_snapshots_counts CHECK (
        active_rentals >= 0 AND overdue_rentals >= 0 AND recorded_fees >= 0
    )
) ENGINE=InnoDB;

-- Lookup rows the catalogue needs before any sample rentals are loaded.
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
