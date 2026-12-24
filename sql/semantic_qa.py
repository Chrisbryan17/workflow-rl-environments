#!/usr/bin/env python3
"""Plausible business-logic mutation audit, independent of generic attack tests."""
import hashlib,json
from collections import Counter
from pathlib import Path
from oracle import expected
from grader import safe_query,strict_equal
ROOT=Path(__file__).resolve().parent
TASKS=ROOT/'tasks-v1'
def primary(f,l,p,q):
    if f=='orders':return q.replace("state='"+p['state']+"'", "state='void'")
    if f=='asof':return q.replace('p.effective_day<=s.day','p.effective_day<='+str(p['cutoff']))
    if f=='reconcile':return q.replace("status='posted'","status='pending'")
    if f=='weighted':
        return q.replace('SUM(qty*unit_milli)','SUM(unit_milli)') if l==0 else q.replace('10000*SUM(passed_qty)','10000*COUNT(*)')
    if f=='hierarchy':
        return q.replace('SELECT id,id FROM team UNION ALL SELECT tree.anchor,t.id FROM tree JOIN team t ON t.parent=tree.node','SELECT id,id FROM team')
    return q.replace('MIN(day)','MAX(day)')
def secondary(f,l,q):
    if f=='orders':return q.replace('day DESC, revision_id DESC','day DESC')
    if f=='asof':return q.replace('effective_day DESC, revision_id DESC','effective_day DESC').replace('effective_day DESC,revision_id DESC','effective_day DESC')
    if f=='reconcile' and l==2:return q.replace('posting_day DESC,id DESC','posting_day DESC')
    if f=='weighted' and l==2:return q.replace('pass_bp DESC,vendor','pass_bp ASC,vendor')
    if f=='cohort' and l>0:return q.replace('e.day>f.first_day','e.day>=f.first_day')
    if f=='hierarchy' and l>0:return q.replace("AND status='posted'","")
    return None
def probe(query,paths,spec):
    unequal=[]
    for p in paths:
        result=safe_query(p,query,spec['columns'])
        unequal.append(not strict_equal(result,expected(p,spec)))
    return unequal
def main():
    entries=[]; c=Counter()
    for t in sorted(TASKS.iterdir()):
        if not t.is_dir():continue
        s=json.loads((t/'tests'/'spec.json').read_text())
        q=(t/'solution'/'reference.sql').read_text()
        paths=[t/'environment'/'input.db']+sorted((t/'tests').glob('holdout-*.db'))
        m=primary(s['family'],s['level'],s['params'],q)
        assert m!=q,t.name
        failed=probe(m,paths,s)
        assert any(failed),(t.name,'semantic mutant escaped')
        c['primary_rejected']+=1;c['primary_panel_differences']+=sum(failed)
        d={'task':t.name,'primary_changed_panels':failed}
        b=secondary(s['family'],s['level'],q)
        if b:
            assert b!=q
            x=probe(b,paths,s)
            c['secondary_tested']+=1;c['secondary_rejected']+=any(x);c['secondary_panel_differences']+=sum(x)
            d['secondary_changed_panels']=x
        entries.append(d)
    assert c['primary_rejected']==60
    out={'ok':True,'counts':dict(c),'notes':'Each mutant remains valid SQL and retains output aliases; rejection requires actual result mismatch against independent oracle. Secondary tie or edge mutant may legitimately survive sparse fixtures, and is not claimed as universal.', 'details':entries}
    dest=ROOT/'semantic-receipt.json';assert not dest.exists()
    dest.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
    print(json.dumps(out['counts'],sort_keys=True))
if __name__=='__main__':main()

