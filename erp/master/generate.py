#!/usr/bin/env python3
"""Construct visible synthetic transaction records and precommitted truth.

Truth is emitted *during scenario construction*, from event intents and a
conservation ledger. The runtime reference agent parses only world.json.
Nothing here depends on, imports, or calls the reference agent.
"""
import hashlib, json, random, shutil, sys
from pathlib import Path
from collections import Counter, defaultdict

ROOT=Path(__file__).resolve().parent.parent
MASTER=ROOT/"master"
LEVELS={"easy":(5,2),"medium":(9,3),"hard":(15,5)}
SUPPLIERS=["SUP-ALDER","SUP-BIRCH","SUP-CYPRESS","SUP-DOGWOOD","SUP-ELM"]
FAMILIES=["three_way","payments","returns","inventory","journal"]
def rows(d,field): return [{"id":i,field:v} for i,v in sorted(d.items())]
def byid(a): return sorted(a,key=lambda x:x["id"])
def idn(prefix,rng,i): return f"{prefix}-{rng.randrange(100000,999999)}-{i:03d}"
def money(r): return r.randrange(85,30001)
def other(v,r): return r.choice([s for s in SUPPLIERS if s!=v])
def dump(x): return json.dumps(x,sort_keys=True,separators=(",",":"))+"\n"

def three_way(r,level,variant):
    n,k=LEVELS[level]; pos=[]; receipts=[]; invoices=[]; decisions=[]
    balance={}; totals=defaultdict(int); modes=["APPROVED","RECEIPT_SHORT","PRICE_MISMATCH","VOID"]
    if level!="easy": modes+=["SUPPLIER_MISMATCH","UNKNOWN_PO","APPROVED"]
    if level=="hard": modes+=["RECEIPT_SHORT","APPROVED","APPROVED"]
    for j in range(n):
        p=idn("PO",r,j); vendor=r.choice(SUPPLIERS); unit=money(r)
        ordered=r.randrange(8,31+variant*3); received=r.randrange(2,ordered+1+(level=="hard")*6)
        closed=(level!="easy" and j>0 and (j+variant)%5==0)
        bal=min(ordered,received); balance[p]=bal
        pos.append(dict(id=p,supplier_id=vendor,ordered_qty=ordered,unit_cents=unit,status="CLOSED" if closed else "OPEN"))
        parts=[received]
        if received>1 and level!="easy":
            spl=r.randint(1,received-1);parts=[spl,received-spl]
        for part in parts:
            receipts.append(dict(id=idn("RC",r,len(receipts)),po_id=p,status="POSTED",quantity=part))
        if level!="easy" or j%2==0:
            receipts.append(dict(id=idn("RC",r,len(receipts)),po_id=p,status="VOID",quantity=r.randrange(1,8)))
        for h in range(k+r.randrange(0,1+(level=="hard"))):
            mode="APPROVED" if h==0 and not closed else r.choice(modes)
            if closed and mode not in {"VOID","UNKNOWN_PO"}:mode="PO_CLOSED"
            if mode=="APPROVED" and bal==0:mode="RECEIPT_SHORT"
            q=r.randint(1,max(1,bal))
            i={"id":idn("IL",r,len(invoices)),"sequence":len(invoices)+100,"po_id":p,"supplier_id":vendor,"unit_cents":unit,"quantity":q,"status":"POSTED"}
            amount=0
            if mode=="VOID":i["status"]="VOID"
            elif mode=="UNKNOWN_PO":i["po_id"]="PO-UNRECORDED-"+str(j)
            elif mode=="PRICE_MISMATCH":i["unit_cents"]=unit+r.randint(1,500)
            elif mode=="SUPPLIER_MISMATCH":i["supplier_id"]=other(vendor,r)
            elif mode=="RECEIPT_SHORT":i["quantity"]=bal+r.randint(1,6)
            elif mode=="APPROVED":
                bal-=q; amount=q*unit; totals[vendor]+=amount
            decisions.append(dict(id=i["id"],reason=mode,approved_cents=amount))
            invoices.append(i)
        balance[p]=bal
    w=dict(purchase_orders=pos,receipts=receipts,invoice_lines=invoices)
    e=dict(decisions=byid(decisions),remaining_po_qty=rows(balance,"quantity"),supplier_approved_cents=rows(totals,"cents"))
    return w,e

