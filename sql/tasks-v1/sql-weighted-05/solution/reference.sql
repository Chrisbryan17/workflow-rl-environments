SELECT vendor,SUM(qty) AS units,10000*SUM(passed_qty)/SUM(qty) AS pass_bp FROM shipment WHERE day<=32 GROUP BY vendor HAVING SUM(qty)>=32 ORDER BY vendor;
