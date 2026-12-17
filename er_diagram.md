# GameLoop entity-relationship model

GameLoop stores six business entities. An administrator login and a seed marker also exist in the database, but they are operational tables. They are not part of this rental model.

```mermaid
erDiagram
    GENRES ||--o{ GAMES : classifies
    PLATFORMS ||--o{ GAMES : "runs on"
    GAMES ||--o{ GAME_COPIES : "is stocked as"
    CUSTOMERS ||--o{ RENTALS : places
    GAME_COPIES ||--o{ RENTALS : "is borrowed in"

    GENRES {
        int genre_id PK
        varchar genre_name UK
    }
    PLATFORMS {
        int platform_id PK
        varchar platform_name UK
    }
    GAMES {
        int game_id PK
        varchar title
        year release_year
        int genre_id FK
        int platform_id FK
    }
    GAME_COPIES {
        int copy_id PK
        int game_id FK
        varchar copy_code UK
        enum condition_rating
        enum operational_status
    }
    CUSTOMERS {
        int customer_id PK
        varchar full_name
        varchar email UK
        varchar phone
        timestamp created_at
    }
    RENTALS {
        int rental_id PK
        int customer_id FK
        int copy_id FK
        datetime rented_at
        date due_date
        datetime returned_at
        decimal rental_fee
        int active_copy_id UK
    }
```

`PK` is the primary key. `FK` is a foreign key. `UK` is a unique key. `active_copy_id` is a stored generated column. It is not typed in by a person.

## How to read the crow's feet

The line `GENRES ||--o{ GAMES` means each game has exactly one genre, and one genre can classify many games or none yet. The same reading applies to platforms.

`GAMES ||--o{ GAME_COPIES` means each physical copy is a copy of exactly one game. A game can have many copies, or it can be in the catalogue before any disc has been added.

`CUSTOMERS ||--o{ RENTALS` means each rental belongs to exactly one customer. A customer can have many rentals over time, or none.

`GAME_COPIES ||--o{ RENTALS` means each rental borrows exactly one physical copy. The same copy can appear in many rental rows across time. It cannot appear in two rows that are active at the same moment. That rule is enforced by the unique index on `active_copy_id`, not by changing the cardinality of the relationship.

## What is deliberately not an entity

Availability is not a column. A copy is available when its operational status is Active and no rental of that copy has a NULL return time.

Overdue is not a column. A rental is overdue when the return time is still NULL and the due date is before today.

Rental duration is not a column. It can be calculated with `DATEDIFF` when a report needs it.

Genre names and platform names are not repeated on the game row. Customer names are not repeated on the rental row. The game title is not repeated on the copy row.
