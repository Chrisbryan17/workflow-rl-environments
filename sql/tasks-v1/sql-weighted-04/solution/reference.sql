SELECT vendor,SUM(qty) AS units,SUM(qty*unit_milli) AS weighted_cost_milli FROM shipment WHERE day<=30 GROUP BY vendor ORDER BY vendor;
