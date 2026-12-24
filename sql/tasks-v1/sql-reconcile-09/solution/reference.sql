WITH eligible AS (SELECT * FROM invoice WHERE issued_day<=40),
ranked AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY event_key ORDER BY posting_day DESC,id DESC) AS n FROM bank WHERE posting_day<=40),
paid AS (SELECT invoice_ref,SUM(signed_cents) AS net FROM ranked WHERE n=1 AND status='posted' GROUP BY invoice_ref),
balances AS (SELECT e.id,amt_cents-COALESCE(p.net,0) AS balance FROM eligible e LEFT JOIN paid p ON p.invoice_ref=e.id)
SELECT 'invoice' AS report_kind,id AS reference,balance AS delta_cents FROM balances WHERE ABS(balance)>190
UNION ALL
SELECT 'orphan',COALESCE(invoice_ref,'[null]'),net FROM paid p WHERE NOT EXISTS (SELECT 1 FROM eligible e WHERE e.id=p.invoice_ref) AND ABS(net)>190
ORDER BY report_kind,reference;
