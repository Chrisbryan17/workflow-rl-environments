WITH first AS (SELECT account_id,MIN(day) AS first_day FROM event WHERE kind='buy' AND day<=36 GROUP BY account_id),
per AS (SELECT f.account_id,f.first_day,MAX(CASE WHEN e.kind='buy' AND e.day>f.first_day THEN 1 ELSE 0 END) AS repeated,
SUM(CASE WHEN e.kind IN ('buy','refund') THEN e.signed_cents ELSE 0 END) AS net
FROM first f JOIN event e ON e.account_id=f.account_id AND e.day BETWEEN f.first_day AND f.first_day+10
WHERE f.first_day<=36-10 GROUP BY f.account_id,f.first_day)
SELECT first_day/7 AS cohort_week,COUNT(*) AS customer_count,SUM(repeated) AS repeat_count FROM per GROUP BY cohort_week ORDER BY cohort_week;
