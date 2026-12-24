WITH eligible AS (SELECT * FROM invoice WHERE issued_day<=32),
paid AS (SELECT invoice_ref,SUM(signed_cents) AS net FROM bank WHERE posting_day<=32 AND status='posted' GROUP BY invoice_ref),
balances AS (SELECT e.*,amt_cents-COALESCE(net,0) AS balance FROM eligible e LEFT JOIN paid p ON p.invoice_ref=e.id)
SELECT account,SUM(CASE WHEN balance>110 THEN 1 ELSE 0 END) AS underpaid_count,SUM(CASE WHEN balance< -110 THEN 1 ELSE 0 END) AS overpaid_count,SUM(balance) AS net_balance_cents FROM balances GROUP BY account ORDER BY account;