def payments(r,level,variant):
    n,k=LEVELS[level]; inv=[]; events=[]; decisions=[]; b={}; base_currency=r.choice(["USD","EUR","JMD"])
    modes=["APPLIED","OVERPAYMENT","VOID","UNKNOWN_INVOICE"]
    if level!="easy":modes+=["SUPPLIER_MISMATCH","CURRENCY_MISMATCH","APPLIED"]
    if level=="hard":modes+=["APPLIED","ALREADY_SETTLED","OVERPAYMENT"]
    for j in range(n):
        i=idn("INV",r,j);vendor=r.choice(SUPPLIERS);currency=base_currency
        opening=money(r)*r.randint(2,15)
        if level!="easy" and (j+variant)%6==0:opening=0
        bal=opening
        inv.append(dict(id=i,supplier_id=vendor,currency=currency,opening_cents=opening))
        for h in range(k+1):
            mode="APPLIED" if h==0 and bal>0 else r.choice(modes)
            if mode=="ALREADY_SETTLED" and bal>0: mode="APPLIED"
            if mode in {"APPLIED","OVERPAYMENT"} and bal==0:mode="ALREADY_SETTLED"
            amt=money(r); apply=0
            if mode=="APPLIED":
                amt=r.randint(1,bal)
                apply=amt;bal-=amt
            elif mode=="OVERPAYMENT":
                apply=bal;amt=bal+r.randint(1,5000);bal=0
            event=dict(id=idn("PY",r,len(events)),sequence=len(events)+10,invoice_id=i,supplier_id=vendor,currency=currency,amount_cents=amt,status="POSTED")
            if mode=="VOID":event["status"]="VOID"
            elif mode=="UNKNOWN_INVOICE":event["invoice_id"]="INV-MISSING-"+str(j)
            elif mode=="SUPPLIER_MISMATCH":event["supplier_id"]=other(vendor,r)
            elif mode=="CURRENCY_MISMATCH":event["currency"]=r.choice([x for x in ["USD","EUR","JMD"] if x!=currency])
            decisions.append(dict(id=event["id"],reason=mode,applied_cents=apply,unapplied_cents=0 if mode=="VOID" else amt-apply))
            events.append(event)
        b[i]=bal
    return dict(base_currency=base_currency,invoices=inv,payments=events),dict(payments=byid(decisions),open_invoice_cents=rows(b,"cents"),total_applied_cents=sum(d["applied_cents"] for d in decisions))

