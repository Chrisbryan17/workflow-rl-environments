#!/usr/bin/env python3
"""Reproducible generation of 60 synthetic SQL analyst tasks; no imported data."""
import argparse,hashlib,json,random,sqlite3,shutil,sys
from pathlib import Path
from oracle import expected
from grader import safe_query,strict_equal

ROOT=Path(__file__).resolve().parent
FAMILIES=['orders','asof','reconcile','weighted','hierarchy','cohort']
SCHEMAS={
'orders':'''CREATE TABLE customer(id TEXT PRIMARY KEY, segment TEXT NOT NULL, region TEXT NOT NULL, active INTEGER NOT NULL);
CREATE TABLE order_rev(order_id TEXT NOT NULL, revision_id INTEGER PRIMARY KEY, customer_id TEXT NOT NULL, day INTEGER NOT NULL, state TEXT NOT NULL, gross_cents INTEGER NOT NULL);
CREATE TABLE payment(payment_id INTEGER PRIMARY KEY, order_id TEXT NOT NULL, day INTEGER NOT NULL, cleared INTEGER NOT NULL, signed_cents INTEGER NOT NULL);''',
'asof':'''CREATE TABLE item(sku TEXT PRIMARY KEY, department TEXT NOT NULL);
CREATE TABLE price_rev(sku TEXT NOT NULL, revision_id INTEGER PRIMARY KEY, effective_day INTEGER NOT NULL, unit_cents INTEGER NOT NULL);
CREATE TABLE sale(id INTEGER PRIMARY KEY, sku TEXT NOT NULL, day INTEGER NOT NULL, qty INTEGER NOT NULL, region TEXT NOT NULL);''',
'reconcile':'''CREATE TABLE invoice(id TEXT PRIMARY KEY, account TEXT NOT NULL, issued_day INTEGER NOT NULL, amt_cents INTEGER NOT NULL);
CREATE TABLE bank(id INTEGER PRIMARY KEY, event_key TEXT NOT NULL, invoice_ref TEXT, posting_day INTEGER NOT NULL, status TEXT NOT NULL, signed_cents INTEGER NOT NULL);''',
'weighted':'''CREATE TABLE shipment(id INTEGER PRIMARY KEY, vendor TEXT NOT NULL, region TEXT NOT NULL, day INTEGER NOT NULL, qty INTEGER NOT NULL, passed_qty INTEGER NOT NULL, unit_milli INTEGER NOT NULL);''',
'hierarchy':'''CREATE TABLE team(id TEXT PRIMARY KEY, parent TEXT, budget_cents INTEGER NOT NULL);
CREATE TABLE entry(id INTEGER PRIMARY KEY, team_id TEXT NOT NULL, day INTEGER NOT NULL, status TEXT NOT NULL, amount_cents INTEGER NOT NULL);''',
'cohort':'''CREATE TABLE account(id TEXT PRIMARY KEY, plan TEXT NOT NULL, region TEXT NOT NULL);
CREATE TABLE event(id INTEGER PRIMARY KEY, account_id TEXT NOT NULL, day INTEGER NOT NULL, kind TEXT NOT NULL, signed_cents INTEGER NOT NULL);'''
}
def fixture(path,f,seed):
    rng=random.Random(seed); regions=['North','South','West']; segments=['Retail','Trade','Enterprise']; tables={}
    r=rng.randint; pick=rng.choice
    if f=='orders':
        tables['customer']=[(f'C{i:02}',segments[i%3],regions[(i+seed)%3],int(i%5!=0)) for i in range(15)]
        rev=[];pay=[];rid=pid=0
        for i in range(52):
            oid=f'O{i:03}'; customer=pick(tables['customer'])[0]; first=r(1,22); gross=r(250,5500)
            for j in range(r(1,4)):
                rid+=1; d=first+j*r(0,6);state=pick(['shipped','shipped','closed','open','void'])
                rev.append((oid,rid,customer,d,state,max(1,gross+r(-150,150))))
            for _ in range(r(0,4)):
                pid+=1;pay.append((pid,oid,r(2,45),int(r(0,4)>0),pick([1,1,1,-1])*r(75,2600)))
        tables['order_rev']=rev;tables['payment']=pay
    elif f=='asof':
        tables['item']=[(f'S{i:02}', ['Parts','Tools','Supplies'][i%3]) for i in range(13)]
        rev=[]; rid=0
        for i in range(11):
            sku=f'S{i:02}';first=r(0,16);price=r(60,2000)
            for j in range(r(2,5)):
                rid+=1;rev.append((sku,rid,first+j*r(0,6),max(1,price+r(-70,150))))
        tables['price_rev']=rev
        tables['sale']=[(i,pick(tables['item'])[0],r(1,43),r(1,25),pick(regions)) for i in range(1,66)]
    elif f=='reconcile':
        tables['invoice']=[(f'I{i:03}',segments[i%3],r(1,35),r(300,9000)) for i in range(28)]
        bank=[];rid=0
        refs=[x[0] for x in tables['invoice']]+[None,'MISSING-A','MISSING-B']
        for i in range(64):
            ref=pick(refs); key=f'B{i:03}'; first=r(1,35); value=pick([1,1,1,-1])*r(100,4200)
            for j in range(r(1,3)):
                rid+=1;bank.append((rid,key,ref,first+j*r(0,6),pick(['posted','posted','void','pending']),value+r(-45,60)))
        tables['bank']=bank
    elif f=='weighted':
        vendors=['Atlas','Beacon','Cedar','Delta','Elm']; sh=[]
        for i in range(110):
            qty=r(0,60);passed=r(0,qty);sh.append((i+1,pick(vendors),pick(regions),r(1,44),qty,passed,r(5,500)))
        tables['shipment']=sh
    elif f=='hierarchy':
        teams=[]
        for root in range(1,4):
            a=f'T{root:02}';teams.append((a,None,r(50,250)))
            for j in range(1,4):
                branch=a+f'-{j}';teams.append((branch,a,r(50,500)))
                for k in range(1,3):teams.append((branch+f'-{k}',branch,r(25,500)))
        tables['team']=teams
        tables['entry']=[(i+1,pick(teams)[0],r(0,45),pick(['posted','posted','posted','draft']),pick([1,1,1,-1])*r(110,2200)) for i in range(145)]
    elif f=='cohort':
        accounts=[(f'A{i:03}',pick(['Basic','Plus','Pro']),pick(regions)) for i in range(36)];ev=[];eid=0
        for a,_,_ in accounts:
            first=r(0,34)
            for j in range(r(2,7)):
                eid+=1; kind='buy' if j==0 else pick(['buy','buy','refund','view']); amount=0 if kind=='view' else (-1 if kind=='refund' else 1)*r(70,1800)
                day=first if j==0 else first+r(0,18);ev.append((eid,a,day,kind,amount))
        tables['account']=accounts; tables['event']=ev
    else:raise ValueError(f)
    assert not path.exists()
    with sqlite3.connect(path) as db:
        db.execute('PRAGMA page_size=4096');db.executescript(SCHEMAS[f])
        for table,rows in tables.items():
            db.executemany('INSERT INTO '+table+' VALUES('+','.join('?' for x in rows[0])+')',rows)
        db.commit()
        assert db.execute("PRAGMA integrity_check").fetchone()==('ok',)
    return {k:len(v) for k,v in tables.items()}

