# sql-reconcile-09: hard synthetic business analysis

At end of day 40, include invoices issued by that day. Include bank entries posted by that day, signed_cents can be negative. Only status 'posted' counts. Revised-event report: first deduplicate all bank statuses by event_key (latest posting_day <= cutoff, largest id tie-break), then keep latest status posted. For each included invoice, calculate balance=amt_cents minus net posted amount; emit ('invoice',id,balance) if ABS(balance) > 190. For each bank invoice_ref not belonging to an included invoice, aggregate signed posted amount, emit ('orphan',reference,total) if ABS(total) > 190; reference is '[null]' for NULL. Omit zero/small exceptions. Order by report_kind then reference.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE invoice(id TEXT PRIMARY KEY, account TEXT NOT NULL, issued_day INTEGER NOT NULL, amt_cents INTEGER NOT NULL);
CREATE TABLE bank(id INTEGER PRIMARY KEY, event_key TEXT NOT NULL, invoice_ref TEXT, posting_day INTEGER NOT NULL, status TEXT NOT NULL, signed_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: report_kind, reference, delta_cents. Return rows sorted ascending by report_kind, reference. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