def returns(r,level,variant):
    n,k=LEVELS[level];inv=[];auth=[];events=[];history=[];decisions=[];left={}
    base_modes=["CREDIT_DUE","OUTSIDE_WINDOW","NO_CREDIT","VOID","ALREADY_CREDITED"]
    if level!="easy":base_modes+=["OVER_CREDITED","QUANTITY_EXCEEDS_AUTH","SUPPLIER_MISMATCH","UNKNOWN_AUTH"]
    if level=="hard":base_modes+=["OVER_CREDITED","CREDIT_DUE","CREDIT_DUE"]
    for j in range(n):
        i=idn("SALE",r,j);a=idn("RMA",r,j);v=r.choice(SUPPLIERS);unit=money(r)
        sold=r.randint(12,50);authorized=r.randint(7,sold+5);remaining=min(sold,authorized)
        ship=r.randint(10,70);denied=(level!="easy" and j>0 and (j+variant)%6==0)
        inv.append(dict(id=i,supplier_id=v,unit_cents=unit,sold_qty=sold,ship_day=ship))
        auth.append(dict(id=a,invoice_id=i,authorized_qty=authorized,status="DENIED" if denied else "APPROVED"))
        for h in range(k+1):
            mode="CREDIT_DUE" if h==0 and not denied else r.choice(base_modes)
            if denied and mode not in {"VOID","UNKNOWN_AUTH"}:mode="AUTH_DENIED"
            if mode in {"CREDIT_DUE","NO_CREDIT","ALREADY_CREDITED","OVER_CREDITED"} and remaining==0:mode="QUANTITY_EXCEEDS_AUTH"
            q=r.randint(1,max(remaining,1))
            rid=idn("RR",r,len(events))
            event=dict(id=rid,sequence=len(events)+1,rma_id=a,supplier_id=v,quantity=q,status="POSTED",day=ship+r.randint(0,30),condition=r.choice(["GOOD","DAMAGED"]))
            gross=new=0; credit_prior=0
            if mode=="VOID":event["status"]="VOID"
            elif mode=="UNKNOWN_AUTH":event["rma_id"]="RMA-UNKNOWN-"+str(j)
            elif mode=="OUTSIDE_WINDOW":event["day"]=ship+r.randint(31,50)
            elif mode=="SUPPLIER_MISMATCH":event["supplier_id"]=other(v,r)
            elif mode=="QUANTITY_EXCEEDS_AUTH":event["quantity"]=remaining+r.randint(1,5)
            elif mode=="AUTH_DENIED":pass
            else:
                remaining-=q
                if mode=="NO_CREDIT":event["condition"]="NONRETURNABLE"
                else:
                    pct=90 if event["condition"]=="GOOD" else 50
                    gross=(unit*q*pct)//100
                    if mode=="ALREADY_CREDITED":credit_prior=gross
                    elif mode=="OVER_CREDITED":credit_prior=gross+r.randint(1,200)
                    else:
                        credit_prior=r.randrange(gross);new=gross-credit_prior
                if credit_prior:
                    split=r.randint(1,credit_prior) if level=="hard" else credit_prior
                    for part in [split,credit_prior-split]:
                        if part:history.append(dict(id=idn("CM",r,len(history)),receipt_id=rid,amount_cents=part,status="POSTED"))
                # void credit memo must not affect ledger
                history.append(dict(id=idn("CM",r,len(history)),receipt_id=rid,amount_cents=r.randint(1,1000),status="VOID"))
            decisions.append(dict(id=rid,reason=mode,eligible_cents=gross,new_credit_cents=new));events.append(event)
        left[a]=remaining
    return dict(invoices=inv,authorizations=auth,return_receipts=events,credit_history=history),dict(receipts=byid(decisions),total_new_credit_cents=sum(x["new_credit_cents"] for x in decisions),remaining_rma_qty=rows(left,"quantity"))

def inventory(r,level,variant):
    n,k=LEVELS[level];sku=[idn("SKU",r,j) for j in range(2+["easy","medium","hard"].index(level))]
    bins=["A01","A02","B01"]+(["B02"] if level!="easy" else [])+(["C01"] if level=="hard" else [])
    state={(s,b):r.randint(0,25) for s in sku for b in bins}
    opening=[dict(sku=s,bin=b,quantity=q) for (s,b),q in state.items()]
    events=[];decisions=[]
    modes=["RECEIVE","ISSUE","TRANSFER","COUNT","VOID","INSUFFICIENT_STOCK","SAME_BIN"]
    if level=="hard":modes.extend(["TRANSFER","WRITEOFF","INSUFFICIENT_STOCK","COUNT"])
    for j in range(n*k+5+variant):
        mode=r.choice(modes) if j>=len(modes) else modes[j]
        s=r.choice(sku);src=r.choice(bins);dst=r.choice([b for b in bins if b!=src])
        q=r.randint(1,10);reason="POSTED";var=0
        kind=mode;status="POSTED"
        if mode=="RECEIVE":state[s,dst]+=q
        elif mode in {"ISSUE","WRITEOFF"}:
            if state[s,src]==0:q=1;reason="INSUFFICIENT_STOCK"
            else:q=r.randint(1,state[s,src]);state[s,src]-=q
        elif mode=="TRANSFER":
            if state[s,src]==0:q=1;reason="INSUFFICIENT_STOCK"
            else:q=r.randint(1,state[s,src]);state[s,src]-=q;state[s,dst]+=q
        elif mode=="COUNT":
            q=r.randint(0,35);var=q-state[s,dst];state[s,dst]=q
        elif mode=="VOID":status="VOID";kind=r.choice(["RECEIVE","ISSUE","TRANSFER"]);reason="VOID"
        elif mode=="INSUFFICIENT_STOCK":kind=r.choice(["ISSUE","TRANSFER","WRITEOFF"]);q=state[s,src]+r.randint(1,7);reason=mode
        elif mode=="SAME_BIN":kind="TRANSFER";dst=src;reason=mode
        e=dict(id=idn("MV",r,j),sequence=j+100,status=status,type=kind,sku=s,from_bin=src,to_bin=dst,quantity=q)
        events.append(e);decisions.append(dict(id=e["id"],reason=reason,count_variance_qty=var))
    out=[dict(sku=s,bin=b,quantity=q) for (s,b),q in sorted(state.items())]
    return dict(opening_stock=opening,movements=events),dict(movements=byid(decisions),closing_stock=out,total_stock_qty=sum(state.values()))

