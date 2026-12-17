# GameLoop

GameLoop is a video game rental and reuse platform for one shop administrator. It stores customers, catalogue titles, physical copies and rentals in MySQL, and it calculates trends from those rows.

## Problem statement

A game shop that lends physical copies needs to know three things at once: who has which disc, which discs are free, and which titles are actually being reused. Spreadsheets duplicate names, cannot stop two people from being handed the same disc, and hide the difference between a copy that went out once and a copy that has already circulated many times.

## Objectives

- Keep customers, games, copies and rentals in a relational schema through third normal form.
- Enforce keys, foreign keys, checks and a MySQL-compatible rule that a copy has at most one open rental.
- Record rentals inside a transaction that locks the copy row.
- Answer catalogue, customer and reuse questions with joins, aggregates, subqueries and views.
- Give an administrator a server-rendered interface, with charts drawn from the query results.

## Proposed solution

The shop keeps one row per customer, one row per genre, one row per platform, one row per title-on-a-platform, one row per physical copy and one row per lending. Availability, overdue status and rental duration are calculated when needed. They are not stored.

A stored generated column, `active_copy_id`, is `copy_id` while `returned_at` is NULL and NULL after the copy comes back. A unique index on that column allows many finished rentals of the same copy and rejects a second open rental, including when two requests arrive together.

## Features

- Administrator sign-in with a hashed password and a server-side session.
- Customer add, search, edit and rental history.
- Game add, search, filter by genre and platform, edit and detail.
- Genre and platform maintenance. A value that is in use cannot be deleted, because the foreign key is `ON DELETE RESTRICT`.
- Copy add, condition edit, operational status, and a calculated availability of Available, Rented or Unavailable.
- Rental creation, active, overdue and returned lists, and recording a return.
- Analytics for popular titles and genres, fees, repeat customers, overdue copies, utilisation and reuse.
- Sample data that can be loaded again without inserting a second copy of the same batch.

There are no public customer accounts and no payment gateway. The rental fee is an amount the administrator records.

## Technology stack

| Layer | Choice |
| --- | --- |
| Pages | HTML, CSS, Bootstrap 5, a small amount of JavaScript, Chart.js |
| Server | Python, Flask, Flask blueprints, Jinja templates, Flask-WTF |
| Database | MySQL 8.4 with InnoDB, accessed through `mysql-connector-python` |
| Production process | Gunicorn |
| Local stack | Docker Compose, with a MySQL 8.4 service and a persistent volume |
| Production database | A managed MySQL database, configured only through environment variables |

The pages are rendered by Flask. The project does not use React, Node.js or a split into microservices.

Docker Compose pins `mysql:8.4`. The SQL also runs on MySQL 8.0.16 or newer, because that is where check constraints and the generated-column syntax used here are available. A machine that cannot run Docker can still use a local 8.0 server for development. The deployment path remains 8.4.

## ER model

Six entities participate.

- A genre classifies many games. Each game has one genre.
- A platform hosts many games. Each game has one platform.
- A game has many physical copies. Each copy belongs to one game.
- A customer places many rentals. Each rental has one customer.
- A copy is lent many times over its life. Each rental borrows one copy. Only one of those rentals may be open.

The diagram, the crow's-foot reading and the list of attributes are in [docs/er_diagram.md](docs/er_diagram.md).

## Normalisation

The schema is in first, second and third normal form.

- Values are atomic. There is no list of phones, genres or past rentals inside one cell.
- Every business table has a single-column primary key, so non-key attributes depend on the whole key.
- Genre names, platform names, customer details and game titles are not copied into the tables that merely refer to them. That removes the transitive dependencies.

`rental_fee` stays on the rental because it is the amount recorded for that lending, not a price looked up from the game. `active_copy_id` is a generated enforcement column, explained with the functional dependencies in [docs/normalization.md](docs/normalization.md).

## Database schema

| Table | Role |
| --- | --- |
| Customers | Borrower identity and contact details. |
| Genres | Lookup of genre names. |
| Platforms | Lookup of platform names. |
| Games | Title, optional release year, genre and platform. |
| Game_Copies | One physical object, its condition and whether it is Active, in Maintenance or Retired. |
| Rentals | One lending: who, which copy, when, due date, return time and fee. |

Column-level detail, constraints and indexes are in [docs/data_dictionary.md](docs/data_dictionary.md). The executable definition is [sql/schema.sql](sql/schema.sql).

Foreign keys use `ON DELETE RESTRICT` and `ON UPDATE RESTRICT`. Checks reject a non-positive fee, a due date before the rental date, a return timestamp before the rental, and empty names.

## SQL concepts demonstrated

[sql/analytics_queries.sql](sql/analytics_queries.sql) is a script of labelled statements that run against this schema:

