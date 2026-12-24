#!/usr/bin/env python3
"""Reference agent. Derive every result from world records and policy."""
import json, sys
from pathlib import Path
from collections import defaultdict

def ordered(items):
    return sorted(items, key=lambda e: e["sequence"])
def sortrows(items):
    return sorted(items, key=lambda e: e["id"])
def summary(d, name):
    return [{"id": k, name: v} for k, v in sorted(d.items())]

def three_way(w):
    pos = {p["id"]: p for p in w["purchase_orders"]}
    capacity = defaultdict(int)
    for r in w["receipts"]:
        if r["status"] == "POSTED":
            capacity[r["po_id"]] += r["quantity"]
    available = {k: min(p["ordered_qty"], capacity[k]) for k, p in pos.items()}
    results = []
    totals = defaultdict(int)
    for i in ordered(w["invoice_lines"]):
        po = pos.get(i["po_id"])
        amt = 0
        if i["status"] == "VOID": reason = "VOID"
        elif po is None: reason = "UNKNOWN_PO"
        elif po["status"] != "OPEN": reason = "PO_CLOSED"
        elif i["supplier_id"] != po["supplier_id"]: reason = "SUPPLIER_MISMATCH"
        elif i["unit_cents"] != po["unit_cents"]: reason = "PRICE_MISMATCH"
        elif i["quantity"] > available[po["id"]]: reason = "RECEIPT_SHORT"
        else:
            reason = "APPROVED"
            amt = i["unit_cents"] * i["quantity"]
            available[po["id"]] -= i["quantity"]
            totals[i["supplier_id"]] += amt
        results.append({"id":i["id"],"reason":reason,"approved_cents":amt})
    return {"decisions":sortrows(results),"remaining_po_qty":summary(available,"quantity"),"supplier_approved_cents":summary(totals,"cents")}

def payments(w):
    inv={i["id"]:i for i in w["invoices"]}
    open_cents={k:i["opening_cents"] for k,i in inv.items()}
    result=[]; total=0
    for p in ordered(w["payments"]):
        i=inv.get(p["invoice_id"])
        applied=0
        if p["status"]=="VOID": reason="VOID"; unapplied=0
        else:
            unapplied=p["amount_cents"]
            if i is None: reason="UNKNOWN_INVOICE"
            elif p["supplier_id"]!=i["supplier_id"]: reason="SUPPLIER_MISMATCH"
            elif p["currency"]!=i["currency"]: reason="CURRENCY_MISMATCH"
            elif open_cents[i["id"]]==0: reason="ALREADY_SETTLED"
            else:
                applied=min(open_cents[i["id"]],p["amount_cents"])
                open_cents[i["id"]]-=applied
                unapplied-=applied
                reason="APPLIED" if unapplied==0 else "OVERPAYMENT"
        total+=applied
        result.append({"id":p["id"],"reason":reason,"applied_cents":applied,"unapplied_cents":unapplied})
    return {"payments":sortrows(result),"open_invoice_cents":summary(open_cents,"cents"),"total_applied_cents":total}

def returns(w):
    invoices={i["id"]:i for i in w["invoices"]}
    auth={r["id"]:r for r in w["authorizations"]}
    history=defaultdict(int)
    for c in w["credit_history"]:
        if c["status"]=="POSTED": history[c["receipt_id"]]+=c["amount_cents"]
    quantity_used=defaultdict(int)
    results=[]; total=0
    for r in ordered(w["return_receipts"]):
        a=auth.get(r["rma_id"]); i=invoices.get(a["invoice_id"]) if a else None
        gross=0; credit=0
        if r["status"]=="VOID": reason="VOID"
        elif a is None or i is None: reason="UNKNOWN_AUTH"
        elif a["status"]!="APPROVED": reason="AUTH_DENIED"
        elif r["day"]>i["ship_day"]+30 or r["day"]<i["ship_day"]: reason="OUTSIDE_WINDOW"
        elif r["supplier_id"]!=i["supplier_id"]: reason="SUPPLIER_MISMATCH"
        elif r["quantity"] > min(a["authorized_qty"],i["sold_qty"])-quantity_used[a["id"]]: reason="QUANTITY_EXCEEDS_AUTH"
        else:
            quantity_used[a["id"]]+=r["quantity"]
            if r["condition"]=="GOOD":
                gross=(r["quantity"]*i["unit_cents"]*90)//100
            elif r["condition"]=="DAMAGED":
                gross=(r["quantity"]*i["unit_cents"]*50)//100
            else:
                gross=0
            prior=history[r["id"]]
            if prior>gross: reason="OVER_CREDITED"
            elif gross==0: reason="NO_CREDIT"
            elif prior==gross: reason="ALREADY_CREDITED"
            else: reason="CREDIT_DUE"; credit=gross-prior
        results.append({"id":r["id"],"reason":reason,"eligible_cents":gross,"new_credit_cents":credit})
        total+=credit
    return {"receipts":sortrows(results),"total_new_credit_cents":total,"remaining_rma_qty":summary({k:min(a["authorized_qty"],invoices[a["invoice_id"]]["sold_qty"])-quantity_used[k] for k,a in auth.items()},"quantity")}