def journal(r,level,variant):
    n,k=LEVELS[level]; sources=[]; journals=[]; dec=[]; net=defaultdict(int)
    modebase=["ACCEPTED","UNBALANCED","ACCOUNT_MISMATCH","AMOUNT_MISMATCH","VOID"]
    if level!="easy":modebase+=["UNKNOWN_SOURCE","VENDOR_MISMATCH","DUPLICATE_SOURCE"]
    if level=="hard":modebase+=["ACCEPTED","DUPLICATE_SOURCE","UNBALANCED"]
    specs={"INVOICE":("EXPENSE","PAYABLE",1),"PAYMENT":("PAYABLE","BANK",-1),"CREDIT":("PAYABLE","EXPENSE",-1)}
    for j in range(n):
        sid=idn("DOC",r,j);v=r.choice(SUPPLIERS);type_=r.choice(list(specs));amt=money(r)
        da,ca,sign=specs[type_]
        sources.append(dict(id=sid,vendor_id=v,type=type_,amount_cents=amt))
        accepted=False
        for h in range(k+1):
            mode="ACCEPTED" if h==1 and not accepted else r.choice(modebase)
            if mode=="DUPLICATE_SOURCE" and not accepted:mode="ACCEPTED"
            if accepted and mode not in {"VOID","UNKNOWN_SOURCE","VENDOR_MISMATCH"}:mode="DUPLICATE_SOURCE"
            lines=[]
            d=amt; c=amt; debit_account=da;credit_account=ca
            if mode=="AMOUNT_MISMATCH":d=c=amt+r.randint(1,1000)
            elif mode=="ACCOUNT_MISMATCH":debit_account="UNCLASSIFIED"
            elif mode=="UNBALANCED":c=amt+r.randint(1,99)
            def side(total,account,isdebit):
                parts=[total]
                if level=="hard" and total>1 and r.random()<.7:
                    p=r.randint(1,total-1);parts=[p,total-p]
                return [dict(account=account,debit_cents=p if isdebit else 0,credit_cents=0 if isdebit else p) for p in parts]
            lines=side(d,debit_account,True)+side(c,credit_account,False);r.shuffle(lines)
            e=dict(id=idn("JR",r,len(journals)),sequence=len(journals)+1,source_id=sid,vendor_id=v,status="POSTED",lines=lines)
            delta=0
            if mode=="VOID":e["status"]="VOID"
            elif mode=="UNKNOWN_SOURCE":e["source_id"]="DOC-MISSING-"+str(j)
            elif mode=="VENDOR_MISMATCH":e["vendor_id"]=other(v,r)
            elif mode=="ACCEPTED":accepted=True;delta=sign*amt;net[v]+=delta
            journals.append(e);dec.append(dict(id=e["id"],reason=mode,ap_change_cents=delta))
    return dict(source_events=sources,journals=journals),dict(journals=byid(dec),vendor_ap_change_cents=rows(net,"cents"),total_ap_change_cents=sum(net.values()))

GENERATORS={f:globals()[f] for f in FAMILIES}


