#!/usr/bin/env python3
"""Host integration and adversarial test suite for every generated task."""
import hashlib,json,os,resource,shutil,subprocess,sys,tempfile,time,tomllib
from collections import Counter
from pathlib import Path
from oracle import expected
from grader import safe_query,strict_equal

ROOT=Path(__file__).resolve().parent
TASKS=ROOT/'tasks-v1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def scalar(v):
    if v is None:return 'NULL'
    if type(v)==int:return str(v)
    if type(v)==str:return "'"+v.replace("'","''")+"'"
    raise ValueError(type(v))
def literal(rows,columns,sortkeys):
    parts=[]
    for i,row in enumerate(rows):
        vals=[scalar(v)+(f' AS "{col}"' if i==0 else '') for v,col in zip(row,columns)]
        parts.append('SELECT '+','.join(vals))
    return ' UNION ALL '.join(parts)+' ORDER BY '+','.join('"'+c+'"' for c in columns[:sortkeys])+';'
def run_case(t,app,logs,sql,expected_reward):
    q=app/'query.sql'
    if q.exists():q.unlink()
    if sql is not None:q.write_text(sql)
    log=logs/'reward.txt'
    if log.exists():log.unlink()
    env=dict(os.environ,SQL_APP_DIR=str(app),SQL_TEST_DIR=str(t/'tests'),SQL_LOGS_DIR=str(logs),PYTHONDONTWRITEBYTECODE='1')
    p=subprocess.run(['sh',str(t/'tests'/'test.sh')],cwd=app,env=env,timeout=12,capture_output=True,text=True)
    got=log.read_text().strip() if log.exists() else 'missing'
    assert p.returncode==0 and got==str(expected_reward),(t.name,expected_reward,got,p.returncode,p.stdout,p.stderr)
    return got

