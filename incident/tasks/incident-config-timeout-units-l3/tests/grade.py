#!/usr/bin/env python3
"""Hidden verifier. Compare typed structure, protected hashes, behavioral probes."""
from pathlib import Path
import sys,json,hashlib,subprocess,os,importlib.util

def exact(x): return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def parse_strict(text):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("duplicate JSON key")
            d[k]=v
        return d
    return json.loads(text,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))
def check(app,testfile):
    contract=json.loads(testfile.read_text())
    if app.is_symlink() or not app.is_dir():return "invalid app directory"
    for name,h in contract["immutable"].items():
        path=app/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=h:return "protected file changed"
    target=app/"state.json"
    if target.is_symlink() or not target.is_file() or target.stat().st_size>2_000_000:return "invalid target"
    state=parse_strict(target.read_text())
    if exact(state)!=exact(contract["state"]):return "state contract mismatch"
    # Dedicated verifier contains its own trusted, immutable implementation.
    # Agent artifacts are only hashed and parsed as data; no agent executable,
    # import, installed package, configuration or path is ever invoked.
    trusted=Path(__file__).resolve().parent/"trusted"
    if trusted.is_symlink() or not trusted.is_dir():return "trusted runtime unavailable"
    for name,h in contract["immutable"].items():
        path=trusted/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=h:return "trusted runtime integrity mismatch"
    trusted_world=parse_strict((trusted/"world.json").read_text())
    spec=importlib.util.spec_from_file_location("sealed_incident_engine",trusted/"engine.py")
    if spec is None or spec.loader is None:return "trusted runtime unavailable"
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for p,expected in contract["probes"]:
        try:
            observed=module.run(trusted_world,state,p)
            if exact(observed)!=exact(expected):return "runtime behavior mismatch"
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError):
            return "runtime behavior mismatch"
    return None
if __name__=="__main__":
    try:
        failure=check(Path(sys.argv[1]),Path(sys.argv[2]))
    except (OSError,ValueError,TypeError,KeyError,IndexError,subprocess.SubprocessError):
        failure="invalid or unavailable target/runtime"
    print("PASS" if failure is None else "FAIL: "+failure)
    sys.exit(0 if failure is None else 1)
