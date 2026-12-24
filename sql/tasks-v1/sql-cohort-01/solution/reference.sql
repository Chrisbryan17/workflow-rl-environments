WITH first AS (SELECT account_id,MIN(day) AS first_day FROM event WHERE kind='buy' AND day<=24 GROUP BY account_id)
SELECT account_id,first_day FROM first ORDER BY account_id;