def params(f,i,level):
    # Variant-specific cutoffs and policy parameters, not merely alternate data seeds.
    p={'cutoff':24+i*2}
    if f=='orders':p.update(state='closed' if i%2 else 'shipped',threshold=80+30*i)
    elif f=='reconcile':p['threshold']=30+20*i
    elif f=='weighted':p.update(min_qty=12+5*i,top_n=1 if i%2 else 2)
    elif f=='hierarchy':p.update(root=f'T{(i%3)+1:02}',threshold=40+30*i)
    elif f=='cohort':p['window']=4+i
    return p

def contract(f,l,p):
    c=p['cutoff']
    if f=='orders':
        latest=f"""WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY order_id ORDER BY day DESC, revision_id DESC) AS n
 FROM order_rev WHERE day <= {c}
), latest AS (SELECT * FROM ranked WHERE n=1 AND state='{p['state']}'),
paid AS (SELECT order_id,SUM(signed_cents) AS net FROM payment WHERE day<={c} AND cleared=1 GROUP BY order_id)"""
        intro=f"At end of day {c}, use each order's latest revision at or before that day. Tie-break equal revision days by larger revision_id. Keep only latest state '{p['state']}'."
        if l==0:
            cols=['region','order_count','gross_cents'];desc=intro+" Count orders and total gross_cents by the linked customer's region, including inactive customers. Return every region with at least one kept order."
            sql=latest+"\nSELECT c.region,COUNT(*) AS order_count,SUM(l.gross_cents) AS gross_cents FROM latest l JOIN customer c ON c.id=l.customer_id GROUP BY c.region ORDER BY c.region;"
        elif l==1:
            cols=['region','order_count','gross_cents','net_paid_cents'];desc=intro+f" Restrict to active=1 customers. Per region count orders, sum gross and sum cleared payment signed_cents posted day <= {c}, treating no payments as zero; include refunds as negative and avoid multiplying order gross across multiple payments."
            sql=latest+"\nSELECT c.region,COUNT(*) AS order_count,SUM(l.gross_cents) AS gross_cents,SUM(COALESCE(p.net,0)) AS net_paid_cents FROM latest l JOIN customer c ON c.id=l.customer_id LEFT JOIN paid p USING(order_id) WHERE c.active=1 GROUP BY c.region ORDER BY c.region;"
        else:
            t=p['threshold'];cols=['segment','exception_count','remaining_cents'];desc=intro+f" Active customers only. Compute each order's remaining balance = gross_cents minus cleared payment signed_cents through day {c}; no payments means zero. Retain strictly positive remainders above {t} cents, count exceptions and sum remaining cents per customer segment. Omit empty segments."
            sql=latest+f"\nSELECT c.segment,COUNT(*) AS exception_count,SUM(l.gross_cents-COALESCE(p.net,0)) AS remaining_cents FROM latest l JOIN customer c ON c.id=l.customer_id LEFT JOIN paid p USING(order_id) WHERE c.active=1 AND l.gross_cents-COALESCE(p.net,0)>{t} GROUP BY c.segment ORDER BY c.segment;"
        return cols,1,desc,sql
    if f=='asof':
        q=f"""WITH base AS (
 SELECT s.*,i.department,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<=s.day ORDER BY effective_day DESC, revision_id DESC LIMIT 1) AS historical_price,
 (SELECT unit_cents FROM price_rev p WHERE p.sku=s.sku AND p.effective_day<={c} ORDER BY effective_day DESC,revision_id DESC LIMIT 1) AS current_price
 FROM sale s JOIN item i ON s.sku=i.sku WHERE s.day<={c}
)"""
        intro=f"Analyze sales through day {c}. A price applicable on a day is the latest effective_day at or before it for that SKU, tie broken by largest revision_id. A SKU may have no applicable price."
        if l==0:
            cols=['id','extended_cents'];desc=intro+" For every included sale, return sale id and historical applicable price times qty, NULL if no applicable price."
            sql=q+"\nSELECT id,historical_price*qty AS extended_cents FROM base ORDER BY id;"
        elif l==1:
            cols=['department','sale_count','revenue_cents','unpriced_count'];desc=intro+" For each item department represented by included sales, count all sales, sum historical-price extended cents (zero if none priced), and count unpriced sales."
            sql=q+"\nSELECT department,COUNT(*) AS sale_count,COALESCE(SUM(historical_price*qty),0) AS revenue_cents,SUM(CASE WHEN historical_price IS NULL THEN 1 ELSE 0 END) AS unpriced_count FROM base GROUP BY department ORDER BY department;"
        else:
            cols=['region','sale_count','repricing_delta_cents'];desc=intro+f" Compare transaction-day applicable price to the same SKU's applicable price on day {c}. Include only sales where both prices exist. Per sale compute (current minus historical) × quantity; group by sale region, count included sales and sum signed delta cents."
            sql=q+"\nSELECT region,COUNT(*) AS sale_count,SUM((current_price-historical_price)*qty) AS repricing_delta_cents FROM base WHERE historical_price IS NOT NULL AND current_price IS NOT NULL GROUP BY region ORDER BY region;"
        return cols,1,desc,sql
    if f=='reconcile':
        intro=f"At end of day {c}, include invoices issued by that day. Include bank entries posted by that day, signed_cents can be negative. Only status 'posted' counts."
        if l<2:
            q=f"""WITH eligible AS (SELECT * FROM invoice WHERE issued_day<={c}),
paid AS (SELECT invoice_ref,SUM(signed_cents) AS net FROM bank WHERE posting_day<={c} AND status='posted' GROUP BY invoice_ref),
balances AS (SELECT e.*,amt_cents-COALESCE(net,0) AS balance FROM eligible e LEFT JOIN paid p ON p.invoice_ref=e.id)"""
            if l==0:
                cols=['id','balance_cents'];desc=intro+" For this raw bank-row report, do not deduplicate event_key. Return each included invoice id and invoice amt_cents minus signed total of its posted bank rows (zero if none). Ignore orphan bank rows."
                sql=q+"\nSELECT id,balance AS balance_cents FROM balances ORDER BY id;"
            else:
                t=p['threshold'];cols=['account','underpaid_count','overpaid_count','net_balance_cents'];desc=intro+f" Raw bank-row report, do not deduplicate event_key. Treat unmatched invoices as fully unpaid and ignore orphan bank rows. Per account return count of balances > {t}, count of balances < -{t}, and sum of all signed invoice balances. Use strict comparisons."
                sql=q+f"\nSELECT account,SUM(CASE WHEN balance>{t} THEN 1 ELSE 0 END) AS underpaid_count,SUM(CASE WHEN balance< -{t} THEN 1 ELSE 0 END) AS overpaid_count,SUM(balance) AS net_balance_cents FROM balances GROUP BY account ORDER BY account;"
            return cols,1,desc,sql
        t=p['threshold'];cols=['report_kind','reference','delta_cents'];desc=intro+f" Revised-event report: first deduplicate all bank statuses by event_key (latest posting_day <= cutoff, largest id tie-break), then keep latest status posted. For each included invoice, calculate balance=amt_cents minus net posted amount; emit ('invoice',id,balance) if ABS(balance) > {t}. For each bank invoice_ref not belonging to an included invoice, aggregate signed posted amount, emit ('orphan',reference,total) if ABS(total) > {t}; reference is '[null]' for NULL. Omit zero/small exceptions. Order by report_kind then reference."
        sql=f"""WITH eligible AS (SELECT * FROM invoice WHERE issued_day<={c}),
ranked AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY event_key ORDER BY posting_day DESC,id DESC) AS n FROM bank WHERE posting_day<={c}),
paid AS (SELECT invoice_ref,SUM(signed_cents) AS net FROM ranked WHERE n=1 AND status='posted' GROUP BY invoice_ref),
balances AS (SELECT e.id,amt_cents-COALESCE(p.net,0) AS balance FROM eligible e LEFT JOIN paid p ON p.invoice_ref=e.id)
SELECT 'invoice' AS report_kind,id AS reference,balance AS delta_cents FROM balances WHERE ABS(balance)>{t}
UNION ALL
SELECT 'orphan',COALESCE(invoice_ref,'[null]'),net FROM paid p WHERE NOT EXISTS (SELECT 1 FROM eligible e WHERE e.id=p.invoice_ref) AND ABS(net)>{t}
ORDER BY report_kind,reference;"""
        return cols,2,desc,sql
    if f=='weighted':
        intro=f"Use shipment batches through day {c}. Quantities and passed_qty are nonnegative; zero-quantity records exist. unit_milli is integer thousandths of a currency unit per item."
        if l==0:
            cols=['vendor','units','weighted_cost_milli'];desc=intro+" Per vendor sum quantities and sum quantity × unit_milli; include every vendor with included records even if total quantity is zero."
            sql=f"SELECT vendor,SUM(qty) AS units,SUM(qty*unit_milli) AS weighted_cost_milli FROM shipment WHERE day<={c} GROUP BY vendor ORDER BY vendor;"
            return cols,1,desc,sql
        m=p['min_qty']
        if l==1:
            cols=['vendor','units','pass_bp'];desc=intro+f" Per vendor include only total quantity >= {m}. Calculate weighted acceptance as integer floor(10000 × SUM(passed_qty) / SUM(qty)) in basis points. Do not average batch percentages."
            sql=f"SELECT vendor,SUM(qty) AS units,10000*SUM(passed_qty)/SUM(qty) AS pass_bp FROM shipment WHERE day<={c} GROUP BY vendor HAVING SUM(qty)>={m} ORDER BY vendor;"
            return cols,1,desc,sql
        k=p['top_n'];cols=['region','vendor','units','pass_bp','position'];desc=intro+f" Within each region, group by vendor, retain total units >= {m}, compute weighted pass rate as floor(10000 × total passed / total quantity). Rank by pass_bp descending, vendor ascending, positions start 1 with no shared ties. Return top {k} vendors per region, then sort final output by region, vendor (not position)."
        sql=f"""WITH a AS (
 SELECT region,vendor,SUM(qty) AS units,10000*SUM(passed_qty)/SUM(qty) AS pass_bp
 FROM shipment WHERE day<={c} GROUP BY region,vendor HAVING SUM(qty)>={m}
), b AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY region ORDER BY pass_bp DESC,vendor) AS position FROM a)
SELECT region,vendor,units,pass_bp,position FROM b WHERE position<={k} ORDER BY region,vendor;"""
        return cols,2,desc,sql
    if f=='hierarchy':
        intro=f"Teams form an acyclic forest: parent NULL denotes root. Spending is signed amount_cents of posted entries day <= {c}. Include zero spend for missing entries and do not count draft. A subtree includes its root and every depth of descendant, exactly once."
        q=f"""WITH RECURSIVE tree(anchor,node) AS (
 SELECT id,id FROM team UNION ALL SELECT tree.anchor,t.id FROM tree JOIN team t ON t.parent=tree.node
), own AS (SELECT team_id,SUM(amount_cents) AS spent FROM entry WHERE day<={c} AND status='posted' GROUP BY team_id),
totals AS (SELECT tree.anchor AS id,COUNT(*) AS subtree_size,SUM(t.budget_cents) AS budget_cents,SUM(COALESCE(own.spent,0)) AS spent_cents
 FROM tree JOIN team t ON t.id=tree.node LEFT JOIN own ON own.team_id=tree.node GROUP BY tree.anchor)"""
        if l==0:
            root=p['root'];cols=['id','spent_cents'];desc=intro+f" For each immediate child of team {root}, return child id and its total subtree spending."
            sql=q+f"\nSELECT totals.id,spent_cents FROM totals JOIN team t ON t.id=totals.id WHERE t.parent='{root}' ORDER BY totals.id;"
        elif l==1:
            cols=['id','subtree_size','spent_cents'];desc=intro+" For each team with at least one child, return id, number of teams in its subtree (including itself), and subtree spending."
            sql=q+"\nSELECT id,subtree_size,spent_cents FROM totals WHERE EXISTS (SELECT 1 FROM team t WHERE t.parent=totals.id) ORDER BY id;"
        else:
            t=p['threshold'];cols=['id','budget_cents','spent_cents','overrun_cents'];desc=intro+f" For each team with at least one child, calculate subtotal budget (sum budget_cents for all subtree nodes) and subtotal spend. Emit managers only where spend minus budget is greater than {t} cents, and return signed overrun as well. Do not multiply budgets by number of entries."
            sql=q+f"\nSELECT id,budget_cents,spent_cents,spent_cents-budget_cents AS overrun_cents FROM totals WHERE EXISTS (SELECT 1 FROM team t WHERE t.parent=totals.id) AND spent_cents-budget_cents>{t} ORDER BY id;"
        return cols,1,desc,sql
    if f=='cohort':
        intro=f"At observation cutoff day {c}, a customer's first purchase is its earliest 'buy' event at or before cutoff. A customer may have multiple buy events on the same day. Days are nonnegative integer days from study start. Events of kind 'view' do not count as purchases."
        first=f"WITH first AS (SELECT account_id,MIN(day) AS first_day FROM event WHERE kind='buy' AND day<={c} GROUP BY account_id)"
        if l==0:
            cols=['account_id','first_day'];desc=intro+" Return each customer with a purchase and its first purchase day."
            sql=first+"\nSELECT account_id,first_day FROM first ORDER BY account_id;"
            return cols,1,desc,sql
        w=p['window'];q=first+f""",
per AS (SELECT f.account_id,f.first_day,MAX(CASE WHEN e.kind='buy' AND e.day>f.first_day THEN 1 ELSE 0 END) AS repeated,
SUM(CASE WHEN e.kind IN ('buy','refund') THEN e.signed_cents ELSE 0 END) AS net
FROM first f JOIN event e ON e.account_id=f.account_id AND e.day BETWEEN f.first_day AND f.first_day+{w}
WHERE f.first_day<={c}-{w} GROUP BY f.account_id,f.first_day)"""
        extra=f" Restrict to fully observed accounts: first purchase day + {w} <= cutoff. Cohort week = integer floor(first purchase day / 7). Mark repeat if any buy on a strictly later day up to and including first+{w}; same-day buys do not count as repeat."
        if l==1:
            cols=['cohort_week','customer_count','repeat_count'];desc=intro+extra+" For each populated cohort week, count eligible distinct customers and repeat customers."
            sql=q+"\nSELECT first_day/7 AS cohort_week,COUNT(*) AS customer_count,SUM(repeated) AS repeat_count FROM per GROUP BY cohort_week ORDER BY cohort_week;"
            return cols,1,desc,sql
        cols=['plan','cohort_week','customer_count','repeat_count','net_cents'];desc=intro+extra+f" Per account compute net signed cents from buy and refund events between first day and first+{w}, inclusive. Group by account.plan and cohort_week, count eligible and repeating customers, sum account net. Sort by plan then week."
        sql=q+"\nSELECT a.plan,p.first_day/7 AS cohort_week,COUNT(*) AS customer_count,SUM(p.repeated) AS repeat_count,SUM(p.net) AS net_cents FROM per p JOIN account a ON a.id=p.account_id GROUP BY a.plan,cohort_week ORDER BY a.plan,cohort_week;"
        return cols,2,desc,sql
    raise ValueError(f)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,s,mode=0o600):
    path.write_text(s,encoding='utf-8');path.chmod(mode)

