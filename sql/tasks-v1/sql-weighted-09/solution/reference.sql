WITH a AS (
 SELECT region,vendor,SUM(qty) AS units,10000*SUM(passed_qty)/SUM(qty) AS pass_bp
 FROM shipment WHERE day<=40 GROUP BY region,vendor HAVING SUM(qty)>=52
), b AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY region ORDER BY pass_bp DESC,vendor) AS position FROM a)
SELECT region,vendor,units,pass_bp,position FROM b WHERE position<=2 ORDER BY region,vendor;
