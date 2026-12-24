from pathlib import Path
import hashlib,json,tomllib
from collections import Counter
root=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest={}
for line in (root/'SHA256SUMS').read_text().splitlines():
 h,n=line.split('  ',1)
 assert n not in manifest and n!='SHA256SUMS' and not Path(n).is_absolute() and '..' not in Path(n).parts
 p=root/n
 assert p.is_file() and not p.is_symlink() and sha(p)==h,n
 manifest[n]=h
expected=json.loads((root/'verification/source-task-hashes.json').read_text())
for name,h in expected.items():
 assert manifest[name]==h,name
seen=set()
for name,rel in [('ERP','erp/tasks'),('Incident','incident/tasks'),('SQL','sql/tasks-v1')]:
 tasks=sorted((root/rel).glob('*/task.toml'))
 assert len(tasks)==60
 for cfg in tasks:
  t=cfg.parent
  assert t.name not in seen,t.name
  seen.add(t.name)
  for f in ('instruction.md','environment/Dockerfile','solution/solve.sh','tests/test.sh'):
   assert (t/f).is_file(),(t,f)
  c=tomllib.loads(cfg.read_text())
  assert c['schema_version']=='1.4'
  assert c['verifier']['environment_mode']=='separate'
  assert c['environment']['network_mode']=='no-network'
  assert c['environment']['cpus']==1
  assert not any(p.is_symlink() for p in t.rglob('*'))
 print(name,len(tasks),'tasks')
assert len(seen)==180
print('Verified',len(manifest),'release file hashes;',len(expected),'unchanged original task artifacts;',len(seen),'unique tasks.')
