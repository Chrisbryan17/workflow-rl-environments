# sql-orders-01: easy synthetic business analysis

At end of day 24, use each order's latest revision at or before that day. Tie-break equal revision days by larger revision_id. Keep only latest state 'shipped'. Count orders and total gross_cents by the linked customer's region, including inactive customers. Return every region with at least one kept order.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE customer(id TEXT PRIMARY KEY, segment TEXT NOT NULL, region TEXT NOT NULL, active INTEGER NOT NULL);
CREATE TABLE order_rev(order_id TEXT NOT NULL, revision_id INTEGER PRIMARY KEY, customer_id TEXT NOT NULL, day INTEGER NOT NULL, state TEXT NOT NULL, gross_cents INTEGER NOT NULL);
CREATE TABLE payment(payment_id INTEGER PRIMARY KEY, order_id TEXT NOT NULL, day INTEGER NOT NULL, cleared INTEGER NOT NULL, signed_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: region, order_count, gross_cents. Return rows sorted ascending by region. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
