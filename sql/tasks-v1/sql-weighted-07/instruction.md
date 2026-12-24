# sql-weighted-07: medium synthetic business analysis

Use shipment batches through day 36. Quantities and passed_qty are nonnegative; zero-quantity records exist. unit_milli is integer thousandths of a currency unit per item. Per vendor include only total quantity >= 42. Calculate weighted acceptance as integer floor(10000 × SUM(passed_qty) / SUM(qty)) in basis points. Do not average batch percentages.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE shipment(id INTEGER PRIMARY KEY, vendor TEXT NOT NULL, region TEXT NOT NULL, day INTEGER NOT NULL, qty INTEGER NOT NULL, passed_qty INTEGER NOT NULL, unit_milli INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: vendor, units, pass_bp. Return rows sorted ascending by vendor. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