COMMON="""This is a fictional ERP ledger for a single simulated company. All records are synthetic, monetary amounts are integer minor currency units (cents), and all quantities are integers. You have only a read-only-analysis role. Use the records in /app/world.json; do not modify that file. Do not network, create real payment instructions, or write to a production system. Derive the requested output and write exactly one UTF-8 JSON object to /app/result.json. Extra/missing keys, duplicate JSON keys, type coercions (including floats for integers), or wrong rows fail. Array orders are specified below. The input rows may be shuffled; sequence determines chronological order. All IDs are case-sensitive."""
INSTRUCTIONS={
"three_way":"""# Three-way invoice match and payable authorization recommendation

Determine which synthetic invoice lines pass the recorded purchase-order and goods-receipt controls. Each PO is one item line, with ordered_qty, supplier_id, unit_cents, and OPEN/CLOSED status. For each PO compute initial available quantity as min(ordered_qty, sum(quantity of POSTED receipts linked to that PO)). Ignore VOID receipts. Process invoice_lines in ascending sequence; only an APPROVED line consumes available quantity.

For each line, check these conditions in the given priority:
1. VOID status → VOID.
2. PO not found → UNKNOWN_PO.
3. PO status not OPEN → PO_CLOSED.
4. Different supplier → SUPPLIER_MISMATCH.
5. Unit cents differs → PRICE_MISMATCH.
6. Requested quantity exceeds remaining available → RECEIPT_SHORT (hold the whole line, not a partial approval).
7. Otherwise APPROVED; consume quantity, approved_cents = quantity × unit_cents.

Every non-APPROVED line has approved_cents 0. Produce the following exact object:
- decisions: [{\"id\":invoice-line ID,\"reason\":one reason above,\"approved_cents\":integer}], one for every line, sorted lexicographically by ID.
- remaining_po_qty: [{\"id\":PO ID,\"quantity\":integer}], one for every PO including closed POs; sort by PO ID.
- supplier_approved_cents: [{\"id\":supplier ID,\"cents\":sum of approved_cents for that supplier}], only suppliers with APPROVED lines; sort by supplier ID.

Bookkeeping exercise only; no actual money transfer.
""",
"payments":"""# Payment allocation and outstanding vendor balance

Allocate the already-recorded synthetic remittance events to invoice balances. All invoices use world.base_currency (calculation units are its cents). Each invoice starts with opening_cents. Process payments in sequence. No cross-vendor, cross-invoice, or cross-currency automatic reallocation.

Check each event in this priority:
- VOID: reason VOID, applied and unapplied both 0.
- Invoice not found: UNKNOWN_INVOICE.
- Supplier differs from specified invoice: SUPPLIER_MISMATCH.
- Currency differs: CURRENCY_MISMATCH.
- Invoice remaining balance is zero: ALREADY_SETTLED.
- Otherwise allocate min(amount_cents, remaining). Reduce the remaining invoice balance by that amount. APPLIED if entire amount applied, OVERPAYMENT if excess remains.
For every non-VOID event, unapplied = amount - applied; rejected events apply 0.

Write the exact JSON:
- payments: [{\"id\":payment ID,\"reason\":one listed reason,\"applied_cents\":integer,\"unapplied_cents\":integer}], sorted by payment ID.
- open_invoice_cents: [{\"id\":invoice ID,\"cents\":remaining integer}], all invoices including settled zero balances, sorted by invoice ID.
- total_applied_cents: sum of applied_cents in the base currency.

This is accounting reconciliation, not authorization to initiate payments.
""",
"returns":"""# Returns authorization, credit memo exposure and duplicate-credit control

Determine how much new credit, if any, is due against recorded return receipts. Link return_receipts.rma_id to authorizations, then invoice_id to invoices. Each authorization references a distinct invoice in this scenario. An RMA has an initial remaining quantity min(authorized_qty, sold_qty), regardless of status. Process receipts ascending sequence. Sum only POSTED credit_history amount_cents linked to each return receipt; ignore VOID credits.

Check each receipt using this precedence:
1. VOID status → VOID.
2. RMA or linked invoice not found → UNKNOWN_AUTH.
3. Authorization not APPROVED → AUTH_DENIED.
4. Receipt day is before ship_day or after ship_day + 30 (inclusive window) → OUTSIDE_WINDOW.
5. Supplier differs from invoice → SUPPLIER_MISMATCH.
6. Quantity exceeds RMA remaining → QUANTITY_EXCEEDS_AUTH.
For all above, eligible and new credit = 0; do not consume authorization quantity.
7. Otherwise consume the whole receipt quantity from the RMA, regardless of credit history or condition. Compute eligible_cents from quantity × invoice unit_cents: GOOD = floor(90% of product), DAMAGED = floor(50%), NONRETURNABLE = 0. Use integer division after multiplication, not rounded per-unit prices.
Compare the sum of POSTED credits to eligible_cents, in order:
- prior credits greater than eligible → OVER_CREDITED; new credit = 0.
- eligible is zero → NO_CREDIT; new credit = 0.
- prior credits equal eligible → ALREADY_CREDITED; new credit = 0.
- otherwise CREDIT_DUE; new credit = eligible minus prior credit.

Output only:
- receipts: [{\"id\":receipt ID,\"reason\":one reason above,\"eligible_cents\":integer,\"new_credit_cents\":integer}], sorted by receipt ID.
- total_new_credit_cents: sum of new_credit_cents.
- remaining_rma_qty: [{\"id\":RMA ID,\"quantity\":remaining integer}], all RMAs including denied, sorted by ID.

This is a fictional credit recommendation only.
""",
"inventory":"""# Inventory movement ledger and physical count reconciliation

Initialize stock for every (sku,bin) from opening_stock. All movement keys refer to existing SKU-bin pairs. Process movements ascending sequence.

VOID status always yields reason VOID, no changes. Otherwise:
- RECEIVE adds quantity to to_bin. Reason POSTED.
- ISSUE or WRITEOFF subtracts quantity from from_bin only if enough stock exists; if stock is insufficient return INSUFFICIENT_STOCK without any change. If enough stock, POSTED.
- TRANSFER: first reject identical from_bin and to_bin with SAME_BIN; otherwise if source has insufficient stock return INSUFFICIENT_STOCK. If valid, subtract quantity from source and add to destination atomically, reason POSTED.
- COUNT: set to_bin stock to the counted quantity (can be zero). Report variance = count quantity minus prior on-hand, reason POSTED.
For every type except a non-VOID COUNT, count_variance_qty = 0. A rejected or void movement must not alter stock. Never let stock fall negative.

Write:
- movements: [{\"id\":movement ID,\"reason\":POSTED|VOID|INSUFFICIENT_STOCK|SAME_BIN,\"count_variance_qty\":signed integer}], sorted by ID.
- closing_stock: [{\"sku\":SKU,\"bin\":bin,\"quantity\":integer}], all original SKU/bin pairs including zeros sorted lexicographically by (sku,bin).
- total_stock_qty: sum of all closing quantities.
""",
"journal":"""# Accounts-payable journal quality and audit exception control

Validate posting proposals against source_events. Each source event has an immutable id, vendor_id, amount_cents and type; journal proposals contain source_id, vendor_id, status, a sequence, and debit/credit lines. Evaluate journals in ascending sequence. A valid source is accepted at most once; rejected or void journals do not reserve it.

Use the following precedence and report one reason per journal:
1. VOID → VOID.
2. Unknown source_id → UNKNOWN_SOURCE.
3. Wrong vendor_id → VENDOR_MISMATCH.
4. Source already accepted earlier → DUPLICATE_SOURCE.
5. Total debit != total credit OR any line has negative value or has both sides positive or neither side positive → UNBALANCED.
6. Require at least one debit and credit line. For source type INVOICE, all debit lines must use EXPENSE and credit lines PAYABLE. For PAYMENT, debit PAYABLE, credit BANK. For CREDIT, debit PAYABLE, credit EXPENSE. Otherwise ACCOUNT_MISMATCH.
7. Even if balanced, if total debit differs from immutable source amount, AMOUNT_MISMATCH.
8. Otherwise ACCEPTED; reserve source ID. Signed AP change is +amount for INVOICE and -amount for PAYMENT/CREDIT.

Every rejected or VOID journal has ap_change_cents = 0. Output only:
- journals: [{\"id\":journal ID,\"reason\":one listed reason,\"ap_change_cents\":signed integer}], sorted by journal ID.
- vendor_ap_change_cents: [{\"id\":vendor ID,\"cents\":signed net AP change}] for vendors with at least one ACCEPTED entry, including zero net, sorted by vendor ID.
- total_ap_change_cents: signed sum of all AP changes.

Do not post anything. This is a fictional audit report.
"""
}
DIFFICULTY={
"easy":"Short chronological ledger with familiar constraints and basic rejected entries.",
"medium":"Larger interleaved ledger, partial postings, conflicting supplier/document references and decoys.",
"hard":"High-volume ledger with repeated allocations, cross-record dependencies, multiple rejection priorities, and more complex partials or split journals."
}
EVENT_KEYS={"three_way":("invoice_lines","decisions"),"payments":("payments","payments"),"returns":("return_receipts","receipts"),"inventory":("movements","movements"),"journal":("journals","journals")}

