# sql-weighted-09: hard synthetic business analysis

Use shipment batches through day 40. Quantities and passed_qty are nonnegative; zero-quantity records exist. unit_milli is integer thousandths of a currency unit per item. Within each region, group by vendor, retain total units >= 52, compute weighted pass rate as floor(10000 × total passed / total quantity). Rank by pass_bp descending, vendor ascending, positions start 1 with no shared ties. Return top 2 vendors per region, then sort final output by region, vendor (not position).

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE shipment(id INTEGER PRIMARY KEY, vendor TEXT NOT NULL, region TEXT NOT NULL, day INTEGER NOT NULL, qty INTEGER NOT NULL, passed_qty INTEGER NOT NULL, unit_milli INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: region, vendor, units, pass_bp, position. Return rows sorted ascending by region, vendor. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
