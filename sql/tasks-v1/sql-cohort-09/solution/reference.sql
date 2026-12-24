WITH first AS (SELECT account_id,MIN(day) AS first_day FROM event WHERE kind='buy' AND day<=40 GROUP BY account_id),
per AS (SELECT f.account_id,f.first_day,MAX(CASE WHEN e.kind='buy' AND e.day>f.first_day THEN 1 ELSE 0 END) AS repeated,
SUM(CASE WHEN e.kind IN ('buy','refund') THEN e.signed_cents ELSE 0 END) AS net
FROM first f JOIN event e ON e.account_id=f.account_id AND e.day BETWEEN f.first_day AND f.first_day+12
WHERE f.first_day<=40-12 GROUP BY f.account_id,f.first_day)
SELECT a.plan,p.first_day/7 AS cohort_week,COUNT(*) AS customer_count,SUM(p.repeated) AS repeat_count,SUM(p.net) AS net_cents FROM per p JOIN account a ON a.id=p.account_id GROUP BY a.plan,cohort_week ORDER BY a.plan,cohort_week;
