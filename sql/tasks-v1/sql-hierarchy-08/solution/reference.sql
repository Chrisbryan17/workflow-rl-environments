WITH RECURSIVE tree(anchor,node) AS (
 SELECT id,id FROM team UNION ALL SELECT tree.anchor,t.id FROM tree JOIN team t ON t.parent=tree.node
), own AS (SELECT team_id,SUM(amount_cents) AS spent FROM entry WHERE day<=38 AND status='posted' GROUP BY team_id),
totals AS (SELECT tree.anchor AS id,COUNT(*) AS subtree_size,SUM(t.budget_cents) AS budget_cents,SUM(COALESCE(own.spent,0)) AS spent_cents
 FROM tree JOIN team t ON t.id=tree.node LEFT JOIN own ON own.team_id=tree.node GROUP BY tree.anchor)
SELECT id,budget_cents,spent_cents,spent_cents-budget_cents AS overrun_cents FROM totals WHERE EXISTS (SELECT 1 FROM team t WHERE t.parent=totals.id) AND spent_cents-budget_cents>250 ORDER BY id;
