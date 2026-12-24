# sql-cohort-09: hard synthetic business analysis

At observation cutoff day 40, a customer's first purchase is its earliest 'buy' event at or before cutoff. A customer may have multiple buy events on the same day. Days are nonnegative integer days from study start. Events of kind 'view' do not count as purchases. Restrict to fully observed accounts: first purchase day + 12 <= cutoff. Cohort week = integer floor(first purchase day / 7). Mark repeat if any buy on a strictly later day up to and including first+12; same-day buys do not count as repeat. Per account compute net signed cents from buy and refund events between first day and first+12, inclusive. Group by account.plan and cohort_week, count eligible and repeating customers, sum account net. Sort by plan then week.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE account(id TEXT PRIMARY KEY, plan TEXT NOT NULL, region TEXT NOT NULL);
CREATE TABLE event(id INTEGER PRIMARY KEY, account_id TEXT NOT NULL, day INTEGER NOT NULL, kind TEXT NOT NULL, signed_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: plan, cohort_week, customer_count, repeat_count, net_cents. Return rows sorted ascending by plan, cohort_week. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
