#!/usr/bin/env python3
"""Isolated verifier: only exact hidden truth comparison and input identity.

World and result are untrusted data. This does not run the reference agent,
generate solutions, evaluate submitted code, or load a pickle.
"""
import hashlib,json,os,stat,sys
from pathlib import Path

LIMIT=2*1024*1024
def safe_read(path):
    flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    fd=os.open(path,flags)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>LIMIT:
            raise ValueError("not ordinary bounded file")
        buf=bytearray()
        while True:
            chunk=os.read(fd,min(65536,LIMIT+1-len(buf)))
            if not chunk:break
            buf.extend(chunk)
            if len(buf)>LIMIT:raise ValueError("oversize file")
        return bytes(buf)
    finally:os.close(fd)

def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate key")
        d[k]=v
    return d
def no_nonfinite(x):raise ValueError("non-finite")
def strict_load(b):
    return json.loads(b.decode("utf-8"),object_pairs_hook=no_duplicates,parse_constant=no_nonfinite)

def same(a,b):
    if type(a) is not type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b

def main():
    app=Path(sys.argv[1]); truth=Path(sys.argv[2])
    try:
        expected=strict_load(safe_read(truth))
        world=safe_read(app/"world.json")
        if hashlib.sha256(world).hexdigest()!=expected["world_sha256"]:raise ValueError("world identity")
        result=strict_load(safe_read(app/"result.json"))
        if not same(result,expected["result"]):raise ValueError("not exact")
    except (OSError,ValueError,TypeError,KeyError,RecursionError,UnicodeError):
        print("FAIL: output/identity/schema check")
        return 1
    print("PASS")
    return 0
if __name__=="__main__":sys.exit(main())

