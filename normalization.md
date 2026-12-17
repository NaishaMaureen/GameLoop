# Normalisation to third normal form

The six business tables are in first, second and third normal form. This note shows the functional dependencies and the anomalies that the design avoids. It does not only assert the result.

Notation: `A → B` means that each value of A determines exactly one value of B.

## First normal form

A relation is in 1NF when every attribute holds a single value and there are no repeating groups.

- A customer has one name, one email and one phone. A second phone would be a new attribute or a new table, not a comma-separated list in `phone`.
- A game has one genre id and one platform id. It does not store "RPG, Action" in one cell. A title that ships on two platforms is two game rows, because the catalogue treats the platform as part of the title's identity in this schema.
- A copy has one condition and one operational status.
- A rental has one customer, one copy, one fee, one due date and one return timestamp.

There is no column such as `rental_1`, `rental_2`, `rental_3`. History grows by adding rows to `Rentals`.

## Second normal form

A relation is in 2NF when it is in 1NF and every non-key attribute depends on the whole primary key.

Every business table uses a single-column surrogate primary key. With a single-column key there is no "part of the key" for a non-key attribute to depend on, so 2NF holds once 1NF holds. The dependencies are still listed table by table so the reason is visible.

| Table | Primary key | Non-key attributes depend on the whole key |
| --- | --- | --- |
| Customers | `customer_id` | `customer_id → full_name, email, phone, created_at` |
| Genres | `genre_id` | `genre_id → genre_name` |
| Platforms | `platform_id` | `platform_id → platform_name` |
| Games | `game_id` | `game_id → title, release_year, genre_id, platform_id` |
| Game_Copies | `copy_id` | `copy_id → game_id, copy_code, condition_rating, operational_status` |
| Rentals | `rental_id` | `rental_id → customer_id, copy_id, rented_at, due_date, returned_at, rental_fee` |

`email`, `genre_name`, `platform_name` and `copy_code` are alternate keys. An alternate key does not break 2NF. It is an additional way to identify the row.

If rentals had used the composite key `(customer_id, copy_id)` that key would have been wrong: the same customer can rent the same copy again after returning it. The fee and the dates of the second rental would not depend on that pair alone. A surrogate `rental_id` identifies one lending event.

## Third normal form

A relation is in 3NF when it is in 2NF and no non-key attribute depends on another non-key attribute. In other words, there is no transitive dependency `key → A → B` where B is stored as well.

### Customers

`customer_id → email` and `email → full_name` would be a problem only if email and name were stored in a table whose key was something else, such as `rental_id`. They are stored once, on the customer row. Updating a spelling of a name is one update. Rentals do not carry a second copy of the name.

`customer_id → full_name, email, phone, created_at`

There is no chain hiding inside the row. The phone does not determine the email.

### Genres and platforms

`genre_id → genre_name` and the name is unique. The same is true for platforms. These lookup tables exist so that Games does not store the text.

### Games

Stored: `game_id → title, release_year, genre_id, platform_id`

Not stored, because it would be transitive:

- `game_id → genre_id → genre_name`
- `game_id → platform_id → platform_name`

If the genre name lived on `Games`, renaming "RPG" to "Role-playing" would mean updating every game in that genre. A missed row would leave two spellings. The foreign key makes the rename a single update in `Genres`, and `ON UPDATE RESTRICT` stops a genre id from being renumbered underneath the games that use it.

`release_year` may be NULL. NULL means the year is unknown. It is not a second fact derived from the title.

### Game copies

Stored: `copy_id → game_id, copy_code, condition_rating, operational_status`

Not stored:

- the game title (`copy_id → game_id → title`)
- whether the copy is currently available

Availability depends on the copy's status and on whether a rental row is still open. If it were stored on the copy, every rental and every return would have to update a second place. Forgetting one of those updates would let two customers be told the same disc is free. The application calculates availability with a `CASE` expression and `NOT EXISTS`.

Condition and operational status both depend on the copy. They do not depend on each other. A disc can be Excellent and Retired, or Fair and Active. Neither attribute determines the other, so this is not a transitive dependency.

### Rentals

Stored: `rental_id → customer_id, copy_id, rented_at, due_date, returned_at, rental_fee`

Not stored, because each one is derived:

- customer name and email (`rental_id → customer_id → full_name`)
- game title (`rental_id → copy_id → game_id → title`)
- overdue flag (`returned_at` is NULL and `due_date < CURRENT_DATE`)
- days out (`DATEDIFF` between the return time, or now, and `rented_at`)

`rental_fee` is stored on purpose. It is the amount recorded for that lending, not a value copied from a price list on `Games`. The schema has no game price column. If a fee schedule changed next month, old rentals would keep the fee that was actually charged. That is a historical fact, not a transitive copy of a game attribute.

`returned_at` is NULL while the copy is still out. NULL is a real state, not a zero date.

### The generated column

`active_copy_id` is:

```sql
CASE WHEN returned_at IS NULL THEN copy_id ELSE NULL END
```

It is generated by the server and stored so that a UNIQUE index can allow many finished rentals of one copy while allowing only one open rental. MySQL has no partial unique index of the PostgreSQL form `UNIQUE (copy_id) WHERE returned_at IS NULL`. The generated column is the MySQL equivalent.

It does not create an update anomaly. An administrator cannot set it to a different value from `copy_id` or `returned_at`. When a return fills in `returned_at`, the server changes `active_copy_id` to NULL in the same row update. The logical business attributes remain in 3NF. The column is an enforcement mechanism, which is why the project uses it even though the rule "do not store derived business data" still applies to duration, overdue and availability.

## Anomalies the design avoids

- **Update anomaly:** changing a customer's phone does not require finding every past rental.
- **Insert anomaly:** a genre can exist before any game uses it. A game can exist before any copy exists. A customer can exist before any rental.
- **Delete anomaly:** deleting one rental does not delete the customer or the copy. Foreign keys use `ON DELETE RESTRICT`, so a customer, game or copy that is still referenced cannot be removed by accident.

## Objects that are not extra business attributes

`Rental_Snapshots` stores a row each time the daily event, or the analytics button, records the totals. `snapshot_id → captured_at, active_rentals, overdue_rentals, recorded_fees, source_note`. Those totals describe that log row. They are not columns added to `Rentals`, and the live reports do not read them.

The triggers do not add columns. `sp_validate_customer` rejects a bad name, email or phone. `sp_require_active_copy` rejects an open rental of a copy that is not Active. Both are constraints on existing attributes.
