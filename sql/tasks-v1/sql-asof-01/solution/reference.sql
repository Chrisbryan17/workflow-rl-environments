WITH base AS (
 SELECT s.*,i.department,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=s.day ORDER BY effective_day DESC, revision_id DESC LIMIT 1) AS historical_price,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=24 ORDER BY effective_day DESC,revision_id DESC LIMIT 1) AS current_price
 FROM sale s JOIN item i ON s.sku=i.sku WHERE s.day<=24
)
SELECT id,historical_price*qty AS extended_cents FROM base ORDER BY id;
