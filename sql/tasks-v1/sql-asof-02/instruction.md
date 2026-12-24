# sql-asof-02: easy synthetic business analysis

Analyze sales through day 26. A price applicable on a day is the latest effective_day at or before it for that SKU, tie broken by largest revision_id. A SKU may have no applicable price. For every included sale, return sale id and historical applicable price times qty, NULL if no applicable price.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE item(sku TEXT PRIMARY KEY, department TEXT NOT NULL);
CREATE TABLE price_rev(sku TEXT NOT NULL, revision_id INTEGER PRIMARY KEY, effective_day INTEGER NOT NULL, unit_cents INTEGER NOT NULL);
CREATE TABLE sale(id INTEGER PRIMARY KEY, sku TEXT NOT NULL, day INTEGER NOT NULL, qty INTEGER NOT NULL, region TEXT NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: id, extended_cents. Return rows sorted ascending by id. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