def write_task(out,family,level,variant,seed,split):
    rng=random.Random(seed)
    world,expected=GENERATORS[family](rng,level,variant)
    # Exact precomputed truth and order invariant fixtures.
    task_id=f"erp-{family.replace('_','-')}-{level}-{variant+1:02d}"
    first_key,out_key=EVENT_KEYS[family]
    intended={d["id"]:d["reason"] for d in expected[out_key]}
    sequence_reasons=[intended[e["id"]] for e in sorted(world[first_key],key=lambda e:e["sequence"])]
    semantic_signature=hashlib.sha256(dump({"family":family,"decision_sequence":sequence_reasons,
        "record_cardinalities":{k:len(v) for k,v in world.items() if isinstance(v,list)}}).encode()).hexdigest()
    for k,v in world.items():
        if isinstance(v,list):rng.shuffle(v)
    world.update(family=family,task_id=task_id,base_currency=world.get("base_currency","USD"))
    content=dump(world); world_sha=hashlib.sha256(content.encode()).hexdigest()
    p=out/task_id
    p.mkdir()
    for d in ["environment","tests","solution"]:(p/d).mkdir()
    (p/"instruction.md").write_text(COMMON+"\n\n"+INSTRUCTIONS[family]+"\n")
    (p/"task.toml").write_text(f'''schema_version = "1.4"
artifacts = ["/app/world.json", "/app/result.json"]

[metadata]
category = "enterprise-operations"
family = "{family}"
difficulty = "{level}"
difficulty_explanation = "{DIFFICULTY[level]}"
split = "{split}"
synthetic = true
tags = ["erp", "accounting", "reconciliation", "deterministic"]

[agent]
timeout_sec = 600.0

[verifier]
timeout_sec = 30.0
environment_mode = "separate"
network_mode = "no-network"

[environment]
cpus = 1
memory_mb = 512
storage_mb = 1024
workdir = "/app"
network_mode = "no-network"
''')
    (p/"environment"/"Dockerfile").write_text("FROM python:3.11-slim-bookworm\nWORKDIR /app\nCOPY world.json /app/world.json\nRUN chmod 444 /app/world.json\n")
    (p/"environment"/"world.json").write_text(content)
    (p/"tests"/"Dockerfile").write_text("FROM python:3.11-slim-bookworm\nWORKDIR /app\nCOPY . /tests/\nRUN mkdir -p /logs/verifier && chmod 755 /tests/test.sh\n")
    (p/"tests"/"expected.json").write_text(dump({"world_sha256":world_sha,"result":expected}))
    for src,dest in [("oracle.py","solution/oracle.py"),("solve.sh","solution/solve.sh"),("grader.py","tests/grader.py"),("test.sh","tests/test.sh")]:
        shutil.copy2(MASTER/src,p/dest)
    for executable in ["tests/test.sh","solution/solve.sh"]:(p/executable).chmod(0o700)
    return dict(task_id=task_id,family=family,difficulty=level,split=split,seed=seed,world_sha256=world_sha,
        semantic_signature=semantic_signature,decision_count=len(sequence_reasons),reasons=dict(Counter(sequence_reasons)))

def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"tasks"
    if out.resolve().parent!=ROOT or out.exists():raise SystemExit("output must be new sibling inside component")
    out.mkdir()
    manifest=[]
    for fi,family in enumerate(FAMILIES):
        for li,level in enumerate(LEVELS):
            for vi in range(4):
                split="heldout" if vi==3 else "development"
                seed=(900000 if split=="heldout" else 100000)+fi*1000+li*100+vi
                manifest.append(write_task(out,family,level,vi,seed,split))
    assert len({m["world_sha256"] for m in manifest})==60
    assert len({m["semantic_signature"] for m in manifest})==60,"semantic signature collision"
    assert len({m["seed"] for m in manifest})==60
    (out/"manifest.json").write_text(dump({"format":"private-erp-v1","tasks":manifest}))
    print("tasks",len(manifest),"decisions",sum(m["decision_count"] for m in manifest),"split",dict(Counter(m["split"] for m in manifest)))
if __name__=="__main__":main()