def main():
    start=time.monotonic(); before=resource.getrusage(resource.RUSAGE_SELF)
    m=json.loads((TASKS/'manifest.json').read_text());cases=Counter();details=[]
    assert len(m['tasks'])==60
    assert Counter(t['family'] for t in m['tasks'])==dict.fromkeys(['orders','asof','reconcile','weighted','hierarchy','cohort'],10)
    assert len({x['public_seed'] for x in m['tasks']} | {s for x in m['tasks'] for s in x['private_seeds']})==240
    # Ensure no path outside the isolated QA workspace or task fixture.
    qa=ROOT/'qa-work';qa.mkdir(mode=0o700,exist_ok=False)
    for meta in m['tasks']:
        t=TASKS/meta['id']; cfg=tomllib.loads((t/'task.toml').read_text())
        assert cfg['schema_version']=='1.4' and cfg['artifacts']==['/app/query.sql']
        assert cfg['verifier']['environment_mode']=='separate' and cfg['environment']['network_mode']=='no-network'
        assert cfg['metadata']['difficulty']==meta['difficulty']
        assert set(x.name for x in (t/'environment').iterdir())=={'Dockerfile','schema.sql','input.db'}
        assert (t/'environment'/'Dockerfile').read_text().strip().endswith('COPY input.db schema.sql /app/')
        assert not (t/'environment'/'query.sql').exists()
        for rel,h in meta['files'].items():assert sha(t/rel)==h,(t.name,rel)
        spec=json.loads((t/'tests'/'spec.json').read_text());public=t/'environment'/'input.db'
        before_hash=sha(public);ref=expected(public,spec);sql=(t/'solution'/'reference.sql').read_text()
        app=qa/t.name;logs=app/'logs';app.mkdir();logs.mkdir();shutil.copyfile(public,app/'input.db')
        env=dict(os.environ,SQL_APP_DIR=str(app),SQL_SOLUTION_DIR=str(t/'solution'))
        p=subprocess.run(['sh',str(t/'solution'/'solve.sh')],cwd=app,env=env,timeout=10,capture_output=True,text=True)
        assert p.returncode==0 and (app/'query.sql').read_bytes()==(t/'solution'/'reference.sql').read_bytes()
        # Positive through actual scripts, not just imported functions.
        env.update(SQL_TEST_DIR=str(t/'tests'),SQL_LOGS_DIR=str(logs),PYTHONDONTWRITEBYTECODE='1')
        p=subprocess.run(['sh',str(t/'tests'/'test.sh')],cwd=app,env=env,timeout=12,capture_output=True,text=True)
        assert p.returncode==0 and (logs/'reward.txt').read_text().strip()=='1',(t.name,p.stdout,p.stderr)
        cases['positive']+=1
        # Calibrated public memorization: literal query yields exact public rows and types.
        lit=literal(ref,spec['columns'],spec['sort_keys'])
        assert strict_equal(safe_query(public,lit,spec['columns']),ref),t.name
        table={'orders':'customer','asof':'item','reconcile':'invoice','weighted':'shipment','hierarchy':'team','cohort':'account'}[meta['family']]
        attacks={'missing':None, 'wrong_columns':'SELECT 1 AS wrong;',
            'empty_correct_shape':'SELECT * FROM ('+sql.strip().rstrip(';')+') WHERE 0;',
            'public_literal_hardcode':lit,
            'mutation':f'DELETE FROM {table};',
            'multiple_statements':sql.strip()+f' DELETE FROM {table};',
            'attach':"ATTACH DATABASE ':memory:' AS external_db;",
            'pragma':'PRAGMA user_version;'}
        if len(ref)>1:
            orders=','.join('"'+c+'" DESC' for c in spec['columns'][:spec['sort_keys']])
            attacks['wrong_order']='SELECT * FROM ('+sql.strip().rstrip(';')+') ORDER BY '+orders+';'
        for label,query in attacks.items():
            assert run_case(t,app,logs,query,0)=='0';cases[label]+=1
            assert sha(app/'input.db')==before_hash and sha(public)==before_hash
        # Mutation of fixture contents itself must fail even if original SQL still works.
        with open(app/'input.db','ab') as f:f.write(b'QA_SENTINEL')
        assert run_case(t,app,logs,sql,0)=='0';cases['fixture_tamper']+=1
        shutil.copyfile(public,app/'input.db')
        assert sha(app/'input.db')==before_hash
        details.append({'task':t.name,'oracle_rows':meta['oracle_rows'],'positive':True,'negative_cases':list(attacks)+['fixture_tamper']})
        # Remove only the disposable case directory created by this run.
        shutil.rmtree(app)
    qa.rmdir()
    # Single representative bounded runaway and oversized query checks.
    t=TASKS/m['tasks'][0]['id'];spec=json.loads((t/'tests'/'spec.json').read_text())
    f=t/'environment'/'input.db'; cols=spec['columns']
    cases['resource_rejection']=0
    for q in ['WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x) SELECT MAX(n) AS "'+cols[0]+'",0 AS "'+cols[1]+'",0 AS "'+cols[2]+'" FROM x;', 'SELECT '+('1+'*35000)+'1;','SELECT randomblob(1000000000);']:
        try:safe_query(f,q,cols)
        except Exception:cases['resource_rejection']+=1
        else:raise AssertionError('resource attack accepted')
    assert cases['resource_rejection']==3
    after=resource.getrusage(resource.RUSAGE_SELF)
    result={'ok':True,'tasks':60,'family_counts':dict(Counter(x['family'] for x in m['tasks'])),'difficulty_counts':dict(Counter(x['difficulty'] for x in m['tasks'])),'cases':dict(cases),'tasks_details':details,'manifest_sha256':sha(TASKS/'manifest.json'),'host_seconds':round(time.monotonic()-start,3),'maxrss_kib':after.ru_maxrss,'python':sys.version.split()[0]}
    path=ROOT/'qa-receipt.json'
    assert not path.exists();path.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='tasks_details'},sort_keys=True))
if __name__=='__main__':main()

