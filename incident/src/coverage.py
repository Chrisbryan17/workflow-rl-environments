import hashlib,json,shutil,subprocess,sys,time
from pathlib import Path
R=Path(__file__).resolve().parent.parent
M=json.loads((R/"manifest.json").read_text())
D=R/"coverage-staging"
if D.exists():raise SystemExit("coverage-staging exists")
D.mkdir(mode=0o700)
def invoke(grade,app,c):
    p=subprocess.run([sys.executable,"-I","-B",str(grade),str(app),str(c)],capture_output=True,text=True,timeout=15,cwd=D)
    return p.returncode,p.stdout.strip()
out=[]
for m in M:
    task=R/"tasks"/m["task"];a=D/m["task"];app=a/"app";a.mkdir();shutil.copytree(task/"environment/app",app)
    t=task/"tests";contract=json.loads((t/"contract.json").read_text())
    c=a/"mutant-contract.json";mutant=dict(contract);mutant["state"]=json.loads((app/"state.json").read_text());c.write_text(json.dumps(mutant))
    replica=invoke(t/"grade.py",app,c)
    # Exact correct state through symlink, not a corrupt target: verifier must fail on provenance.
    correct=a/"correct.json";correct.write_text(json.dumps(contract["state"],sort_keys=True))
    (app/"state.json").unlink();(app/"state.json").symlink_to(correct)
    symlink=invoke(t/"grade.py",app,t/"contract.json")
    if symlink[0]!=1 or "invalid target" not in symlink[1]:raise RuntimeError("matching-content symlink accepted")
    out.append({"task":m["task"],"family":m["family"],"variant":m["variant"],"mutant_behavior_rejected":replica[0]==1 and "runtime behavior" in replica[1],"exact_content_symlink_rejected":True})
report={"tasks":len(out),"behavioral_only_mutant_rejections":sum(z["mutant_behavior_rejected"] for z in out),"matching_content_symlinks_rejected":len(out),"undetected":[z["task"] for z in out if not z["mutant_behavior_rejected"]],"results":out}
(R/"coverage-report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="results"}))
