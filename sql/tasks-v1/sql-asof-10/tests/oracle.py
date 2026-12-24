"""Independent business-logic oracle. Only accessible to isolated verifier."""
from collections import defaultdict
import sqlite3
from pathlib import Path

def read(db, table):
    with sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro&immutable=1",uri=True) as conn:
        conn.row_factory=sqlite3.Row
        return [dict(r) for r in conn.execute('SELECT * FROM "'+table+'"')]

def eligible_revisions(rows, key, day, tiebreak, cutoff):
    latest={}
    for r in rows:
        if r[day]>cutoff: continue
        k=r[key]
        if k not in latest or (r[day],r[tiebreak])>(latest[k][day],latest[k][tiebreak]):
            latest[k]=r
    return latest

def expected(db, spec):
    f=spec['family']; level=spec['level']; p=spec['params']; cutoff=p['cutoff']
    out=[]
    if f=='orders':
        customers={x['id']:x for x in read(db,'customer')}
        orders=eligible_revisions(read(db,'order_rev'),'order_id','day','revision_id',cutoff)
        paid=defaultdict(int)
        for x in read(db,'payment'):
            if x['day']<=cutoff and x['cleared']==1: paid[x['order_id']]+=x['signed_cents']
        grouped=defaultdict(list)
        for x in orders.values():
            if x['state']!=p['state']:continue
            c=customers[x['customer_id']]
            if level==0: grouped[c['region']].append(x['gross_cents'])
            elif c['active']==1:
                if level==1: grouped[c['region']].append((x['gross_cents'],paid[x['order_id']]))
                elif x['gross_cents']-paid[x['order_id']]>p['threshold']:
                    grouped[c['segment']].append(x['gross_cents']-paid[x['order_id']])
        for k,v in grouped.items():
            if level==0:out.append((k,len(v),sum(v)))
            elif level==1:out.append((k,len(v),sum(x[0] for x in v),sum(x[1] for x in v)))
            else:out.append((k,len(v),sum(v)))
    elif f=='asof':
        items={x['sku']:x for x in read(db,'item')}
        prices=read(db,'price_rev'); sales=read(db,'sale')
        def price(sku,day):
            c=[r for r in prices if r['sku']==sku and r['effective_day']<=day]
            return max(c,key=lambda r:(r['effective_day'],r['revision_id']))['unit_cents'] if c else None
        g=defaultdict(list)
        for s in sales:
            if s['day']>cutoff:continue
            old=price(s['sku'],s['day'])
            if level==0:
                out.append((s['id'],None if old is None else old*s['qty']))
            elif level==1:
                g[items[s['sku']]['department']].append(None if old is None else old*s['qty'])
            else:
                cur=price(s['sku'],cutoff)
                if old is not None and cur is not None:g[s['region']].append((cur-old)*s['qty'])
        if level>0:
            for k,v in g.items():
                if level==1:out.append((k,len(v),sum(x for x in v if x is not None),sum(x is None for x in v)))
                else:out.append((k,len(v),sum(v)))
    elif f=='reconcile':
        invoices={x['id']:x for x in read(db,'invoice') if x['issued_day']<=cutoff}
        bank=[x for x in read(db,'bank') if x['posting_day']<=cutoff]
        if level==2:
            bank=list(eligible_revisions(bank,'event_key','posting_day','id',cutoff).values())
        paid=defaultdict(int)
        for x in bank:
            if x['status']=='posted':paid[x['invoice_ref']]+=x['signed_cents']
        balances={k:x['amt_cents']-paid[k] for k,x in invoices.items()}
        if level==0:out=[(k,v) for k,v in balances.items()]
        elif level==1:
            g=defaultdict(list)
            for k,v in balances.items():g[invoices[k]['account']].append(v)
            for k,v in g.items():out.append((k,sum(x>p['threshold'] for x in v),sum(x < -p['threshold'] for x in v),sum(v)))
        else:
            out=[('invoice',k,v) for k,v in balances.items() if abs(v)>p['threshold']]
            out += [('orphan',str(k) if k is not None else '[null]',v) for k,v in paid.items() if k not in invoices and abs(v)>p['threshold']]
    elif f=='weighted':
        rows=[x for x in read(db,'shipment') if x['day']<=cutoff]
        g=defaultdict(list)
        for x in rows:g[x['vendor'] if level<2 else (x['region'],x['vendor'])].append(x)
        for k,v in g.items():
            qty=sum(x['qty'] for x in v); good=sum(x['passed_qty'] for x in v)
            cost=sum(x['qty']*x['unit_milli'] for x in v)
            if level==0:out.append((k,qty,cost))
            elif qty>0 and qty>=p['min_qty']:
                quality=good*10000//qty
                if level==1:out.append((k,qty,quality))
                else:out.append((*k,qty,quality))
        if level==2:
            per=defaultdict(list)
            for r in out:per[r[0]].append(r)
            out=[(*r,n) for region,v in per.items() for n,r in enumerate(sorted(v,key=lambda r:(-r[3],r[1])),1) if n<=p['top_n']]
    elif f=='hierarchy':
        teams=read(db,'team'); children=defaultdict(list); byid={x['id']:x for x in teams}
        for x in teams:children[x['parent']].append(x['id'])
        own=defaultdict(int)
        for x in read(db,'entry'):
            if x['day']<=cutoff and x['status']=='posted':own[x['team_id']]+=x['amount_cents']
        def desc(node):
            result=[node]
            for child in children[node]:result+=desc(child)
            return result
        if level==0:
            for node in sorted(children[p['root']]):
                out.append((node,sum(own[x] for x in desc(node))))
        elif level==1:
            for node in byid:
                if children[node]:
                    d=desc(node)
                    out.append((node,len(d),sum(own[x] for x in d)))
        else:
            for node in byid:
                if children[node]:
                    d=desc(node); budget=sum(byid[x]['budget_cents'] for x in d); spent=sum(own[x] for x in d)
                    if spent-budget>p['threshold']:out.append((node,budget,spent,spent-budget))
    elif f=='cohort':
        accts={x['id']:x for x in read(db,'account')}; ev=defaultdict(list)
        for x in read(db,'event'):
            if x['day']<=cutoff:ev[x['account_id']].append(x)
        groups=defaultdict(list)
        for a,rows in ev.items():
            buys=sorted(x['day'] for x in rows if x['kind']=='buy')
            if not buys:continue
            first=buys[0]
            if level==0:out.append((a,first))
            elif first<=cutoff-p['window']:
                window=[r for r in rows if first<=r['day']<=first+p['window']]
                repeated=any(r['kind']=='buy' and r['day']>first for r in window)
                net=sum(r['signed_cents'] for r in window if r['kind'] in ('buy','refund'))
                key=(accts[a]['plan'],first//7) if level==2 else (first//7,)
                groups[key].append((repeated,net))
        if level>0:
            for k,v in groups.items():
                if level==1:out.append((*k,len(v),sum(r[0] for r in v)))
                else:out.append((*k,len(v),sum(r[0] for r in v),sum(r[1] for r in v)))
    else:raise ValueError(f)
    # Ordering keys are unique and have fixed scalar types per contract.
    return sorted(out,key=lambda r:r[:spec['sort_keys']])

