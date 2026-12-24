#!/usr/bin/env python3
import copy,datetime,hashlib,json,random,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/"src"
DATA=ROOT/"tasks"
families={
 "config":["timeout_units","retry_schedule","concurrency_quota","feature_availability"],
 "queue":["stale_status","retry_counter","lost_job","duplicate_ghost"],
 "routes":["bad_destination","missing_dependency","wrong_fallback","incorrect_route_alias"],
 "batch":["stale_checkpoint","duplicate_receipt","invalid_backoff","permanent_failure"],
 "migration":["unit_conversion","enum_mapping","date_parsing","null_value_handling"],
}
def writej(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()

def make_config(r,v,d):
    labels=["ingest","export","catalog","reconcile","audit"]; regs=["north","south","west","central"]
    a={"deadline_seconds":r.randint(2,12),"additional_retries":r.randint(1,4),"retryable":r.sample([408,425,429,500,502,503,504],3),"base_seconds":r.randint(1,4),"max_seconds":r.randint(16,34),"contract_batch":r.randint(8,28),"buffer_budget":r.randint(500,2300),"bytes_per_item":r.randint(32,95),"worker_cap":r.randint(2,8),"cpu_slots":r.randint(1,6),"feature_flags":{k:i<3 for i,k in enumerate(r.sample(labels,len(labels)))},"active_regions":r.sample(regs,3)}
    c={"deadline_ms":a["deadline_seconds"]*1000,"attempt_limit":a["additional_retries"]+1,"retry_status":sorted(a["retryable"]),"base_delay_ms":a["base_seconds"]*1000,"delay_cap_ms":a["max_seconds"]*1000,"batch_limit":min(a["contract_batch"],a["buffer_budget"]//a["bytes_per_item"]),"workers":min(a["worker_cap"],a["cpu_slots"]),"features":sorted(k for k in labels if a["feature_flags"][k]),"regions":sorted(a["active_regions"])}
    good={"policy":c};bad=copy.deepcopy(good);b=bad["policy"]
    mutations=[
        [("deadline_ms",a["deadline_seconds"]),("base_delay_ms",a["base_seconds"]),("delay_cap_ms",a["max_seconds"])],
        [("attempt_limit",a["additional_retries"]),("retry_status",[200,404]),("base_delay_ms",0)],
        [("batch_limit",c["batch_limit"]+7),("workers",c["workers"]+9),("deadline_ms",c["deadline_ms"]-1000)],
        [("features",[]),("regions",regs),("retry_status",[])],
    ]
    for k,value in mutations[v][:d]:b[k]=value
    return {"approved":a},good,bad
def make_queue(r,v,d):
    kinds=["image","billing","export"];n=4+d*3;ids=[f"q-{r.getrandbits(28):07x}" for _ in range(n)]
    catalog=[{"id":k,"kind":r.choice(kinds)} for k in ids]
    histories=[["start","complete"],["start","retry","start"],["start","fail"],["cancel"],[],["start","retry","start","complete"]]
    seq=0;events=[];jobs={}
    for i,j in enumerate(catalog):
        hist=histories[(i+v)%len(histories)]
        suffix=0
        for op in hist:
            seq+=r.randint(1,3);suffix=seq
            events.append({"event_id":f"ev-{seq}-{j['id']}","seq":seq,"job":j["id"],"op":op})
        statuses={"complete":"done","start":"running","fail":"failed","cancel":"cancelled","retry":"pending"}
        jobs[j["id"]]={"kind":j["kind"],"status":statuses[hist[-1]] if hist else "pending","starts":hist.count("start"),"last_seq":suffix}
    events+=copy.deepcopy(events[:min(d+1,len(events))]);r.shuffle(events)
    good={"jobs":jobs};bad=copy.deepcopy(good)
    actual=[k for k in ids if jobs[k]["starts"]>0]
    if v==0:
        targets=[k for k in ids if jobs[k]["status"]!="pending"][:d]
        for k in targets:bad["jobs"][k]["status"]="pending"
    elif v==1:
        for k in actual[:d]:bad["jobs"][k]["starts"]+=1
    elif v==2:
        for k in ids[:d]:del bad["jobs"][k]
    else:
        for i,k in enumerate(ids[:d]):bad["jobs"][k+"-ghost"]=copy.deepcopy(jobs[k])
    return {"catalog":catalog,"events":events},good,bad
def make_routes(r,v,d):
    ids=[f"svc-{r.getrandbits(24):06x}" for _ in range(8+d)]
    services={x:[] for x in ids}
    for i in range(3,len(ids)): services[ids[i]]=sorted(r.sample(ids[:i],r.randint(1,min(i,3))))
    paths=[f"/tenant-{r.getrandbits(16):04x}/work-{i}" for i in range(4+d)]
    routes={k:[ids[3+i%3],ids[(i+1)%3]] for i,k in enumerate(paths)}
    world={"service_catalog":[{"id":k,"needs":v} for k,v in services.items()],"endpoint_registry":[{"path":k,"primary":v[0],"fallback":v[1]} for k,v in routes.items()]}
    good={"routes":routes,"services":services};bad=copy.deepcopy(good)
    if v==0:
        for p in paths[:d]:bad["routes"][p][0]="stale-service"
    elif v==1:
        for k in ids[3:3+d]:bad["services"][k]=[]
    elif v==2:
        for p in paths[:d]:bad["routes"][p][1]=bad["routes"][p][0]
    else:
        for p in paths[:d]:bad["routes"][p+"/legacy"]=bad["routes"].pop(p)
    return world,good,bad
def make_batch(r,v,d):
    n=7+d*3;ids=[f"item-{r.getrandbits(26):07x}" for _ in range(n)]
    a={"total_tries":r.randint(3,5),"first_delay":r.randint(2,9),"max_delay":r.randint(22,48)}
    # Ordered prefix has confirmed commits, then an unresolved gap.
    prefix=d+1;history=[["committed"] for _ in range(prefix)]
    patterns=[["temporary"],["permanent"],["temporary","committed"],[],["temporary","temporary"],["committed"]]
    history += [patterns[(i+v)%len(patterns)] for i in range(n-prefix)]
    # Guarantee distinct unresolved gap for checkpoint semantics.
    history[prefix]=["temporary"]
    records={};receipts=[];ordinal=0;time=100
    for k,h in zip(ids,history):
        last=0
        for status in h:
            ordinal+=1;time+=r.randint(1,8);last=time
            receipts.append({"receipt_id":f"receipt-{ordinal}","ordinal":ordinal,"item":k,"outcome":status,"time":time})
        records[k]={"status":h[-1] if h else "new","attempts":len(h),"last_time":last}
    receipts+=copy.deepcopy(receipts[:d+1]);r.shuffle(receipts)
    good={"records":records,"checkpoint":prefix,"policy":{"max_attempts":a["total_tries"],"base":a["first_delay"],"cap":a["max_delay"]}}
    bad=copy.deepcopy(good)
    if v==0:
        bad["checkpoint"]=prefix+1
        for k in ids[prefix:prefix+d-1]:bad["records"][k]["status"]="committed"
    elif v==1:
        for k in ids[:d]:bad["records"][k]["attempts"]+=1
    elif v==2:
        for k in ["base","cap","max_attempts"][:d]:bad["policy"][k]=0
    else:
        permanents=[k for k in ids if records[k]["status"]=="permanent"]
        # Permanent is always present; escalate by altering other known failures.
        targets=(permanents+[k for k in ids if records[k]["status"]=="temporary"])[:d]
        for k in targets:bad["records"][k]["status"]="new"
    return {"ordered_ids":ids,"schedule_policy":a,"receipts":receipts},good,bad
def make_migration(r,v,d):
    n=6+d*3;map_={"A":"active","H":"hold","X":"closed"};source=[];records={};ids=[]
    for i in range(n):
        key=f"rec-{r.getrandbits(28):07x}";ids.append(key);date=datetime.date(2025,1,1)+datetime.timedelta(days=r.randint(0,330))
        grams=r.randint(1,90);unit="kg" if i%3!=2 else "g";stage=r.choice(list(map_));region=r.choice([" NORTH ","South"," WEST ","Central "]);note=[None,"  ","  checked  ","pending review"][i%4]
        source.append({"id":key,"weight":grams,"unit":unit,"stage":stage,"region":region,"when":date.strftime("%Y/%m/%d" if i%2 else "%d-%m-%Y"),"note":note})
        records[key]={"id":key,"grams":grams*(1000 if unit=="kg" else 1),"status":map_[stage],"region":region.strip().lower(),"date":date.isoformat(),"note":note.strip() if note and note.strip() else None}
    good={"rows":records};bad=copy.deepcopy(good)
    if v==0:
        for rec in [q for q in source if q["unit"]=="kg"][:d]:bad["rows"][rec["id"]]["grams"]=rec["weight"]
    elif v==1:
        for rec in source[:d]:bad["rows"][rec["id"]]["status"]=rec["stage"]
    elif v==2:
        for rec in source[:d]:bad["rows"][rec["id"]]["date"]=rec["when"]
    else:
        targets=[k for k in ids if records[k]["note"] is None]
        for k in targets[:d]:bad["rows"][k]["note"]=""
    return {"source_rows":source,"status_map":map_},good,bad

def probe_inputs(f,w,s,r):
    # Every task receives a visible example and private, distinct counterfactuals.
    out=[]
    for i in range(8):
        if f=="config":
            p=s["policy"];a=w["approved"]
            feat=list(a["feature_flags"]);reg=["north","south","west","central"]
            q={"feature":r.choice(feat),"region":r.choice(reg),"elapsed_ms":r.choice([p["deadline_ms"],p["deadline_ms"]+1,1]),"attempt":r.choice([0,p["attempt_limit"]-1,p["attempt_limit"]]),"status":r.choice(a["retryable"]+[200,404]),"pending":r.randint(0,50),"available":r.randint(0,16)}
        elif f=="queue":
            jobs=s["jobs"];seqs=[x["last_seq"] for x in jobs.values()]
            q={"statuses":r.sample(["running","done","pending","failed","cancelled"],r.randint(1,5)),"kinds":r.sample(["image","billing","export"],r.randint(1,3)),"through_seq":r.choice(seqs+[max(seqs)+1]),"limit":r.randint(1,10)}
        elif f=="routes":
            serv=list(s["services"]);paths=list(s["routes"])
            q={"route":r.choice(paths+["/unknown"]),"unavailable":r.sample(serv,r.randint(0,4))}
            if i==1:q={"route":paths[0],"unavailable":[s["routes"][paths[0]][0]]}
        elif f=="batch":
            ids=w["ordered_ids"];q={"ids":r.sample(ids,min(5,len(ids)))+["unknown"],"now":r.randint(100,300)}
        else:
            rows=list(s["rows"].values());q={"statuses":r.sample(["active","closed","hold"],r.randint(1,3)),"regions":r.sample(["north","central","south","west"],r.randint(1,4)),"through_date":r.choice([x["date"] for x in rows]+["2025-12-31"])}
        if q not in out:out.append(q)
    # Add deterministic boundary/catalog coverage, not random luck. Counterfactuals
    # exercise every authorized endpoint/status and representative deadline thresholds.
    targeted=[]
    if f=="config":
        c=s["policy"]
        for attempt,elapsed in [(0,c["deadline_ms"]), (c["attempt_limit"]-1,c["deadline_ms"]), (12,1), (0,c["deadline_ms"]+1)]:
            targeted.append({"feature":c["features"][0],"region":c["regions"][0],"elapsed_ms":elapsed,"attempt":attempt,"status":c["retry_status"][0],"pending":c["batch_limit"]+10,"available":c["workers"]+10})
    elif f=="queue":
        for status in [["running"],["pending"],["done"],["failed"],["cancelled"],["running","pending","done","failed","cancelled"]]:
            targeted.append({"statuses":status,"kinds":["image","billing","export"],"through_seq":max(v["last_seq"] for v in s["jobs"].values())+10,"limit":len(s["jobs"])+5})
    elif f=="routes":
        for path,choices in s["routes"].items():
            targeted.extend([{"route":path,"unavailable":[]},{"route":path,"unavailable":[choices[0]]}])
        for name in s["services"]:
            targeted.append({"route":next(iter(s["routes"])),"unavailable":[name]})
    elif f=="batch":
        for instant in [0,max(x["last_time"] for x in s["records"].values())+s["policy"]["cap"]+1]:
            targeted.append({"ids":w["ordered_ids"]+["unknown"],"now":instant})
    else:
        dates={x["date"] for x in s["rows"].values()}
        dates|={(datetime.date.fromisoformat(x)-datetime.timedelta(days=1)).isoformat() for x in dates}
        dates.add("2025-12-31")
        for date in sorted(dates):
            targeted.append({"statuses":["active","closed","hold"],"regions":["north","central","south","west"],"through_date":date})
    for q in targeted:
        if q not in out:out.append(q)
    return out
def independent_answer(f,s,p):
    # Separate specification implementation: collection/set operations, no engine import.
    if f=="config":
        c=s["policy"]
        admissible=(p["feature"],p["region"]) in {(a,b) for a in c["features"] for b in c["regions"]} and not p["elapsed_ms"]>c["deadline_ms"]
        retryable=p["status"] in set(c["retry_status"]) and p["attempt"] in range(c["attempt_limit"])
        delay=c["base_delay_ms"] << min(p["attempt"],12)
        return dict(accept=admissible,retry=retryable,delay_ms=sorted([delay,c["delay_cap_ms"]])[0],dispatch_count=sorted([p["pending"],c["batch_limit"]])[0],parallelism=sorted([p["available"],c["workers"]])[0])
    if f=="queue":
        names=sorted(s["jobs"],key=lambda k:(s["jobs"][k]["last_seq"],k))
        names=[k for k in names if (s["jobs"][k]["kind"],s["jobs"][k]["status"]) in {(a,b) for a in p["kinds"] for b in p["statuses"]} and p["through_seq"]>=s["jobs"][k]["last_seq"]]
        return dict(jobs=names[:p["limit"]],attempt_total=sum(s["jobs"][k]["starts"] for k in names))
    if f=="routes":
        # Least fixed point of ready services avoids recursive engine algorithm.
        healthy=set()
        for _ in s["services"]:
            healthy|={k for k,needs in s["services"].items() if k not in p["unavailable"] and set(needs)<=healthy}
        candidates=[x for x in s["routes"].get(p["route"],[]) if x in healthy]
        return dict(service=candidates[0] if candidates else None,status="ok" if candidates else "unavailable",healthy_services=sorted(healthy))
    if f=="batch":
        actions={};c=s["policy"]
        for k in p["ids"]:
            x=s["records"].get(k)
            if x is None:a="unknown";delay=0
            elif x["status"]=="committed":a="skip";delay=0
            elif x["status"]=="permanent" or not x["attempts"]<c["max_attempts"]:a="dead";delay=0
            elif x["status"]=="new":a="start";delay=0
            else:
                wait=min(c["base"] << max(x["attempts"]-1,0),c["cap"])+x["last_time"]-p["now"]
                a="wait" if wait>0 else "retry";delay=wait if wait>0 else 0
            actions[k]={"action":a,"delay":delay}
        return {"actions":actions,"checkpoint":s["checkpoint"],"attempt_total":sum(s["records"][k]["attempts"] for k in p["ids"] if k in s["records"])}
    ids=[];total=0;missing=0
    for k,x in s["rows"].items():
        if x["status"] not in p["statuses"] or x["region"] not in p["regions"] or p["through_date"]<x["date"]:continue
        ids.append(k);total+=x["grams"];missing+=int(x["note"] is None)
    return dict(ids=sorted(ids),total_grams=total,missing_notes=missing)

INSTRUCTIONS={
 "config":"""Repair the JSON policy using the approved manifest in world.json. The only permitted edit is state.json. The entire object is {"policy": {...}}. Define deadline_ms = deadline_seconds × 1000; attempt_limit = additional_retries + 1; retry_status = retryable sorted numerically; base_delay_ms = base_seconds × 1000; delay_cap_ms = max_seconds × 1000; batch_limit = min(contract_batch, floor(buffer_budget / bytes_per_item)); workers = min(worker_cap, cpu_slots); features = sorted keys whose flag is true; regions = sorted active_regions. Do not drop or rename any keys. Repair all policy discrepancies while preserving correct fields.""",
 "queue":"""Reconcile the queue snapshot against the catalog and append-only event ledger in world.json. Each catalog id appears exactly once under {"jobs":{id:record}}. Each record contains kind (catalog kind), status, starts (number of start events), last_seq (largest deduplicated seq or zero). Begin pending/0/0. Replay in ascending seq, ignoring repeated event_id (exact duplicates); start→running, complete→done, retry→pending, fail→failed, cancel→cancelled. Never add a job not present in the catalog. Ghosts and stale records must be repaired while untouched correct records stay semantically unchanged.""",
 "routes":"""Repair the endpoint routing table and service dependency graph using the approved endpoint_registry and service_catalog in world.json. state.json must be {"routes":{path:[primary,fallback_if_not_null]},"services":{service_id:sorted_required_service_ids}}. Preserve ordered primary-first failover; include every registered path and no legacy aliases. The local runtime checks graph health from input unavailable-service lists, including transitive dependencies. No real endpoint or networking is involved.""",
 "batch":"""Rebuild the offline batch retry ledger from ordered_ids, schedule_policy and receipts in world.json. state.json has records, policy, checkpoint. records maps each item id to {"status": outcome_of_last_receipt_or_new,"attempts": deduplicated_receipt_count,"last_time": last_receipt_time_or_0}. Ignore exact duplicate receipt_id; order by ordinal. policy has max_attempts=total_tries, base=first_delay, cap=max_delay. checkpoint counts only the leading contiguous committed items in ordered_ids, not all successes. Keep all ids and preserve valid permanent outcomes; the diagnostic includes the total attempts among requested items as an audit cross-check. Do not initiate any real job.""",
 "migration":"""Repair the migrated data snapshot using the legacy source_rows and status_map in world.json. state.json has {"rows":{id:record}}. Preserve all source ids exactly, and use record keys id, grams, status, region, date, note. Convert integer weight to grams by ×1000 for kg and unchanged for g; use the approved status_map; strip and lowercase region; parse YYYY/MM/DD or DD-MM-YYYY to YYYY-MM-DD; strip note and map absent/null/blank note to JSON null (other notes preserved). Never delete or merge records. Correct every migration error.""",
}
SCENARIOS={
 "timeout_units":"A deployment combined seconds and milliseconds, leading to premature deadlines and retries.",
 "retry_schedule":"A retry scheduler was populated with wrong attempt/status/backoff rules.",
 "concurrency_quota":"A throughput policy exceeded signed worker and buffer quotas.",
 "feature_availability":"A feature rollout stopped honoring explicit feature and regional approvals.",
 "stale_status":"A stale queue snapshot disagrees with the append-only event stream.",
 "retry_counter":"Replay after a retry counted attempts incorrectly.",
 "lost_job":"A reconciliation regression silently omitted catalog jobs.",
 "duplicate_ghost":"A duplicate-delivery regression created ghost job keys.",
 "bad_destination":"A stale service destination survived a routing release.",
 "missing_dependency":"A graph snapshot dropped required upstream dependencies.",
 "wrong_fallback":"A route lost its real fallback service.",
 "incorrect_route_alias":"Legacy aliases erroneously replaced active registry paths.",
 "stale_checkpoint":"A checkpoint advanced past a hole in the committed prefix.",
 "duplicate_receipt":"Repeated receipts incorrectly incremented attempts.",
 "invalid_backoff":"Retry delay and attempt settings no longer match policy.",
 "permanent_failure":"A state migration incorrectly reopens terminal failures.",
 "unit_conversion":"Weight unit conversion was partially skipped.",
 "enum_mapping":"Deprecated source enums leaked into canonical records.",
 "date_parsing":"Legacy timestamps survived instead of normalized dates.",
 "null_value_handling":"Absent notes are represented incorrectly after migration.",
}
makers={"config":make_config,"queue":make_queue,"routes":make_routes,"batch":make_batch,"migration":make_migration}
if DATA.exists():raise SystemExit("refuse to overwrite existing task set")
DATA.mkdir(mode=0o700)
manifest=[];seen_world=set();seen_state=set()
for fi,(family,variants) in enumerate(families.items()):
 for vi,variant in enumerate(variants):
  for level in [1,2,3]:
    hold=vi==(fi+level)%4
    seed=(630000 if hold else 620000)+100*fi+10*vi+level
    probe_seed=980000+100*fi+10*vi+level
    name=f"incident-{family}-{variant.replace('_','-')}-l{level}"
    world,good,bad=makers[family](random.Random(seed),vi,level)
    world["family"]=family
    clean=copy.deepcopy(world)
    probes=probe_inputs(family,world,good,random.Random(probe_seed))
    if len(probes)<5:raise RuntimeError("insufficient distinct probe inputs")
    # Visible sample and private probes are disjoint; select sample from independent seed.
    sample=probe_inputs(family,world,good,random.Random(seed+10000))[0]
    probes=[p for p in probes if p!=sample]
    if len(probes)<5:raise RuntimeError("insufficient hidden inputs")
    world["sample_probe"]=sample
    if canonical(good)==canonical(bad):raise RuntimeError("no-op incident")
    if digest(clean) in seen_world or digest(good) in seen_state:raise RuntimeError("semantic duplicate")
    seen_world.add(digest(clean));seen_state.add(digest(good))
    task=DATA/name;e=task/"environment";a=e/"app";t=task/"tests";so=task/"solution"
    for sub in [a,t,so]:sub.mkdir(parents=True,mode=0o700)
    writej(a/"world.json",world);writej(a/"state.json",bad);shutil.copy2(SOURCE/"engine.py",a/"engine.py")
    (a/"NOTICE.md").write_text("Synthetic toy service. All records are fictional. Only state.json is mutable for grading. No networking, host configuration, or real service operations.\n")
    # Include only environment/app in Docker build context; hidden tests and solution are siblings.
    (e/"Dockerfile").write_text("FROM python:3.11-slim-bookworm@sha256:2333bd330d12de02514770b3585cad313644316047cdee24a7acfdece6de6efb\nWORKDIR /app\nCOPY app/ /app/\nRUN chmod 755 /app && chmod 644 /app/*\n")
    task_level=["easy","medium","hard"][level-1]
    task.joinpath("instruction.md").write_text(f"# Synthetic incident recovery: {variant.replace('_',' ')}\n\n{SCENARIOS[variant]}\n\n{INSTRUCTIONS[family]}\n\nEvidence and broken state are in /app/world.json and /app/state.json. The local read-only diagnostic is 'python3 /app/engine.py'; it uses the public sample request. For other local diagnostic queries use 'python3 /app/engine.py --stdin' with a JSON request. A correct repair restores the complete structured state contract, not just this example. Hidden checks examine unseen local requests and immutable evidence. Do not modify engine.py, world.json or NOTICE.md, or introduce additional dependencies. Do not access any real system, host, network, secrets, external data or services. Output is the repaired /app/state.json only.\n")
    task.joinpath("task.toml").write_text(f'schema_version = "1.4"\nartifacts = ["/app/state.json", "/app/world.json", "/app/engine.py", "/app/NOTICE.md"]\n[metadata]\ncategory = "software-incident-recovery"\nfamily = "{family}"\nvariant = "{variant}"\ndifficulty = "{task_level}"\nsplit = "{"heldout" if hold else "development"}"\n[agent]\ntimeout_sec = 600.0\n[verifier]\ntimeout_sec = 60.0\nenvironment_mode = "separate"\nnetwork_mode = "no-network"\n[environment]\nnetwork_mode = "no-network"\ncpus = 1\nmemory_mb = 512\nstorage_mb = 1024\ngpus = 0\nworkdir = "/app"\n')
    shutil.copy2(SOURCE/"oracle.py",so/"oracle.py")
    (so/"solve.sh").write_text("#!/bin/sh\nset -eu\npython3 -I -B /solution/oracle.py /app\n")
    (so/"solve.sh").chmod(0o700)
    shutil.copy2(SOURCE/"judge.py",t/"grade.py")
    trusted=t/"trusted";trusted.mkdir(mode=0o700)
    for n in ["engine.py","world.json","NOTICE.md"]:shutil.copy2(a/n,trusted/n)
    (t/"Dockerfile").write_text("FROM python:3.11-slim-bookworm@sha256:2333bd330d12de02514770b3585cad313644316047cdee24a7acfdece6de6efb\nWORKDIR /app\nCOPY . /tests/\nRUN chmod 755 /tests /tests/trusted /tests/test.sh && chmod 644 /tests/*.py /tests/contract.json /tests/trusted/*\n")
    writej(t/"contract.json",{"immutable":{n:sha(a/n) for n in ["world.json","engine.py","NOTICE.md"]},"state":good,"probes":[[p,independent_answer(family,good,p)] for p in probes]})
    (t/"test.sh").write_text("#!/bin/sh\nset -eu\nmkdir -p /logs/verifier\nprintf '0\\n' > /logs/verifier/reward.txt\nif python3 -I -B /tests/grade.py /app /tests/contract.json; then printf '1\\n' > /logs/verifier/reward.txt; fi\n")
    (t/"test.sh").chmod(0o700)
    manifest.append({"task":name,"family":family,"variant":variant,"difficulty":task_level,"split":"heldout" if hold else "development","fixture_seed":seed,"hidden_probe_seed":probe_seed,"hidden_probes":len(probes),"world_sha256":sha(a/"world.json"),"broken_state_sha256":sha(a/"state.json"),"expected_state_semantic_sha256":digest(good),"contract_sha256":sha(t/"contract.json"),"verifier_mode":"separate","artifacts":["/app/state.json","/app/world.json","/app/engine.py","/app/NOTICE.md"],"task_toml_sha256":sha(task/"task.toml"),"grader_sha256":sha(t/"grade.py"),"verifier_dockerfile_sha256":sha(t/"Dockerfile"),"trusted_sha256":{n:sha(trusted/n) for n in ["engine.py","world.json","NOTICE.md"]}})
writej(ROOT/"manifest.json",manifest)
print(f"built {len(manifest)} tasks, {sum(m['hidden_probes'] for m in manifest)} private probes")
