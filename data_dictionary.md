# Data dictionary

Types below are MySQL types. "No" in the Null column means the column cannot be NULL. Every business table uses the InnoDB engine.

`Administrators` and `Seed_Log` are operational. They are not part of the six-entity rental model.

## Customers

A person who can borrow games. There is no public customer login.

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| customer_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| full_name | VARCHAR(100) | No | Index | Customer name. At least two characters after trimming. |
| email | VARCHAR(150) | No | Unique | Contact email. Checked for a basic `local@domain.tld` shape. |
| phone | VARCHAR(20) | Yes |  | Optional phone. NULL when the shop does not have one. |
| created_at | TIMESTAMP | No |  | When the row was inserted. Not updated later. |

## Genres

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| genre_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| genre_name | VARCHAR(60) | No | Unique | Genre label, for example RPG or Racing. |

## Platforms

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| platform_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| platform_name | VARCHAR(60) | No | Unique | Console or PC name. |

## Games

One catalogue title on one platform. The same name on two platforms is two rows.

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| game_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| title | VARCHAR(150) | No | Index | Game title. |
| release_year | YEAR | Yes |  | Year of release, or NULL when it is unknown. Limited to 1970–2100 when present. |
| genre_id | INT | No | Foreign key, index | References `Genres.genre_id`. Delete and update are RESTRICT. |
| platform_id | INT | No | Foreign key, index | References `Platforms.platform_id`. Delete and update are RESTRICT. |

## Game_Copies

One physical disc or cartridge.

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| copy_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| game_id | INT | No | Foreign key, index | The catalogue title this object is a copy of. |
| copy_code | VARCHAR(50) | No | Unique | Label printed or stuck on the copy, such as `CP-NR-01`. |
| condition_rating | ENUM | No |  | Excellent, Good, Fair or Poor. |
| operational_status | ENUM | No | Index | Active, Maintenance or Retired. Default Active. Only Active copies may be rented. |

Availability is not a column. See the analytics notes.

## Rentals

One lending of one copy to one customer.

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| rental_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| customer_id | INT | No | Foreign key, index | References `Customers.customer_id`. |
| copy_id | INT | No | Foreign key, index | References `Game_Copies.copy_id`. |
| rented_at | DATETIME | No | Index | When the copy went out. Defaults to the current timestamp. |
| due_date | DATE | No | Index with `returned_at` | Date the copy should be back. Must be on or after the rental date. |
| returned_at | DATETIME | Yes | Index with `due_date` | NULL while the copy is still out. When set, it must be at or after `rented_at`. |
| rental_fee | DECIMAL(8,2) | No |  | Fee recorded for this lending. Must be greater than zero. |
| active_copy_id | INT | Yes | Unique, generated | `copy_id` while `returned_at` is NULL, otherwise NULL. The unique index allows many NULLs, so history can repeat, but only one open rental per copy can exist. |

## Administrators

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| admin_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| username | VARCHAR(50) | No | Unique | Staff username. At least 3 characters. |
| password_hash | VARCHAR(512) | No |  | Werkzeug password hash. The plaintext password is never stored. |
| created_at | TIMESTAMP | No |  | When the account was created. |

## Seed_Log

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| seed_key | VARCHAR(100) | No | Primary key | Name of a sample batch, currently `sample-rentals-v1`. |
| applied_at | TIMESTAMP | No |  | When that batch was first inserted. |

## Rental_Snapshots

An operational log written by the event `ev_daily_rental_snapshot` and by the analytics button. It is not one of the six rental entities. Live overdue and availability figures are still calculated from `Rentals` and `Game_Copies`.

| Column | Type | Null | Key | Description |
| --- | --- | --- | --- | --- |
| snapshot_id | INT | No | Primary key, auto-increment | Surrogate identifier. |
| captured_at | DATETIME | No |  | When the totals were recorded. |
| active_rentals | INT | No |  | Open rentals at that moment. |
| overdue_rentals | INT | No |  | Open rentals whose due date was already past. |
| recorded_fees | DECIMAL(12,2) | No |  | Sum of `rental_fee` at that moment. |
| source_note | VARCHAR(20) | No |  | `scheduler`, `manual` or `install`. |

## Indexes used by the application

- Unique indexes enforce email, genre name, platform name, copy code, administrator username and one active rental per copy.
- Foreign-key columns are indexed so joins and `ON DELETE RESTRICT` checks do not scan the whole child table.
- `idx_rentals_open_due` on `(returned_at, due_date)` supports the overdue list.
- `idx_rentals_rented_at` supports "newest rentals first".
- `idx_games_title` and `idx_customers_name` support ordered catalogue and customer lists.

## Views

| View | Grain | Purpose |
| --- | --- | --- |
| v_game_rental_summary | One row per game | Copies, rentals and fees, with games that have never been rented included. |
| v_copy_reuse_summary | One row per copy | How many times the copy has been rented, and how many of those rentals are finished. |
| v_monthly_rental_revenue | One row per calendar month | Rental count, total fees and average fee. |
