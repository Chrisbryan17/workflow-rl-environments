WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY order_id ORDER BY day DESC, revision_id DESC) AS n
 FROM order_rev WHERE day <= 32
), latest AS (SELECT * FROM ranked WHERE n=1 AND state='shipped'),
paid AS (SELECT order_id,SUM(signed_cents) AS net FROM payment WHERE day<=32 AND cleared=1 GROUP BY order_id)
SELECT c.region,COUNT(*) AS order_count,SUM(l.gross_cents) AS gross_cents,SUM(COALESCE(p.net,0)) AS net_paid_cents FROM latest l JOIN customer c ON c.id=l.customer_id LEFT JOIN paid p USING(order_id) WHERE c.active=1 GROUP BY c.region ORDER BY c.region;
