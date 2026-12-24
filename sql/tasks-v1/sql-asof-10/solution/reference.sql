WITH base AS (
 SELECT s.*,i.department,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=s.day ORDER BY effective_day DESC, revision_id DESC LIMIT 1) AS historical_price,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=42 ORDER BY effective_day DESC,revision_id DESC LIMIT 1) AS current_price
 FROM sale s JOIN item i ON s.sku=i.sku WHERE s.day<=42
)
SELECT region,COUNT(*) AS sale_count,SUM((current_price-historical_price)*qty) AS repricing_delta_cents FROM base WHERE historical_price IS NOT NULL AND current_price IS NOT NULL GROUP BY region ORDER BY region;
