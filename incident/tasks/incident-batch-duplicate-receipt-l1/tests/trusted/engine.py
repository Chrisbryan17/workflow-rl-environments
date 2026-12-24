#!/usr/bin/env python3
"""Pure local toy runtime. No sockets, commands, service calls, or external IO."""
import json, sys
from pathlib import Path

def run(w,s,p):
    f=w["family"]
    if f=="config":
        c=s["policy"]
        return {"accept":p["feature"] in c["features"] and p["region"] in c["regions"] and p["elapsed_ms"]<=c["deadline_ms"],"retry":p["attempt"]<c["attempt_limit"] and p["status"] in c["retry_status"],"delay_ms":min(c["delay_cap_ms"],c["base_delay_ms"]*2**min(p["attempt"],12)),"dispatch_count":min(c["batch_limit"],p["pending"]),"parallelism":min(c["workers"],p["available"])}
    if f=="queue":
        eligible=[(v["last_seq"],k) for k,v in s["jobs"].items() if v["status"] in p["statuses"] and v["kind"] in p["kinds"] and v["last_seq"]<=p["through_seq"]]
        return {"jobs":[k for _,k in sorted(eligible)][:p["limit"]],"attempt_total":sum(s["jobs"][k]["starts"] for _,k in eligible)}
    if f=="routes":
        services=s["services"]; disabled=set(p["unavailable"])
        def ready(n,visited):
            if n in disabled or n in visited or n not in services: return False
            return all(ready(dep,visited|{n}) for dep in services[n])
        route=s["routes"].get(p["route"],[])
        chosen=next((n for n in route if ready(n,set())),None)
        return {"service":chosen,"status":"ok" if chosen else "unavailable","healthy_services":sorted(n for n in services if ready(n,set()))}
    if f=="batch":
        c=s["policy"]; rec=s["records"]; actions={}
        for k in p["ids"]:
            r=rec.get(k)
            if not r: actions[k]={"action":"unknown","delay":0};continue
            if r["status"]=="committed": actions[k]={"action":"skip","delay":0}
            elif r["status"]=="permanent" or r["attempts"]>=c["max_attempts"]: actions[k]={"action":"dead","delay":0}
            elif r["status"]=="temporary":
                delay=min(c["cap"],c["base"]*(2**max(r["attempts"]-1,0)))
                due=r["last_time"]+delay
                actions[k]={"action":"retry" if p["now"]>=due else "wait","delay":max(0,due-p["now"])}
            else: actions[k]={"action":"start","delay":0}
        return {"checkpoint":s["checkpoint"],"actions":actions,"attempt_total":sum(rec[k]["attempts"] for k in p["ids"] if k in rec)}
    if f=="migration":
        chosen=[r for r in s["rows"].values() if r["status"] in p["statuses"] and r["region"] in p["regions"] and r["date"]<=p["through_date"]]
        return {"ids":sorted(r["id"] for r in chosen),"total_grams":sum(r["grams"] for r in chosen),"missing_notes":sum(r["note"] is None for r in chosen)}
    raise ValueError("unknown toy family")

if __name__=="__main__":
    root=Path(__file__).parent
    w=json.loads((root/"world.json").read_text())
    s=json.loads((root/"state.json").read_text())
    p=json.load(sys.stdin) if len(sys.argv)==2 and sys.argv[1]=="--stdin" else w["sample_probe"]
    print(json.dumps(run(w,s,p),sort_keys=True,separators=(",",":"),allow_nan=False))
