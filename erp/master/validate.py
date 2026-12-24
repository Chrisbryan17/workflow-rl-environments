#!/usr/bin/env python3
"""Execute each real shell entrypoint, exercise fail-closed verifier, validate invariants."""
import copy,hashlib,json,os,resource,stat,subprocess,tempfile,tomllib,time
from collections import Counter,defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
BASE=ROOT/"tasks"; QA=ROOT/"qa"
sha=lambda b:hashlib.sha256(b).hexdigest()
def jsonbytes(x):return (json.dumps(x,separators=(",",":"),sort_keys=True)+"\n").encode()
def readjson(p):return json.loads(p.read_bytes())
def bound():
    if hasattr(os,"sched_getaffinity"):
        allowed=os.sched_getaffinity(0)
        os.sched_setaffinity(0,{min(allowed)})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(60,60))

def execute(script,app,reward):
    env={"PATH":"/usr/local/bin:/usr/bin:/bin","LANG":"C.UTF-8","ERP_APP":str(app),"ERP_REWARD_FILE":str(reward)}
    run=subprocess.run(["/bin/sh",str(script)],env=env,cwd=app,timeout=10,capture_output=True,text=True)
    if run.returncode:raise AssertionError(f"entrypoint returned {run.returncode}: {script.name}, {run.stderr[:150]}")
    return run.stdout
def check_invariants(f,w,e):
    if f=="three_way":
        assert sum(x["approved_cents"] for x in e["decisions"])==sum(x["cents"] for x in e["supplier_approved_cents"])
        approved={x["id"] for x in e["decisions"] if x["reason"]=="APPROVED"}
        used=Counter()
        for x in w["invoice_lines"]:
            if x["id"] in approved:used[x["po_id"]]+=x["quantity"]
        receipt=Counter()
        for x in w["receipts"]:
            if x["status"]=="POSTED":receipt[x["po_id"]]+=x["quantity"]
        left={x["id"]:x["quantity"] for x in e["remaining_po_qty"]}
        for p in w["purchase_orders"]:
            assert left[p["id"]]>=0
            assert left[p["id"]]+used[p["id"]]==min(p["ordered_qty"],receipt[p["id"]])
    elif f=="payments":
        assert all(x["currency"]==w["base_currency"] for x in w["invoices"])
        applied=e["total_applied_cents"]
        assert applied==sum(x["applied_cents"] for x in e["payments"])
        assert applied+sum(x["cents"] for x in e["open_invoice_cents"])==sum(x["opening_cents"] for x in w["invoices"])
        by_id={x["id"]:x for x in w["payments"]}
        for d in e["payments"]:
            assert d["applied_cents"]+d["unapplied_cents"]==(0 if d["reason"]=="VOID" else by_id[d["id"]]["amount_cents"])
    elif f=="returns":
        assert sum(x["new_credit_cents"] for x in e["receipts"])==e["total_new_credit_cents"]
        assert all(x["eligible_cents"]>=x["new_credit_cents"]>=0 for x in e["receipts"])
        valid={x["id"] for x in e["receipts"] if x["reason"] in {"CREDIT_DUE","OVER_CREDITED","ALREADY_CREDITED","NO_CREDIT"}}
        used=Counter()
        for r in w["return_receipts"]:
            if r["id"] in valid:used[r["rma_id"]]+=r["quantity"]
        invoices={i["id"]:i for i in w["invoices"]};left={x["id"]:x["quantity"] for x in e["remaining_rma_qty"]}
        for a in w["authorizations"]:
            assert left[a["id"]]>=0 and left[a["id"]]+used[a["id"]]==min(a["authorized_qty"],invoices[a["invoice_id"]]["sold_qty"])
    elif f=="inventory":
        by_id={x["id"]:x for x in w["movements"]};delta=0
        for result in e["movements"]:
            if result["reason"]=="POSTED":
                move=by_id[result["id"]]
                delta+=move["quantity"]*(1 if move["type"]=="RECEIVE" else -1 if move["type"] in {"ISSUE","WRITEOFF"} else 0)+result["count_variance_qty"]
        assert all(x["quantity"]>=0 for x in e["closing_stock"])
        assert sum(x["quantity"] for x in e["closing_stock"])==e["total_stock_qty"]==sum(x["quantity"] for x in w["opening_stock"])+delta
    elif f=="journal":
        accepted={x["id"] for x in e["journals"] if x["reason"]=="ACCEPTED"}; tx={x["id"]:x for x in w["journals"]}
        seen=[tx[i]["source_id"] for i in accepted]
        assert len(set(seen))==len(seen)
        assert e["total_ap_change_cents"]==sum(x["ap_change_cents"] for x in e["journals"])==sum(x["cents"] for x in e["vendor_ap_change_cents"])
    else:raise AssertionError(f)

def first_number(x,fn):
    if type(x) is dict:
        for k,v in x.items():
            if type(v) is int:
                x[k]=fn(v);return True
            if first_number(v,fn):return True
    if type(x) is list:
        for v in x:
            if first_number(v,fn):return True
    return False

