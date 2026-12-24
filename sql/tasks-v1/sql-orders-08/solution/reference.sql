WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY order_id ORDER BY day DESC, revision_id DESC) AS n
 FROM order_rev WHERE day <= 38
), latest AS (SELECT * FROM ranked WHERE n=1 AND state='closed'),
paid AS (SELECT order_id,SUM(signed_cents) AS net FROM payment WHERE day<=38 AND cleared=1 GROUP BY order_id)
SELECT c.segment,COUNT(*) AS exception_count,SUM(l.gross_cents-COALESCE(p.net,0)) AS remaining_cents FROM latest l JOIN customer c ON c.id=l.customer_id LEFT JOIN paid p USING(order_id) WHERE c.active=1 AND l.gross_cents-COALESCE(p.net,0)>290 GROUP BY c.segment ORDER BY c.segment;
