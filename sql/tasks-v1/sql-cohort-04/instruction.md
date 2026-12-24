# sql-cohort-04: easy synthetic business analysis

At observation cutoff day 30, a customer's first purchase is its earliest 'buy' event at or before cutoff. A customer may have multiple buy events on the same day. Days are nonnegative integer days from study start. Events of kind 'view' do not count as purchases. Return each customer with a purchase and its first purchase day.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE account(id TEXT PRIMARY KEY, plan TEXT NOT NULL, region TEXT NOT NULL);
CREATE TABLE event(id INTEGER PRIMARY KEY, account_id TEXT NOT NULL, day INTEGER NOT NULL, kind TEXT NOT NULL, signed_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: account_id, first_day. Return rows sorted ascending by account_id. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
