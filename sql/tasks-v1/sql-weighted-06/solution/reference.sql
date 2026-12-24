SELECT vendor,SUM(qty) AS units,10000*SUM(passed_qty)/SUM(qty) AS pass_bp FROM shipment WHERE day<=34 GROUP BY vendor HAVING SUM(qty)>=37 ORDER BY vendor;