SOLVE='''#!/bin/sh
set -eu
dst="${SQL_APP_DIR:-/app}"
src="${SQL_SOLUTION_DIR:-/solution}"
cp "$src/reference.sql" "$dst/query.sql"
'''
TEST='''#!/bin/sh
set -eu
app="${SQL_APP_DIR:-/app}"
tests="${SQL_TEST_DIR:-/tests}"
logs="${SQL_LOGS_DIR:-/logs/verifier}"
mkdir -p "$logs"
printf '0\\n' > "$logs/reward.txt"
# Separate verifier gets only query.sql from agent; fixture is pristine.
python3 "$tests/grader.py" --query "$app/query.sql" --public "$app/input.db" --tests "$tests" --reward "$logs/reward.txt"
'''
DOCKER='''FROM python:3.11-slim-bookworm
WORKDIR /app
COPY input.db schema.sql /app/
'''
def generate(out):
    assert not out.exists(), 'refusing overwrite'
    out.mkdir(mode=0o700)
    manifest=[]; seen_prompts=set();seen_queries=set(); seen_fixtures=set()
    for fi,f in enumerate(FAMILIES):
        for i in range(10):
            level=0 if i<4 else (1 if i<7 else 2)
            p=params(f,i,level);cols,sort_keys,desc,sql=contract(f,level,p)
            name=f"sql-{f}-{i+1:02d}";t=out/name;t.mkdir()
            for folder in ('environment','solution','tests'):(t/folder).mkdir()
            difficulty=['easy','medium','hard'][level]
            prompt=f"# {name}: {difficulty} synthetic business analysis\n\n{desc}\n\n"
            prompt+="The SQLite database is /app/input.db. The schema is also in /app/schema.sql:\n\n"
            prompt+='~~~sql\n'+SCHEMAS[f]+'\n~~~\n\n'
            prompt+="Create /app/query.sql containing exactly one read-only SQLite SELECT statement (WITH allowed). Your query must be data-driven and run unchanged on other private databases with this exact schema and business rules. It must return these column names in this order: "+", ".join(cols)+". Return rows sorted ascending by "+", ".join(cols[:sort_keys])+". Use exact integer arithmetic; return SQL NULL only where specified, and no other output files are required. SQLite's aggregate and window functions are available. Do not alter the database.\n"
            assert prompt not in seen_prompts and sql not in seen_queries
            seen_prompts.add(prompt);seen_queries.add(sql)
            write(t/'instruction.md',prompt)
            config=f'''schema_version = "1.4"
artifacts = ["/app/query.sql"]

[metadata]
category = "sql-analytics"
family = "{f}"
difficulty = "{difficulty}"
variant = {i+1}

[verifier]
timeout_sec = 30.0
environment_mode = "separate"
network_mode = "no-network"

[agent]
timeout_sec = 300.0

[environment]
cpus = 1
memory_mb = 512
storage_mb = 1024
network_mode = "no-network"
'''
            write(t/'task.toml',config);write(t/'environment'/'Dockerfile',DOCKER)
            write(t/'environment'/'schema.sql',SCHEMAS[f]+'\n')
            write(t/'solution'/'solve.sh',SOLVE,0o700)
            write(t/'solution'/'reference.sql',sql+'\n')
            write(t/'tests'/'test.sh',TEST,0o700)
            for mod in ('grader.py','oracle.py'):shutil.copyfile(ROOT/mod,t/'tests'/mod)
            # Fixed disjoint blocks, not derived from publicly visible DB.
            seeds=[210000+fi*100+i,510000+fi*100+i,710000+fi*100+i,910000+fi*100+i]
            paths=[t/'environment'/'input.db']+[t/'tests'/f'holdout-{n}.db' for n in range(1,4)]
            filemeta=[]
            for path,seed in zip(paths,seeds):
                counts=fixture(path,f,seed);d=sha(path)
                assert d not in seen_fixtures, 'duplicate fixture bytes'
                seen_fixtures.add(d);filemeta.append({'name':path.name,'sha256':d,'row_counts':counts})
            spec={'family':f,'level':level,'params':p,'columns':cols,'sort_keys':sort_keys,'files':filemeta}
            write(t/'tests'/'spec.json',json.dumps(spec,sort_keys=True,indent=2)+'\n')
            refs=[expected(path,spec) for path in paths]
            # All panels must have nonempty task answer, and public-only literals must fail heldouts.
            assert all(refs), ('empty reference',name,[len(x) for x in refs])
            assert all(not strict_equal(refs[0],h) for h in refs[1:]), ('weak hidden panel',name)
            for path,ref in zip(paths,refs):
                got=safe_query(path,sql,cols)
                assert strict_equal(got,ref), ('SQL/oracle mismatch',name,path.name,got[:3],ref[:3])
            hashes={str(x.relative_to(t)):sha(x) for x in sorted(t.rglob('*')) if x.is_file()}
            manifest.append({'id':name,'family':f,'difficulty':difficulty,'variant':i+1,'public_seed':seeds[0],'private_seeds':seeds[1:],'fixture_panel':filemeta,'oracle_rows':[len(h) for h in refs],'files':hashes})
    write(out/'manifest.json',json.dumps({'schema':'private-sql-rl-v1','counts':{'tasks':60,'families':6,'fixtures':240},'tasks':manifest},sort_keys=True,indent=2)+'\n')
    print('GENERATION PASS: 60 tasks, 6 families, 240 independent fixture comparisons')
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default=str(ROOT/'tasks-v1'));args=p.parse_args()
    dest=Path(args.out).resolve()
    if not dest.is_relative_to(ROOT):raise ValueError('destination must remain under private SQL root')
    generate(dest)