- `SELECT`, `WHERE`, `ORDER BY`, `DISTINCT`
- `INSERT`, `UPDATE` and `DELETE`, demonstrated inside transactions that roll back
- `INNER JOIN`, `LEFT JOIN` and a join across customers, rentals, copies, games, genres and platforms
- Subqueries, including a correlated count of rentals per game
- `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`
- `GROUP BY` and `HAVING`
- `IFNULL`, `COALESCE` and `CASE` for NULL
- `DATE_FORMAT`, `YEAR`, `MONTH` and `DATEDIFF`
- A transaction that locks a copy with `SELECT ... FOR UPDATE` and then rolls back
- Queries against `information_schema` for constraints and indexes, plus `EXPLAIN`
- Triggers and stored procedures that reject an invalid customer and an open rental of a copy that is not Active
- A scheduled event, `ev_daily_rental_snapshot`, that writes a daily totals row

PostgreSQL-only syntax is not used. There is no `DATE_TRUNC`, no `FILTER` clause and no partial index.

## Views

[sql/views.sql](sql/views.sql) defines three views. `CREATE OR REPLACE` makes the file safe to run again.

- `v_game_rental_summary` — title, genre, platform, number of copies, number of rentals and total fees. Games with no rentals are included. Copies and rentals are aggregated before they are joined.
- `v_copy_reuse_summary` — copy id, copy code, title, total rentals and completed rentals.
- `v_monthly_rental_revenue` — month, number of rentals, total fees and average fee.

The analytics page reads all three. The reasoning for each is in [docs/analytics_explanation.md](docs/analytics_explanation.md).

## Analytics

The analytics page shows summary cards, twelve analyses, a six-table join, copy availability, fees by platform, repeated genres, the entity-relationship diagram, the scheduled snapshot event, and the triggers. The SQL library page lists the files in `sql/` and the trigger and event objects installed in MySQL. There is no box for typing arbitrary SQL.

1. Most rented games.
2. Most popular genres.
3. Recorded fees by genre.
4. Monthly rental trends.
5. Repeat customers.
6. Customers with the highest recorded fees, plus customers above the average.
7. Overdue rentals and how many days late they are.
8. Inventory utilisation of Active copies.
9. Games never rented.
10. Copies never rented.
11. Copies with the highest reuse.
12. The number and percentage of copies rented more than once.

Chart.js draws bar charts, doughnut charts and a line chart from those result sets. An empty result shows an empty state instead of an invented chart.

## Sustainability connection

A completed rental is one use of a copy the shop already owns. A second rental of the same copy is reuse. The analytics page reports completed rentals, the number of copies rented more than once, that count as a percentage of all copies, and the games reused most often.

Those counts describe circulation. They do not estimate carbon emissions or packaging saved. The database does not contain manufacturing factors, and the application does not invent them. The plain-language point is that lending an existing copy can replace another new purchase and the packaging that would come with it.

## Project layout

```text
app/                 Flask application, templates and static files
sql/                 schema, views, analytics script, sample data
scripts/             init, seed, administrator creation, container entrypoint
docs/                ER diagram, normalisation, data dictionary, analytics notes
tests/               pytest suite, pointed at a separate test database
Dockerfile
docker-compose.yml
docker-compose.prod.yml
```

## Local setup

Install Python 3.12 and MySQL 8.0.16+ or 8.4. From the project directory:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS or Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`. Replace the sample secret and passwords before the application is reachable by anyone except you.

## MySQL configuration

Create the database and the application account. Replace the password with the value of `MYSQL_PASSWORD` in `.env`.

```sql
CREATE DATABASE gameloop CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'gameloop'@'localhost' IDENTIFIED BY 'gameloop_local_pass';
GRANT ALL PRIVILEGES ON gameloop.* TO 'gameloop'@'localhost';
FLUSH PRIVILEGES;
```

The application reads either `DATABASE_URL` or the separate `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` and `MYSQL_DATABASE` variables. `DATABASE_URL` looks like:

```text
mysql://gameloop:gameloop_local_pass@127.0.0.1:3306/gameloop
```

`MYSQL_TIME_ZONE` defaults to `+05:30`, so `CURRENT_DATE` follows India Standard Time. Use `+00:00` if the shop should follow UTC. Each connection also sets a strict SQL mode, including `ONLY_FULL_GROUP_BY`.

Triggers and the daily snapshot event need two server settings when binary logging is on: `event_scheduler=ON` and `log_bin_trust_function_creators=1`. Docker Compose sets both. On this computer the local server was started with:

```cmd
"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe" --basedir="C:\Program Files\MySQL\MySQL Server 8.0" --datadir="C:\Users\Naisha\AppData\Local\gameloop-mysql" --port=3307 --bind-address=127.0.0.1 --event-scheduler=ON --log-bin-trust-function-creators=1 --console
```

Do not put the password in source code. `.env` is listed in `.gitignore`.

## Database initialisation

```bash
python scripts/init_db.py
```

This creates the database when the account is allowed to, then applies `sql/schema.sql` and `sql/views.sql`. Running it again does not drop tables. It does not delete rows. Do not point it at a production database you have not backed up, but the script itself is not a reset.

## Sample data

```bash
python scripts/seed_db.py
```

The sample is fictional: 12 customers, 12 titles, 19 copies and 34 rentals. It includes returned rentals, open rentals, overdue rentals, a game that has never been rented, copies that have never been rented, and copies that have been rented several times. One customer has no phone and no rentals. Dates are relative to the current date.

Running the seed again does not insert a second batch. The marker is the key `sample-rentals-v1` in `Seed_Log`.

## Administrator creation

```bash
python scripts/create_admin.py
```

The script reads `ADMIN_USERNAME` and `ADMIN_PASSWORD` from the environment. In a terminal it asks for them when they are missing. The password is stored as a Werkzeug hash. If the username already exists, the password is left unchanged.

The sample `.env.example` uses `admin` / `Admin@12345` so a local demonstration can sign in. Change that password before any shared or public deployment. The production entrypoint refuses to create an administrator with that sample password when `FLASK_ENV=production`.

## Running the Flask application

```bash
python wsgi.py
```

Open `http://127.0.0.1:8000` and sign in. The debugger stays off unless `FLASK_DEBUG=1` and `FLASK_ENV` is not `production`. `GET /health` returns JSON and checks that MySQL accepts a query. It does not require a login.

