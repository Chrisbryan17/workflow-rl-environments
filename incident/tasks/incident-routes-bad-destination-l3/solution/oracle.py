#!/usr/bin/env python3
"""Reference repair derives from public evidence, never reads hidden grader."""
import json,sys,datetime
from pathlib import Path
root=Path(sys.argv[1])
w=json.loads((root/"world.json").read_text())
f=w["family"]
if f=="config":
    a=w["approved"]
    result={"policy":{"deadline_ms":a["deadline_seconds"]*1000,"attempt_limit":1+a["additional_retries"],"retry_status":sorted(a["retryable"]),"base_delay_ms":a["base_seconds"]*1000,"delay_cap_ms":a["max_seconds"]*1000,"batch_limit":min(a["contract_batch"],a["buffer_budget"]//a["bytes_per_item"]),"workers":min(a["worker_cap"],a["cpu_slots"]),"features":sorted(k for k,v in a["feature_flags"].items() if v),"regions":sorted(a["active_regions"])}}
elif f=="queue":
    pairs={j["id"]:{"kind":j["kind"],"status":"pending","starts":0,"last_seq":0} for j in w["catalog"]}
    seen=set()
    for e in sorted(w["events"],key=lambda e:e["seq"]):
        if e["event_id"] in seen:continue
        seen.add(e["event_id"])
        rec=pairs[e["job"]];rec["status"]={"start":"running","complete":"done","retry":"pending","fail":"failed","cancel":"cancelled"}[e["op"]]
        rec["starts"]+=int(e["op"]=="start");rec["last_seq"]=e["seq"]
    result={"jobs":pairs}
elif f=="routes":
    result={"routes":{x["path"]:[x["primary"]]+([x["fallback"]] if x["fallback"] else []) for x in w["endpoint_registry"]},"services":{x["id"]:sorted(x["needs"]) for x in w["service_catalog"]}}
elif f=="batch":
    policy=w["schedule_policy"]
    records={i:{"status":"new","attempts":0,"last_time":0} for i in w["ordered_ids"]}
    seen=set()
    for e in sorted(w["receipts"],key=lambda e:e["ordinal"]):
        if e["receipt_id"] in seen:continue
        seen.add(e["receipt_id"])
        rec=records[e["item"]]
        rec["attempts"]+=1
        rec["status"]=e["outcome"]
        rec["last_time"]=e["time"]
    checkpoint=0
    for i in w["ordered_ids"]:
        if records[i]["status"]!="committed":break
        checkpoint+=1
    result={"records":records,"policy":{"max_attempts":policy["total_tries"],"base":policy["first_delay"],"cap":policy["max_delay"]},"checkpoint":checkpoint}
else:
    result={"rows":{}}
    for r in w["source_rows"]:
        result["rows"][r["id"]]={"id":r["id"],"grams":r["weight"]*(1000 if r["unit"]=="kg" else 1),"status":w["status_map"][r["stage"]],"region":r["region"].strip().lower(),"date":datetime.datetime.strptime(r["when"],"%Y/%m/%d" if "/" in r["when"] else "%d-%m-%Y").date().isoformat(),"note":r["note"].strip() if isinstance(r["note"],str) and r["note"].strip() else None}
(root/"state.json").write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
