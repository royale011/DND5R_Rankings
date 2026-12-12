"""Audit actual source projections, independently of scenario performance.

python -m strength.adventure.source_census --out /tmp/adventure-sources --workers 12
No score, win rate, or completeness of effect handlers can be inferred here.
"""
from __future__ import annotations
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import sys
from . import inputs, source_access
from .live_pilot import ROOT
from strength.physical_workers import Job, run_jobs


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def stamp(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_bytes(encoded(value)+b'\n');tmp.replace(path)


def selected(index=None):
    with inputs.full_vocabulary() as modules:
        subjects={key:dict(group=s.group,cls=s.cls,base=s.base,limit_level=s.limit) for key,s in modules[0].items()}
    if index:
        from strength.resources import Catalog
        with Catalog(index) as c:
            subjects={k:v for k,v in subjects.items() if c.admitted_identity(k)}
            for identity,row in subjects.items():
                career=c.conn.execute('SELECT limit_level FROM career WHERE identity=?',(identity,)).fetchone()
                if career is None or career['limit_level']!=row['limit_level']:
                    raise ValueError('source registry and selected index disagree on career limit: '+identity)
    return subjects


def one(identity,level,index=None,*,lineage=False):
    os.environ['DND5R_SOURCE_ONLY_ROSTER']='1'
    row=dict(identity=identity,level=level,scope='source-projection-only',ranking_eligible=False)
    try:
        if lineage:
            from . import source_review
            p=source_review.build(identity,level,index=index)
            row['review']=p['edition']
        else:
            p=source_access.build(identity,level,index=index)
        alternatives=[]
        for family in p['profiles']:
            for a in family['alternatives']:
                plan=a['planner']
                alternatives.append(dict(family=a['family'],alternative=a['alternative'],weight=family['weight'],
                    profile_sha256=a['profile_sha256'],status=a['status'],subjectRef=a.get('subjectRef'),
                    spellbook=len(a.get('representedSpellbook',[])),
                    grants=len(plan['grants']) if plan else None,
                    grant_bases=dict(Counter(a.get('grantBasis',{}).values())),
                    occupancy=a.get('occupancy'),gaps=a['gaps']))
                if lineage:
                    alternatives[-1]['review']=source_review.evidence(a)
        row.update(status='projected',input_sha256=p['input_sha256'],projection_sha256=stamp(p),
                   producers=p['producers'],projection_code=p['projection_sha256'],
                   evidence_code=p['evidence_sha256'],card_evidence_code=p['card_evidence_sha256'],
                   sources=p['sources'],source_spell_count=p['source_spell_count'],alternatives=alternatives)
    except Exception as e:
        # A failed producer is not an empty spell list and never a zero score.
        row.update(status='projection-error',error=dict(type=type(e).__name__,message=str(e)))
    return row


def partitions(cases, by_identity):
    """Share only source-loading work, never profiles, across levels."""
    grouped = {}
    for c in cases:
        key = c['identity'] if by_identity else stamp(c)
        grouped.setdefault(key, []).append(c)
    return [(stamp(group) if by_identity else stamp(group[0]),group) for group in grouped.values()]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--index',type=Path)
    parser.add_argument('--identity',action='append')
    parser.add_argument('--levels',type=int,nargs='+',default=[4,10,16,20])
    parser.add_argument('--workers',type=int)
    parser.add_argument('--per-identity',action='store_true',
                        help='one isolated process per subject, regenerate each level separately')
    parser.add_argument('--lineage',action='store_true',
                        help='reconcile the actual preparation records; keep gameplay grants separate')
    parser.add_argument('--group',help=argparse.SUPPRESS)
    parser.add_argument('--case',nargs=2,help=argparse.SUPPRESS)
    a=parser.parse_args();out=a.out.resolve()
    if out.is_relative_to(ROOT):raise ValueError('audit output must be outside the source tree')
    if a.case:
        write(out,one(a.case[0],int(a.case[1]),a.index,lineage=a.lineage));return
    if len(set(a.levels))!=len(a.levels) or any(not 1<=v<=20 for v in a.levels):raise ValueError('distinct actual levels 1..20 required')
    if a.group:
        for level in a.levels:
            key=stamp(dict(identity=a.group,level=level))
            target=out/(key+'.json')
            if target.exists():
                raise ValueError('refusing to overwrite an existing projection')
            write(target,one(a.group,level,a.index,lineage=a.lineage))
        return
    if out.exists():raise ValueError('use a new audit directory; do not combine evidence from different runs')
    subjects=selected(a.index);names=a.identity or list(subjects)
    if len(set(names))!=len(names) or any(n not in subjects for n in names):raise ValueError('unknown/duplicate public identity')
    requested=[dict(identity=n,level=lv) for n in names for lv in a.levels]
    cases=[c for c in requested if c['level']<=subjects[c['identity']]['limit_level']]
    excluded=[{**c,'status':'outside-published-career','limit_level':subjects[c['identity']]['limit_level']}
              for c in requested if c['level']>subjects[c['identity']]['limit_level']]
    index_record=None
    if a.index:
        index_record={n:hashlib.sha256((a.index/n).read_bytes()).hexdigest()
                      for n in ('resource-manifest.json','resource-index.sqlite3','public-scope.csv')}
    plan=dict(schema=1,scope='source-projection-only',ranking_eligible=False,variant='same',window=0,stock=0,paid=False,
              population='admitted-cold-input-intersection' if a.index else 'cold-input-registry',
              resource_index=index_record,subjects={n:subjects[n] for n in names},cases=cases,excluded=excluded,
              source_census_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    if a.per_identity:
        plan['process_scope']='one-identity'
    if a.lineage:
        from . import source_review
        plan['review']=source_review.EDITION
        plan['review_producers']=source_review.producer_hashes()
    write(out/'plan.json',plan)
    jobs=[]
    batches=partitions(cases,a.per_identity)
    for key,batch in batches:
        c=batch[0]
        argv=[sys.executable,'-m','strength.adventure.source_census']
        if a.lineage:argv.append('--lineage')
        if a.per_identity:
            argv+=['--group',c['identity'],'--levels',*[str(r['level']) for r in batch],'--out',str(out/'cases')]
        else:
            argv+=['--case',c['identity'],str(c['level']),'--out',str(out/'cases'/(key+'.json'))]
        if a.index:argv+=['--index',str(a.index.resolve())]
        jobs.append(Job(key,argv,cwd=ROOT,timeout=600 if a.lineage and a.per_identity else 180,
                        env={'PYTHONDONTWRITEBYTECODE':'1','DND5R_SOURCE_ONLY_ROSTER':'1'}))
    results=run_jobs(jobs,workers=a.workers);summary=Counter();groups={};errors=[];execution=[];fingerprints={};changes=[]
    completed={}
    for (key,batch),result in zip(batches,results,strict=True):
        # run_jobs reports in input order; enforce its key contract as well.
        if result.key!=key:raise RuntimeError('changed job/result ordering')
        record=asdict(result)
        if a.per_identity:record['case_keys']=[stamp(r) for r in batch]
        for stream in ('stdout','stderr'):
            data=record.pop(stream)
            if data:
                path=out/'logs'/f'{key}.{stream}.txt';path.parent.mkdir(exist_ok=True);path.write_bytes(data)
        execution.append(record)
        for c in batch:
            completed[stamp(c)]=result
    for c in cases:
        key=stamp(c)
        result=completed[key]
        path=out/'cases'/(key+'.json')
        if result.exitcode!=0 or result.error or result.timed_out or not path.exists():
            errors.append({**c,'reason':'worker did not produce a complete receipt','job':key});continue
        row=json.loads(path.read_bytes())
        if any(row.get(k)!=v for k,v in c.items()):
            raise ValueError('worker returned another subject or level')
        summary[row['status']]+=1
        if row['status']!='projected':errors.append({**c,**row['error']});continue
        if row.get('review')!=plan.get('review'):
            raise ValueError('mixed projection editions')
        for f in row['producers']+row['sources']:
            old=fingerprints.setdefault(f['path'],f['sha256'])
            if old!=f['sha256']:changes.append(f['path'])
        for alt in row['alternatives']:
            summary['alternatives:'+alt['status']]+=1
            for gap in alt['gaps']:
                k=gap['basis']+': '+gap['reason'];groups[k]=groups.get(k,0)+1
    if a.lineage and (plan['review_producers']!=source_review.producer_hashes() or
                      any(fingerprints.get(k)!=v for k,v in plan['review_producers'].items())):
        raise ValueError('changed review sources')
    report=dict(plan_sha256=stamp(plan),scope=plan['scope'],ranking_eligible=False,source_complete=False,
                cases=len(cases),status_counts=dict(summary),gap_counts=groups,producer_errors=errors,
                changed_inputs=sorted(set(changes)),source_file_hashes=fingerprints,execution=execution)
    if index_record and any(hashlib.sha256((a.index/n).read_bytes()).hexdigest()!=h for n,h in index_record.items()):
        raise RuntimeError('resource index changed during census')
    write(out/'report.json',report)
    print(json.dumps({k:report[k] for k in ('cases','status_counts','changed_inputs')},ensure_ascii=False))
    if changes:raise SystemExit('source changed during census; do not combine these results')
    if errors:raise SystemExit('one or more source projections unavailable; see report')


if __name__=='__main__':main()
