# sql-reconcile-01: easy synthetic business analysis

At end of day 24, include invoices issued by that day. Include bank entries posted by that day, signed_cents can be negative. Only status 'posted' counts. For this raw bank-row report, do not deduplicate event_key. Return each included invoice id and invoice amt_cents minus signed total of its posted bank rows (zero if none). Ignore orphan bank rows.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE invoice(id TEXT PRIMARY KEY, account TEXT NOT NULL, issued_day INTEGER NOT NULL, amt_cents INTEGER NOT NULL);
CREATE TABLE bank(id INTEGER PRIMARY KEY, event_key TEXT NOT NULL, invoice_ref TEXT, posting_day INTEGER NOT NULL, status TEXT NOT NULL, signed_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: id, balance_cents. Return rows sorted ascending by id. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
