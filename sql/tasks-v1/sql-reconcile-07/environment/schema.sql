CREATE TABLE invoice(id TEXT PRIMARY KEY, account TEXT NOT NULL, issued_day INTEGER NOT NULL, amt_cents INTEGER NOT NULL);
CREATE TABLE bank(id INTEGER PRIMARY KEY, event_key TEXT NOT NULL, invoice_ref TEXT, posting_day INTEGER NOT NULL, status TEXT NOT NULL, signed_cents INTEGER NOT NULL);
