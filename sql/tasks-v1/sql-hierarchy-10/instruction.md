# sql-hierarchy-10: hard synthetic business analysis

Teams form an acyclic forest: parent NULL denotes root. Spending is signed amount_cents of posted entries day <= 42. Include zero spend for missing entries and do not count draft. A subtree includes its root and every depth of descendant, exactly once. For each team with at least one child, calculate subtotal budget (sum budget_cents for all subtree nodes) and subtotal spend. Emit managers only where spend minus budget is greater than 310 cents, and return signed overrun as well. Do not multiply budgets by number of entries.

The SQLite database is /app/input.db. The schema is also in /app/schema.sql:

~~~sql
CREATE TABLE team(id TEXT PRIMARY KEY, parent TEXT, budget_cents INTEGER NOT NULL);
CREATE TABLE entry(id INTEGER PRIMARY KEY, team_id TEXT NOT NULL, day INTEGER NOT NULL, status TEXT NOT NULL, amount_cents INTEGER NOT NULL);
~~~

Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: id, budget_cents, spent_cents, overrun_cents. Return rows sorted ascending by id. Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.