def inventory(w):
    stock={(b["sku"],b["bin"]):b["quantity"] for b in w["opening_stock"]}
    result=[]
    for m in ordered(w["movements"]):
        src=(m["sku"],m["from_bin"]); dst=(m["sku"],m["to_bin"])
        variance=0
        if m["status"]=="VOID": reason="VOID"
        elif m["type"]=="RECEIVE":
            stock[dst]+=m["quantity"]; reason="POSTED"
        elif m["type"] in {"ISSUE","WRITEOFF"}:
            if stock[src]<m["quantity"]: reason="INSUFFICIENT_STOCK"
            else:
                stock[src]-=m["quantity"]; reason="POSTED"
        elif m["type"]=="TRANSFER":
            if src==dst: reason="SAME_BIN"
            elif stock[src]<m["quantity"]: reason="INSUFFICIENT_STOCK"
            else:
                stock[src]-=m["quantity"]; stock[dst]+=m["quantity"]; reason="POSTED"
        elif m["type"]=="COUNT":
            variance=m["quantity"]-stock[dst]; stock[dst]=m["quantity"]; reason="POSTED"
        else: raise ValueError("unknown movement")
        result.append({"id":m["id"],"reason":reason,"count_variance_qty":variance})
    closing=[{"sku":s,"bin":b,"quantity":q} for (s,b),q in sorted(stock.items())]
    return {"movements":sortrows(result),"closing_stock":closing,"total_stock_qty":sum(stock.values())}

def journal(w):
    sources={i["id"]:i for i in w["source_events"]}
    account_rule={"INVOICE":("EXPENSE","PAYABLE"),"PAYMENT":("PAYABLE","BANK"),"CREDIT":("PAYABLE","EXPENSE")}
    accepted=set(); net=defaultdict(int); result=[]
    for j in ordered(w["journals"]):
        s=sources.get(j["source_id"])
        lines=j["lines"]; total_d=sum(l["debit_cents"] for l in lines); total_c=sum(l["credit_cents"] for l in lines)
        amt=0
        if j["status"]=="VOID":reason="VOID"
        elif s is None:reason="UNKNOWN_SOURCE"
        elif j["vendor_id"]!=s["vendor_id"]:reason="VENDOR_MISMATCH"
        elif j["source_id"] in accepted:reason="DUPLICATE_SOURCE"
        elif total_d!=total_c or any(min(l["debit_cents"],l["credit_cents"])<0 or (l["debit_cents"]>0)==(l["credit_cents"]>0) for l in lines):reason="UNBALANCED"
        else:
            debit=[l for l in lines if l["debit_cents"]>0]
            credit=[l for l in lines if l["credit_cents"]>0]
            da,ca=account_rule[s["type"]]
            if not debit or not credit or any(l["account"]!=da for l in debit) or any(l["account"]!=ca for l in credit):reason="ACCOUNT_MISMATCH"
            elif total_d!=s["amount_cents"]:reason="AMOUNT_MISMATCH"
            else:
                reason="ACCEPTED";accepted.add(j["source_id"])
                amt=total_d if ca=="PAYABLE" else -total_d
                net[s["vendor_id"]]+=amt
        result.append({"id":j["id"],"reason":reason,"ap_change_cents":amt})
    return {"journals":sortrows(result),"vendor_ap_change_cents":summary(net,"cents"),"total_ap_change_cents":sum(net.values())}

SOLVERS={"three_way":three_way,"payments":payments,"returns":returns,"inventory":inventory,"journal":journal}
def main():
    app=Path(sys.argv[1]) if len(sys.argv)>1 else Path("/app")
    world=json.loads((app/"world.json").read_text())
    result=SOLVERS[world["family"]](world)
    (app/"result.json").write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
if __name__=="__main__": main()

