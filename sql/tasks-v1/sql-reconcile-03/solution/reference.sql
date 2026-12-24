WITH eligible AS (SELECT * FROM invoice WHERE issued_day<=28),
paid AS (SELECT invoice_ref,SUM(signed_cents) AS net FROM bank WHERE posting_day<=28 AND status='posted' GROUP BY invoice_ref),
balances AS (SELECT e.*,amt_cents-COALESCE(net,0) AS balance FROM eligible e LEFT JOIN paid p ON p.invoice_ref=e.id)
SELECT id,balance AS balance_cents FROM balances ORDER BY id;
