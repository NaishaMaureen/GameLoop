# Analytics explanation

Every number on the dashboard and the analytics page is the result of a SQL query. The same ideas are written out in `sql/analytics_queries.sql`, and three of the page sections read the views in `sql/views.sql`.

Fees mean the `rental_fee` stored on each rental row. The word "revenue" on the page is that recorded total. GameLoop does not take card payments.

## Summary cards

**Question.** How big is the shop right now, how many copies are still out, and how many of those are late?

**Tables.** `Games`, `Game_Copies`, `Customers`, `Rentals`.

**SQL.** Scalar subqueries with `COUNT` and `SUM`. Active rentals are `returned_at IS NULL`. Overdue rentals add `due_date < CURRENT_DATE`. `COALESCE` turns an empty fee sum into zero.

**Reading.** Active includes overdue. Overdue is the late subset. Neither value is stored on the row, so returning a game changes both counts on the next page load.

## Rental fee statistics

**Question.** What is the typical fee, and what are the extremes?

**Tables.** `Rentals`.

**SQL.** `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, with `ROUND` on the average.

**Reading.** A high maximum beside a low minimum means the catalogue is not priced as one flat fee. The average can sit far from either end when a few titles are expensive.

## 1. Most rented games

**Question.** Which titles leave the shelf most often?

**Tables.** The view `v_game_rental_summary`, which itself joins `Games`, `Genres`, `Platforms`, `Game_Copies` and `Rentals`.

**SQL.** Filter to `total_rental_count > 0`, order by that count, limit 8.

**Why the view matters.** A game with two copies and three rentals must show 2 copies and 3 rentals. Joining copies to rentals in one step and then using `COUNT(*)` would count the wrong thing, because a copy with no rental still produces a row, and a copy with many rentals produces many rows. The view counts copies in one grouped subquery and rentals in another, then joins those results to the game.

**Reading.** A title at the top is a candidate for buying another copy. A title that never appears here is handled by the "never rented" section, because this list hides zeros.

## Games rented more than the average game

**Question.** Which titles are ahead of a typical title, not just ahead of the top of a chart?

**Tables.** `Games`, `Game_Copies`, `Rentals`.

**SQL.** A correlated subquery counts rentals for the game in the outer row (`WHERE gc.game_id = g.game_id`). That count is compared with the average count across every game. The average includes games with zero rentals, so "typical" is the whole catalogue, not only the titles that already circulate.

**Reading.** A game can be on the "most rented" chart and still be below this average if one title dominates and many titles are at zero. Being on this list means the title is pulling the catalogue average up.

## 2. Most popular genres

**Question.** Which genres account for the most lending?

**Tables.** `Genres`, `Games`, `Game_Copies`, `Rentals`.

**SQL.** `LEFT JOIN` so a genre with no rentals still appears. `COUNT(r.rental_id)` ignores the NULL rental ids that those unused genres produce. `GROUP BY` genre.

**Reading.** The doughnut shows only genres with at least one rental. The table still shows the zeros, which is how you notice a genre that was added and never used.

## 3. Revenue by genre

**Question.** Which genres bring in the recorded fees?

**Tables.** Same chain as popular genres.

**SQL.** `SUM(r.rental_fee)` with `COALESCE` so an unused genre shows 0.00 instead of NULL. Each rental joins once, through its own copy, so the fee is not multiplied by the number of other copies of the same game.

**Reading.** A genre can be popular by count and still sit lower by fees if its rentals are cheap. The two charts answer different questions.

## 4. Monthly rental trends

**Question.** Are lendings and fees rising or falling month by month?

**Tables.** The view `v_monthly_rental_revenue`, built from `Rentals`.

**SQL.** `DATE_FORMAT(rented_at, '%Y-%m')` groups the month. `COUNT`, `SUM` and `AVG` describe it. This is the MySQL replacement for `DATE_TRUNC`, which GameLoop does not use.

**Reading.** The line is fees, not the number of rentals. A month can have fewer rentals and higher fees if the mix shifted toward expensive titles. The table next to the chart shows both.

## 5. Repeat customers

**Question.** Who has come back?

**Tables.** `Customers`, `Rentals`.

**SQL.** `INNER JOIN` drops customers with no rentals. `GROUP BY` customer. `HAVING COUNT(r.rental_id) > 1` keeps only repeat borrowers.

**Reading.** A customer with one rental is absent on purpose. Nisha, in the sample data, has none and is also absent. Arjun has one rental in the sample, so he is absent too. Aisha, with many, is at the top.

## 6. Highest recorded fees, and spending above average

**Question.** Who has the largest recorded total, and who is above a typical customer?

**Tables.** `Customers`, `Rentals`.

**SQL.** The ranking is `SUM(rental_fee)` ordered descending, limited to 8. The second list uses `HAVING SUM(fee) > (SELECT AVG(...) FROM a grouped subquery)`. The average is computed only over customers who have at least one rental. Customers who have never rented are not treated as zero-spend customers in that average.

**Reading.** The person at the top of the bar chart has contributed the most fees. The "above average" table can be shorter than the top-eight list, because several of the top eight can still sit below the mean when one customer is far ahead.

## 7. Overdue analysis

**Question.** Which copies are late, by how many days, and who has them?

**Tables.** `Rentals`, `Customers`, `Game_Copies`, `Games`.

**SQL.** `returned_at IS NULL AND due_date < CURRENT_DATE`. `DATEDIFF(CURRENT_DATE, due_date)` is the number of days late. A returned rental whose due date is in the past is not in this list.

**Reading.** Sort the days descending to see the most overdue first. The fee is the amount already recorded for that lending, not a late fine. The schema does not store fines.

## 8. Inventory utilisation

**Question.** Of the copies that are allowed to circulate, how many are out right now?

**Tables.** `Game_Copies` and the open rows of `Rentals`.

**SQL.** Conditional `SUM(CASE ...)` counts Active, Maintenance and Retired copies. A second conditional sum counts Active copies that have an open rental. The percentage divides currently rented Active copies by all Active copies. If there are no Active copies the percentage is shown as 0 rather than dividing by zero.

**Reading.** Maintenance and retired copies are not in the percentage. They cannot be rented, so they are not spare capacity. A high percentage means the lendable shelf is busy. A low percentage means copies are sitting in the shop.

## 9. Games never rented

**Question.** Which catalogue titles have never gone out, even once, on any copy?

**Tables.** `Games`, `Genres`, `Platforms`, `Game_Copies`, `Rentals`.

**SQL.** `NOT EXISTS` a copy of that game that joins to any rental. A game with copies but no rentals still appears. A game with no copies also appears, because it has no rental either.

**Reading.** In the sample, Quiet Orbit is this row. It is a buying or promotion question: the title is in the catalogue and is not earning its shelf space.

## 10. Copies never rented

**Question.** Which physical objects have never been scanned out?

**Tables.** `Game_Copies`, `Games`, `Rentals`.

**SQL.** `LEFT JOIN` rentals and keep `r.rental_id IS NULL`. This is the NULL-handling form of "no match".

**Reading.** This list is not the same as "games never rented". Pixel Farm and Harbor Tactics have one copy that has been rented and another that has not. The idle copy is a candidate to promote, move, or retire. The sample also includes the only copy of Quiet Orbit.

## 11. Copies with the highest reuse

**Question.** Which physical copies have done the most trips?

**Tables.** The view `v_copy_reuse_summary`.

**SQL.** `total_rentals` is `COUNT(rental_id)` after a left join, so a copy with no rentals would be 0 and is filtered out of this ranking. `completed_rentals` is `SUM(CASE WHEN returned_at IS NOT NULL THEN 1 ELSE 0 END)`. An open rental counts in the total and not in the completed column.

**Reading.** A copy with many completed rentals is the clearest example of reuse. Condition can then be checked on the inventory page: a heavily reused disc in Poor condition is a maintenance candidate.

## 12. Copies rented more than once

**Question.** How many copies have been reused, as a number and as a percentage of stock?

**Tables.** `Rentals`, `Game_Copies`.

**SQL.** An inner grouped subquery keeps `copy_id` values with `HAVING COUNT(*) > 1`. The outer query counts those copies. The percentage is that count divided by `COUNT(*)` from `Game_Copies`. `NULLIF` in the SQL file guards the division. The application does the same guard in Python.

**Reading.** The denominator is every copy, including maintenance, retired and never-rented copies. A higher percentage means more of the stock has already had a second life. One rental is circulation. The second rental is the reuse this percentage measures.

## Sustainability figures

**Question.** What can the database honestly say about reuse?

**Tables.** `Rentals`, `Game_Copies`, `Games`.

**SQL.** Completed transactions are `COUNT(*)` where `returned_at IS NOT NULL`. Copies reused more than once are the same set as section 12. The most reused games are titles with `HAVING COUNT(rental_id) > 1`.

**Reading.** A completed rental is one trip of an object the shop already owns. A second rental of the same copy is stronger evidence of reuse. Renting that copy can stand in for another person buying a new disc and another box. GameLoop does not convert those counts into kilograms of plastic or kilograms of carbon. Those factors are not in the tables, and inventing them would make the analytics look more precise than they are.

## Join across all six tables

**Question.** For each rental, who borrowed which copy of which game, and what genre and platform is that game?

**Tables.** `Rentals`, `Customers`, `Game_Copies`, `Games`, `Genres`, `Platforms`.

**SQL.** Six-way `INNER JOIN`. Every foreign key on these rows is required, so an inner join does not drop a rental.

**Reading.** One line is one borrowing. The genre and platform come from the game, not from the rental. That is the 3NF split: the rental does not store the title or the genre name.

## Copy availability

**Question.** Which copies are free, which are out, and which cannot be rented because of their condition status?

**Tables.** `Game_Copies`, `Games`, `Platforms`, `Rentals`, `Customers`.

**SQL.** `INNER JOIN` from the copy to its game and platform. `LEFT JOIN` to an open rental (`returned_at IS NULL`) and then to that rental's customer. A `CASE` turns the NULL customer into Available, a matching rental into Out on loan, and a non-Active copy into Unavailable.

**Reading.** A blank "Held by" cell means nobody currently has that disc. The live dashboard uses the same rule. The status is calculated, not stored.

## Recorded fees by platform

**Question.** Which platforms brought in the recorded fees?

**Tables.** `Platforms`, `Games`, `Game_Copies`, `Rentals`.

**SQL.** `LEFT JOIN` so a platform with no rentals remains. `GROUP BY` platform. `COUNT(r.rental_id)` ignores the NULL rental row. `COALESCE(SUM(rental_fee), 0)` turns that platform into a zero.

**Reading.** Compare the bar chart with the genre revenue chart. A popular genre on an unpopular platform is a different buying decision from a popular platform.

## Customers who repeat a genre

**Question.** Who keeps coming back for the same kind of game?

**Tables.** `Customers`, `Rentals`, `Game_Copies`, `Games`, `Genres`.

**SQL.** Inner joins, then `GROUP BY` customer and genre, then `HAVING COUNT(r.rental_id) >= 2`.

**Reading.** Two rentals of Racing by one person is a repeat taste. One rental of many genres does not appear. An empty table means the shop has not yet seen that habit.

## Scheduled event

**Question.** What did the open-rental and fee totals look like at a point in time?

**Tables.** `Rentals` is read. `Rental_Snapshots` is written.

**SQL.** The event `ev_daily_rental_snapshot` runs `INSERT ... SELECT` once a day. `SUM(returned_at IS NULL)` counts open rentals. The same expression plus `due_date < CURRENT_DATE` counts overdue rentals. The button on the page runs that insert immediately with source `manual`.

**Reading.** The scheduler value on the page is `ON` or `OFF`. The rows are a log. The summary cards do not read them. If the scheduler is off, the event is still stored and the button still works.

## Triggers

**Question.** What stops invalid data when someone does not go through the form checks?

**Tables.** `Customers` and `Rentals`, reading `Game_Copies` inside the rental procedure.

**SQL.** `BEFORE INSERT` and `BEFORE UPDATE` triggers. Customer triggers call `sp_validate_customer`, which uses `SIGNAL SQLSTATE '45000'` when the name is too short, the email has no domain shape, or the phone has letters or no digits. Rental triggers call `sp_require_active_copy`. An open rental (`returned_at IS NULL`) of a Maintenance or Retired copy is rejected. A returned rental of such a copy is allowed, because that is history.

**Reading.** Try a new customer with the phone `-------`. The form allows those symbols, and the trigger sends the row back. The sample rentals of `CP-SK-02` and `CP-CD-02` still load because those rows already have a return time.

## Views, in one place

### v_game_rental_summary

One row per game, including games with no copies and games with no rentals. Copy totals and rental totals are aggregated separately and then joined. Use it when a report needs both "how many objects do we own?" and "how often did they go out?" without those answers corrupting each other.

### v_copy_reuse_summary

One row per copy. Use it to find shelf objects that have worked hard, and to separate finished trips from a copy that is still out.

### v_monthly_rental_revenue

One row per `YYYY-MM`. Use it for the line chart. Months with no rentals do not appear, because the view groups existing rental timestamps rather than manufacturing an empty calendar.