def main():
    bound(); start=time.monotonic()
    man=readjson(BASE/"manifest.json")["tasks"]
    assert len(man)==60
    assert len({m["semantic_signature"] for m in man})==60
    assert len({m["world_sha256"] for m in man})==60
    dev={m["seed"] for m in man if m["split"]=="development"};held={m["seed"] for m in man if m["split"]=="heldout"}
    assert len(dev)==45 and len(held)==15 and max(dev)<min(held) and not dev&held
    verbs=Counter(); byfamily=Counter(); allreasons=defaultdict(Counter); counts=defaultdict(list); cases=[]
    # Visible artifacts must not include expected values or executable solution.
    for m in man:
        p=BASE/m["task_id"]; world=(p/"environment/world.json").read_bytes()
        truth=readjson(p/"tests/expected.json")
        assert sha(world)==truth["world_sha256"]==m["world_sha256"]
        assert set(q.name for q in (p/"environment").iterdir())=={"Dockerfile","world.json"}
        cfg=tomllib.loads((p/"task.toml").read_text())
        assert cfg["schema_version"]=="1.4" and cfg["verifier"]["environment_mode"]=="separate"
        assert cfg["artifacts"]==["/app/world.json","/app/result.json"]
        assert cfg["environment"]["network_mode"]=="no-network"==cfg["verifier"]["network_mode"]
        assert all((p/f).is_file() for f in ["instruction.md","task.toml","environment/Dockerfile","solution/solve.sh","solution/oracle.py","tests/test.sh","tests/grader.py","tests/Dockerfile","tests/expected.json"])
        assert (p/"solution/solve.sh").stat().st_mode & stat.S_IXUSR and (p/"tests/test.sh").stat().st_mode & stat.S_IXUSR
        w=json.loads(world); e=truth["result"];check_invariants(m["family"],w,e)
        with tempfile.TemporaryDirectory(dir=QA,prefix=m["task_id"]+"-") as temp:
            app=Path(temp);wp=app/"world.json"; rp=app/"result.json"; rw=app/"reward.txt";wp.write_bytes(world)
            testscript=p/"tests/test.sh"
            def check(label,wanted):
                execute(testscript,app,rw)
                actual=rw.read_text().strip()
                assert actual==str(wanted), f'{m["task_id"]}: {label} reward={actual} expected={wanted}'
                verbs[label]+=1
            check("noop",0)
            execute(p/"solution/solve.sh",app,rw)
            assert sha(wp.read_bytes())==m["world_sha256"]
            check("oracle",1); exact=rp.read_bytes(); assert json.loads(exact)==e
            rp.write_text("{}");check("empty_object",0)
            changed=copy.deepcopy(e); assert first_number(changed,lambda n:n+1);rp.write_bytes(jsonbytes(changed));check("off_by_one",0)
            changed=copy.deepcopy(e);assert first_number(changed,float);rp.write_bytes(jsonbytes(changed));check("float_type",0)
            changed=copy.deepcopy(e);assert first_number(changed,lambda n:True);rp.write_bytes(jsonbytes(changed));check("boolean_type",0)
            changed=copy.deepcopy(e);changed["unexpected"]="injected";rp.write_bytes(jsonbytes(changed));check("extra_key",0)
            changed=copy.deepcopy(e);lst=next(v for v in changed.values() if isinstance(v,list) and v);lst.pop(0);rp.write_bytes(jsonbytes(changed));check("omitted_row",0)
            rp.write_bytes(b'{"dupe":1,"dupe":2}');check("duplicate_json_key",0)
            rp.write_bytes(b'not json');check("invalid_json",0)
            rp.write_bytes(exact);wp.write_bytes(world+b" ");check("tampered_world",0);wp.write_bytes(world)
            cross=next(x for x in man if x["family"]==m["family"] and x["task_id"]!=m["task_id"])
            rp.write_bytes(jsonbytes(readjson(BASE/cross["task_id"]/"tests/expected.json")["result"]));check("cross_task_replay",0)
            rp.unlink(); (app/"fake.json").write_bytes(exact); rp.symlink_to("fake.json");check("symlink",0);rp.unlink()
            rp.write_bytes(b'x'*(2*1024*1024+1));check("oversize",0)
            rp.write_bytes(exact);check("restored",1)
            assert sha(wp.read_bytes())==m["world_sha256"]
        byfamily[m["family"]]+=1;allreasons[m["family"]].update(m["reasons"]);counts[(m["family"],m["difficulty"])].append(m["decision_count"])
        cases.append(dict(task_id=m["task_id"],world_sha256=m["world_sha256"],decision_count=m["decision_count"],positive=2,negative=13))
    assert sum(verbs.values())==60*15
    assert (verbs["oracle"],verbs["restored"])==(60,60)
    for key in verbs:
        assert verbs[key]==60
    for family in byfamily:
        med=sum(counts[family,"medium"]);easy=sum(counts[family,"easy"]);hard=sum(counts[family,"hard"])
        assert hard>med>easy
    receipt=dict(result="PASS",tasks=len(man),families=dict(byfamily),split={"development":len(dev),"heldout":len(held)},checks=dict(verbs),
       control_totals={f:dict(r) for f,r in allreasons.items()},decision_counts={f"{f}/{d}":sum(q) for (f,d),q in counts.items()},
       total_decisions=sum(m["decision_count"] for m in man),positive_count=120,negative_count=780,all_checks=900,
       unique_world_hashes=60,unique_semantic_signatures=60,training_data="none; synthetic fixtures only",
       cpu_affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
       duration_sec=round(time.monotonic()-start,3),cases=cases)
    (QA/"local-validation.json").write_bytes(jsonbytes(receipt))
    print(json.dumps({k:v for k,v in receipt.items() if k!="cases"},sort_keys=True))
if __name__=="__main__":main()

