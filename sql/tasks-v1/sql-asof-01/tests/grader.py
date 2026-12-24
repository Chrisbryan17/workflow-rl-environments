"""Isolated deterministic query verifier: fail closed, no arbitrary agent code."""
from pathlib import Path
import argparse,hashlib,json,sqlite3,stat
from oracle import expected

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def safe_query(db,sql,cols):
    if not isinstance(sql,str) or not sql.strip() or len(sql.encode())>65536:
        raise ValueError("invalid query length")
    # Fresh immutable read-only DB; one statement only, no arbitrary Python.
    conn=sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        conn.execute("PRAGMA query_only=ON")
        conn.enable_load_extension(False)
        funcs={'abs','avg','coalesce','count','dense_rank','ifnull','iif','length','lower','max','min','nullif','rank','round','row_number','sum','total','upper','lag','lead','first_value','last_value','group_concat','substr','trim','date','strftime','printf','format','instr','replace','typeof'}
        allowed={sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,sqlite3.SQLITE_RECURSIVE}
        def authorize(action,arg1,arg2,db_name,source):
            if action in allowed:
                if action==sqlite3.SQLITE_READ and (db_name!='main' or (arg1 or '').startswith('sqlite_')):
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_FUNCTION and (arg2 or '').lower() in funcs:return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        conn.set_authorizer(authorize)
        calls=[0]
        def progress():
            calls[0]+=1
            return int(calls[0]>20000) # bounded ~20M VM instructions
        conn.set_progress_handler(progress,1000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,2_000_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,65536)
        cur=conn.execute(sql)
        if cur.description is None:raise ValueError("query did not return rows")
        if [x[0] for x in cur.description]!=cols:raise ValueError("column contract mismatch")
        rows=cur.fetchmany(10001)
        if len(rows)>10000:raise ValueError("too many rows")
        return [tuple(r) for r in rows]
    finally:conn.close()

def strict_equal(a,b):
    return len(a)==len(b) and all(len(x)==len(y) and all(type(v) is type(w) and v==w for v,w in zip(x,y)) for x,y in zip(a,b))

def grade(query,public,testdir):
    testdir=Path(testdir); public=Path(public); spec=json.loads((testdir/'spec.json').read_text())
    # Dedicated verifier reuses its own original fixture; private fixtures never exposed.
    files=[public]+[testdir/f['name'] for f in spec['files'][1:]]
    if len(files)!=4:raise ValueError("invalid fixture panel")
    for path,meta in zip(files,spec['files']):
        if digest(path)!=meta['sha256']:raise ValueError("fixture integrity")
    if not Path(query).is_file() or Path(query).is_symlink():return False
    if not stat.S_ISREG(Path(query).stat().st_mode) or Path(query).stat().st_size>65536:return False
    sql=Path(query).read_text(encoding='utf-8')
    for path in files:
        ref=expected(path,spec)
        got=safe_query(path,sql,spec['columns'])
        if not strict_equal(got,ref):return False
    return True

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--query',required=True);p.add_argument('--public',required=True);p.add_argument('--tests',required=True);p.add_argument('--reward',required=True)
    a=p.parse_args(); reward=Path(a.reward);reward.parent.mkdir(parents=True,exist_ok=True)
    reward.write_text('0\n')
    try: ok=grade(a.query,a.public,a.tests)
    except Exception as ex:
        print("Rejected:",type(ex).__name__);ok=False
    reward.write_text('1\n' if ok else '0\n')
    print('PASS' if ok else 'FAIL')
if __name__=='__main__':main()

