WITH base AS (
 SELECT s.*,i.department,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=s.day ORDER BY effective_day DESC, revision_id DESC LIMIT 1) AS historical_price,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=34 ORDER BY effective_day DESC,revision_id DESC LIMIT 1) AS current_price
 FROM sale s JOIN item i ON s.sku=i.sku WHERE s.day<=34
)
SELECT department,COUNT(*) AS sale_count,COALESCE(SUM(historical_price*qty),0) AS revenue_cents,SUM(CASE WHEN historical_price IS NULL THEN 1 ELSE 0 END) AS unpriced_count FROM base GROUP BY department ORDER BY department;
