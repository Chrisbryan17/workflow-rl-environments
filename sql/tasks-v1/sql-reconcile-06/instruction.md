# sql-reconcile-06: medium synthetic business analysis

At end of day 34, include invoices issued by that day. Include bank entries posted by that day, signed_cents can be negative. Only status 'posted' counts. Raw bank-row report, do not deduplicate event_key. Treat unmatched invoices as fully unpaid and ignore orphan bank rows. Per account return count of balances > 130, count of balances < -130, and sum of all signed invoice balances. Use strict comparisons.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE invoice(id TEXT PRIMARY KEY, account TEXT NOT NULL, issued_day INTEGER NOT NULL, amt_cents INTEGER NOT NULL);
CREATE TABLE bank(id INTEGER PRIMARY KEY, event_key TEXT NOT NULL, invoice_ref TEXT, posting_day INTEGER NOT NULL, status TEXT NOT NULL, signed_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: account, underpaid_count, overpaid_count, net_balance_cents. Return rows sorted ascending by account. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