## Tests

Tests use the database named `gameloop_test`. They drop and recreate that database. They refuse to continue if the configured name is anything else. Set `MYSQL_ROOT_PASSWORD`, or `TEST_MYSQL_PASSWORD`, to an account that may create a database. The host and port are the same `MYSQL_HOST` and `MYSQL_PORT` values.

```bash
pytest
```

The tests cover customer and game creation, copy status, rental creation and return, rejection of maintenance and retired copies, rejection of a second active rental by both the service and the unique index, a concurrent pair of rental attempts, overdue calculation, the three views, the analytics aggregates, and a second run of the seed and the analytics script.

## Docker setup

Docker Compose starts MySQL 8.4 and the Flask application. The application waits until MySQL answers, then applies the schema. Sample data loads when `SEED_ON_START=1`.

```bash
docker compose up --build
```

- The site is at `http://127.0.0.1:8000`.
- MySQL is published on port 3306 for local tools. Do not publish that port on a public server.
- Data is stored in the Compose volume `gameloop_mysql`.
- Inside the Compose network the application uses host `db`, which overrides `MYSQL_HOST` from `.env`.
- The web container is served by Gunicorn. `FLASK_DEBUG` is `0`.
- `GET /health` is the container health check.

`start.sh` runs `scripts/entrypoint.py`. The entrypoint waits for MySQL, initialises the schema, optionally seeds, creates the administrator from the environment if that username is missing, and then replaces itself with Gunicorn.

## Deployment

Use a managed MySQL 8.4 database. Do not rely on the Compose volume for production data, and do not expose the database port unless the provider's network rules require it and the account is restricted.

1. Create the managed database and a user that can create tables and views in that database only.
2. Set `DATABASE_URL` to that instance. Set `FLASK_SECRET_KEY` to a long random value. Set `FLASK_ENV=production`, `FLASK_DEBUG=0` and `SESSION_COOKIE_SECURE=1`.
3. Set `ADMIN_USERNAME` and a strong `ADMIN_PASSWORD` that is not the sample password. Leave `SEED_ON_START` unset or `0`. The sample rentals are for demonstration, not for a live shop.
4. Build and start only the web service:

```bash
docker compose -f docker-compose.prod.yml up --build -d
```

The container applies `schema.sql` and `views.sql` if the tables are missing. It does not drop existing tables and it does not load the sample batch unless `SEED_ON_START` is explicitly `1`.

Put the web service behind the host's HTTPS proxy so the secure session cookie is sent only over HTTPS. Session cookies are HTTP-only and use `SameSite=Lax`.

A Docker-compatible host is enough: a single container, the managed database, and the environment variables above. No extra services are required.

## Security notes

- Passwords are hashed with Werkzeug. The database stores the hash.
- Flask-WTF checks a CSRF token on POST requests.
- SQL is sent with parameters. Search text is bound as a value, and `%` and `_` typed by the user are removed before it is used as a `LIKE` pattern.
- Management routes redirect to the login page when the session has no administrator.
- Production refuses to boot with the debugger switched on.
- Database errors shown in the browser are the messages the application wrote. Unexpected failures are logged on the server.

## Explaining the project in a viva

A short path through the work:

1. Open [docs/er_diagram.md](docs/er_diagram.md) and walk the five relationships.
2. Open [docs/normalization.md](docs/normalization.md) and give one dependency for Games and one for Rentals. Point out that the genre name is not on the game row.
3. In MySQL, `SHOW CREATE TABLE Rentals` and explain `active_copy_id` and the unique index.
4. Create a rental in the interface, then show `app/services/rentals.py`: transaction, `FOR UPDATE`, checks, insert, commit, and the duplicate-key handler.
5. Open the analytics page and match one chart to a query in `sql/analytics_queries.sql` or to a view.
6. Say what the reuse percentage is, and say what it is not: it is not a carbon figure.
