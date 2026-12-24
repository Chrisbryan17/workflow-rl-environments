SELECT vendor,SUM(qty) AS units,SUM(qty*unit_milli) AS weighted_cost_milli FROM shipment WHERE day<=26 GROUP BY vendor ORDER BY vendor;
