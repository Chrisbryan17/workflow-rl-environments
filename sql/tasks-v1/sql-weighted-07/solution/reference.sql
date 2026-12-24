SELECT vendor,SUM(qty) AS units,10000*SUM(passed_qty)/SUM(qty) AS pass_bp FROM shipment WHERE day<=36 GROUP BY vendor HAVING SUM(qty)>=42 ORDER BY vendor;
