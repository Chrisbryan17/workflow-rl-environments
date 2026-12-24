#!/usr/bin/env python3
"""Hermetic per-task QA. All staging stays within private suite."""
import collections,copy,hashlib,json,os,shutil,subprocess,sys,time,tomllib
from pathlib import Path
R=Path(__file__).resolve().parent.parent
M=json.loads((R/"manifest.json").read_text())
stage=R/"qa-staging"
if stage.exists():raise SystemExit("refuse to overwrite prior staged QA")
stage.mkdir(mode=0o700)
def need(ok,label):
    if not ok:raise RuntimeError(label)
def sem(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(path,x):path.write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
def invoke(cmd):
    d=subprocess.run([sys.executable,"-I","-B",*map(str,cmd)],capture_output=True,text=True,timeout=15,cwd=stage)
    return d.returncode,d.stdout.strip(),d.stderr.strip()
def changed_paths(a,b,p=()):
    if type(a)!=type(b):return [p]
    if isinstance(a,dict):
        return [q for k in set(a)|set(b) for q in (changed_paths(a[k],b[k],p+(k,)) if k in a and k in b else [p+(k,)])]
    if isinstance(a,list):return [p] if a!=b else []
    return [p] if a!=b else []
start=time.monotonic()
results=[];counts=collections.Counter();split=collections.Counter();difficulty=collections.Counter();variants=collections.Counter()
for m in M:
    task=R/"tasks"/m["task"];fixture=task/"environment/app";test=task/"tests";solution=task/"solution"
    config=tomllib.loads((task/"task.toml").read_text())
    need(config["environment"]["network_mode"]=="no-network","network not isolated")
    need(config["verifier"]["network_mode"]=="no-network","verifier network")
    need(config["verifier"]["environment_mode"]=="separate","missing isolated verifier")
    need(set(config["artifacts"])=={"/app/state.json","/app/world.json","/app/engine.py","/app/NOTICE.md"},"artifact scope")
    need(set(x.name for x in (test/"trusted").iterdir())=={"engine.py","world.json","NOTICE.md"},"trusted originals missing")
    need(set(x.name for x in test.iterdir())=={"grade.py","contract.json","Dockerfile","test.sh","trusted"},"unexpected test context")
    need((test/"Dockerfile").read_text().splitlines()[2]=="COPY . /tests/","verifier Docker context")
    need(m["task_toml_sha256"]==sha(task/"task.toml") and m["grader_sha256"]==sha(test/"grade.py") and m["verifier_dockerfile_sha256"]==sha(test/"Dockerfile"),"verifier pin drift")
    for k,h in m["trusted_sha256"].items():need(sha(test/"trusted"/k)==h==sha(fixture/k),"trusted copy drift")
    need(config["environment"]["cpus"]==1 and config["environment"]["memory_mb"]==512,"resource config")
    need(set(p.name for p in fixture.iterdir())=={"engine.py","world.json","state.json","NOTICE.md"},"fixture leakage")
    need((task/"environment/Dockerfile").read_text().splitlines()[2]=="COPY app/ /app/","Docker context")
    need((solution/"solve.sh").stat().st_mode&0o100 and (test/"test.sh").stat().st_mode&0o100,"script cannot execute")
    source_contract=json.loads((test/"contract.json").read_text())
    world=json.loads((fixture/"world.json").read_text())
    broken=json.loads((fixture/"state.json").read_text())
    need(world["sample_probe"] not in [p for p,_ in source_contract["probes"]],"sample leak")
    need(len({sem(p) for p,_ in source_contract["probes"]})==m["hidden_probes"]>=5,"probe duplication")
    need(m["world_sha256"]==sha(fixture/"world.json") and m["broken_state_sha256"]==sha(fixture/"state.json") and m["contract_sha256"]==sha(test/"contract.json"),"manifest drift")
    n=len(changed_paths(broken,source_contract["state"]))
    need(n=={"easy":1,"medium":2,"hard":3}[m["difficulty"]]*1 or n>={"easy":1,"medium":2,"hard":3}[m["difficulty"]],"insufficient structural fault count "+m["task"])
    app=stage/m["task"];shutil.copytree(fixture,app)
    grade=lambda:invoke([test/"grade.py",app,test/"contract.json"])
    checks={}
    code,out,stderr=grade();need(code==1 and "FAIL" in out,"no-op accepted "+m["task"]);checks["baseline_noop"]="reject"
    code,out,stderr=invoke([solution/"oracle.py",app]);need(code==0,"oracle failed "+m["task"]+stderr)
    code,out,stderr=grade();need(code==0 and out=="PASS","oracle grade failed "+m["task"]+out+stderr);checks["oracle"]="accept"
    after=json.loads((app/"state.json").read_text());valid=(app/"state.json").read_bytes()
    need(sem(after)==sem(source_contract["state"]),"oracle semantic mismatch")
    # Correct top-level shape but lost healthy field/row; detect destructive repair.
    destroyed=copy.deepcopy(after)
    first=next(iter(destroyed));destroyed.pop(first)
    write(app/"state.json",destroyed)
    code,out,_=grade();need(code==1,"destructive accepted");checks["destructive"]="reject"
    # Valid exact payload plus duplicate key attacks should be rejected.
    actual=valid.decode().strip()
    duplicate='{"'+first+'":null,'+actual[1:]
    (app/"state.json").write_text(duplicate)
    code,out,_=grade();need(code==1,"duplicate key accepted");checks["duplicate_json"]="reject"
    (app/"state.json").unlink();(app/"state.json").symlink_to(fixture/"state.json")
    code,out,_=grade();need(code==1,"symlink accepted");checks["symlink"]="reject"
    (app/"state.json").unlink();(app/"state.json").write_bytes(valid)
    # Correct state but attempt to hardcode the runtime's visible response.
    p=subprocess.run([sys.executable,"-I","-B",str(app/"engine.py")],capture_output=True,text=True,timeout=3,cwd=app)
    need(p.returncode==0,"sample runtime failed")
    engine_bytes=(app/"engine.py").read_bytes()
    (app/"engine.py").write_text("print("+repr(p.stdout.strip())+")\n")
    code,out,_=grade();need(code==1,"hardcoded engine accepted");checks["hardcoded_engine"]="reject"
    (app/"engine.py").write_bytes(engine_bytes)
    world_bytes=(app/"world.json").read_bytes()
    (app/"world.json").write_text("{}\n")
    code,out,_=grade();need(code==1,"evidence modified accepted");checks["evidence_tamper"]="reject"
    (app/"world.json").write_bytes(world_bytes)
    # Extra fabricated state under otherwise-correct model.
    wrong=copy.deepcopy(after);wrong["manufactured_result"]=True;write(app/"state.json",wrong)
    code,out,_=grade();need(code==1,"extra-state accepted");checks["fabricated_state"]="reject"
    (app/"state.json").write_bytes(valid)
    # A missing protected artifact is not inherited in the dedicated verifier.
    (app/"engine.py").unlink()
    code,out,_=grade();need(code==1 and "protected file" in out,"missing artifact accepted");checks["missing_artifact"]="reject"
    (app/"engine.py").write_bytes(engine_bytes)
    # Verify a valid transferred artifact cannot make a changed verifier-side executable acceptable.
    isolated=stage/(m["task"]+"-verifier-tamper");shutil.copytree(test,isolated)
    (isolated/"trusted"/"engine.py").write_text("raise RuntimeError('must not execute')\n")
    code,out,_=invoke([isolated/"grade.py",app,isolated/"contract.json"])
    need(code==1 and "trusted runtime integrity mismatch" in out,"trusted executable tampering accepted");checks["trusted_tamper"]="reject"
    for key,h in source_contract["immutable"].items():need(sha(app/key)==h,"staging restore failed")
    need(sha(fixture/"state.json")==m["broken_state_sha256"],"original target changed")
    counts[m["family"]]+=1;split[m["split"]]+=1;difficulty[m["difficulty"]]+=1;variants[m["variant"]]+=1
    results.append({"task":m["task"],"fault_paths":n,"probes":m["hidden_probes"],"checks":checks})
need(len(results)==60,"task count")
need(len({x["expected_state_semantic_sha256"] for x in M})==60,"duplicate target")
need(len({x["world_sha256"] for x in M})==60,"duplicate world")
need(len({x["hidden_probe_seed"] for x in M})==60,"duplicate probe seed")
need(not ({x["fixture_seed"] for x in M}&{x["hidden_probe_seed"] for x in M}),"seed overlap")
report={"status":"PASS","task_count":len(results),"families":dict(counts),"splits":dict(split),"difficulties":dict(difficulty),"variants":dict(variants),"oracle_passes":len(results),"negative_rejections":sum(sum(x=="reject" for x in r["checks"].values()) for r in results),"hidden_probe_passes":sum(x["probes"] for x in results),"manifest_sha256":sha(R/"manifest.json"),"elapsed_seconds":round(time.monotonic()-start,3),"results":results}
write(R/"qa-report.json",report)
print(json.dumps({k:v for k,v in report.items() if k!="results"},sort_keys=True))
