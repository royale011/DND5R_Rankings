"""Reproduce and publish a measured revision while retaining every parent action archive."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sqlite3

from . import basis
from .contracts import ENVIRONMENTS
from .release import _name,_pack_file,_restore,declared_files,hydrate
from .scoring import Scores
from .storage import PUBLIC,atomic_bytes,checksum,copy_snapshot,read_only,write_json


def load(path):return json.loads(Path(path).read_bytes())


def parent_stage(root,parent,out,*,donors=()):
    """Stage independent copies verified against the parent release, including SQLite shards."""
    root=Path(root).resolve();out=Path(out).resolve()
    original=root/'releases'/_name(parent)/'release.json';doc=load(original)
    if not doc['verification']['complete'] or out.is_relative_to(root) or (out/'release.json').exists():
        raise ValueError('Use a separate unpublished staging directory and a verified parent')
    out.mkdir(parents=True,exist_ok=True)
    sources=[root/'local'/parent,*map(Path,donors)]
    for name,rec in doc['files'].items():
        dest=out/_name(name)
        if dest.is_file():
            if dest.stat().st_size!=rec['bytes'] or checksum(dest)!=rec['sha256']:
                raise ValueError(('A modified file is already in this stage',name))
            if dest.stat().st_nlink==1:continue
        for donor in sources:
            candidate=donor/name
            if candidate.is_file() and candidate.stat().st_size==rec['bytes'] and checksum(candidate)==rec['sha256']:
                copy_snapshot(candidate,dest,rec['sha256'])
                break
        else:_restore(root,dest,rec)
    return {'parent':parent,'manifest_sha256':checksum(original),'files':len(doc['files'])}


def install(stage,base,receipt):
    """Each correction names exact before and after bytes. Original hardlinks are never written through."""
    stage,receipt=Path(stage),Path(receipt)
    if (stage/'release.json').exists():raise ValueError('Immutable release')
    r=load(receipt)
    if not r['complete'] or (r['parent'],r['parent_manifest'])!=(base['version'],base['sha256']):
        raise ValueError('Correction targets a different publication')
    for name,s in r['replacements'].items():
        before=base['files'].get(_name(name),{}).get('sha256');source=receipt.parent/name;target=stage/name
        previous=checksum(target) if target.is_file() else None
        if before!=s['before'] or checksum(source)!=s['after'] or previous not in {before,s['after']}:
            raise ValueError(('Unverified replacement',name))
    for name,s in r['replacements'].items():
        target=stage/name
        if not target.is_file() or checksum(target)!=s['after']:
            tmp=stage/('.revision-'+name)
            shutil.copyfile(receipt.parent/name,tmp);os.replace(tmp,target)


def scores(stage,root,parent,receipt):
    """Rerun only affected levels. Compare both parties in every printed and historical environment."""
    stage=Path(stage);root=Path(root);r=load(receipt)
    previous=hydrate(root,('baseline.sqlite3','score-basis.sqlite3','score-update.json'),version=parent)
    old=Scores(previous);old_values=old.evaluate();old_receipt=load(previous/'score-update.json')
    targets={tuple(c) for c in r['affected_score_coordinates']}
    original=previous/'score-basis.sqlite3';copy=stage/'.working-score-basis.sqlite3'
    if not r['complete'] or r['parent']!=parent or (stage/'release.json').exists():raise ValueError('Invalid score staging')
    shutil.copyfile(original,copy)
    details=basis.refresh(stage,targets,domains=('function',),destination=copy,current=True)
    with closing(read_only(stage/'function-damage-gates.sqlite3')) as gate,closing(sqlite3.connect(copy)) as out:
        for key,t,env in targets:
            g=gate.execute('SELECT cap_start_score,record FROM gate_tier WHERE who=? AND tier=? AND environment=?',(key,t,env)).fetchone()
            q=out.execute('UPDATE gate SET cap_start_score=?,evidence=? WHERE subject=? AND tier=? AND environment=?',
                          (*g,old.by_key[key].id,t,ENVIRONMENTS.index(env)))
            if q.rowcount!=1:raise ValueError(('unmapped gate',key,t,env))
        out.commit()
        if out.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Invalid revised score database')
    new=Scores(stage,copy.name);values=new.evaluate();changes=[];switches=set()
    if set(values)!=set(old_values):raise ValueError('A correction may not implicitly alter the roster')
    for k,now in sorted(values.items()):
        prior=old_values[k];prev={a.environment:a for a in (prior.primary,prior.alternate)}
        if now.primary.environment!=prior.primary.environment:switches.add(k[0])
        for a in (now.primary,now.alternate):
            b=prev[a.environment];parties=[x-y for x,y in zip(a.party_pp,b.party_pp,strict=True)]
            if (*k,a.environment) not in targets:
                if (a.cap_start,a.continuous,a.party_pp)!=(b.cap_start,b.continuous,b.party_pp):raise ValueError(('unrelated change',k,a.environment))
            elif a.cap_start!=b.cap_start or a.continuous!=b.continuous or any(abs(x)>1e-12 for x in parties):
                changes.append(dict(subject=k[0],tier=k[1],environment=a.environment,before=b.continuous,after=a.continuous,
                                    team_delta_pp=parties,previous_cap=b.cap_start,current_cap=a.cap_start))
    os.replace(copy,stage/'score-basis.sqlite3')
    q=load(stage/'function-damage-gates.json')
    linked={k:q[k] for k in ('damage_edition','damage_db_sha256','function_current_sha256','gate_db_sha256')}
    note={**old_receipt,'complete':True,'prior':parent,'prior_matrix_sha256':checksum(original),
          'matrix_sha256':checksum(stage/'score-basis.sqlite3'),'function_sha256':linked['function_current_sha256'],
          'functional_stage_view_sha256':checksum(stage/'function-class-facets.sqlite3'),
          'qualification':linked,'domains':{'function':details},'gate_changes':sum(x['previous_cap']!=x['current_cap'] for x in changes),
          'changed_environment_scores':changes,'all_compared_environments':2*len(values),
          'whole_career_environment_switches':sorted(switches),'changed_domain_receipt_sha256':checksum(Path(receipt))}
    write_json(stage/'score-update.json',note);return note


def seal(stage,root,parent,*,receipts=(),activate=True):
    """Hash unchanged artifacts against the parent and verify numerical domains before pointing at the revision."""
    from .validation import release_proof
    stage,root=Path(stage),Path(root);prior=root/'releases'/_name(parent)/'release.json';old=load(prior)
    changed={};verified=set();files=dict(old['files'])
    if (stage/'release.json').exists():raise ValueError('Revision input must be unpublished')
    receipts=tuple(Path(r) for r in receipts)
    receipt_hashes={r.name:checksum(r) for r in receipts}
    if len(receipts)!=len(receipt_hashes):raise ValueError('Ambiguous revision receipt names')
    for r in receipts:
        evidence=load(r)
        if not evidence['complete'] or (evidence['parent'],evidence['parent_manifest'])!=(parent,checksum(prior)):
            raise ValueError(('wrong parent for revision evidence',r.name))
        for n,claim in evidence['replacements'].items():
            if claim['before']!=files.get(_name(n),{}).get('sha256') or checksum(stage/n)!=claim['after']:
                raise ValueError(('uninstalled or modified correction',n))
    required=declared_files(stage)
    additions={n for r in receipts for n in load(Path(r)).get('replacements',{})}
    for n in sorted(set(files)|set(required)|additions):
        p=stage/_name(n);h=checksum(p)
        if n in required and h!=required[n]:raise ValueError(('domain receipt disagrees',n))
        if files.get(n,{}).get('sha256')!=h:
            files[n]=_pack_file(p,root,verified);changed[n]=h
    if not changed:raise ValueError('No release changes')
    proof=release_proof(stage,deep=True)
    if proof.get('complete') is not True:raise ValueError(('unfinished verification',proof['pending']))
    if receipt_hashes!={r.name:checksum(r) for r in receipts}:raise ValueError('Domain evidence changed during verification')
    proof['revision']={'parent':parent,'parent_manifest_sha256':checksum(prior),'changed_files':changed,
                       'receipts':receipt_hashes}
    digest=hashlib.sha256(json.dumps([checksum(prior),changed,proof['revision']['receipts']],sort_keys=True).encode()).hexdigest()
    version=parent.split('-strength-')[0]+'-strength-'+digest[:16]
    manifest=root/'releases'/version/'release.json';doc={'schema':old['schema'],'version':version,'files':files,'verification':proof}
    if manifest.exists() and load(manifest)!=doc:raise ValueError('A different revision has the same name')
    write_json(manifest,doc)
    if activate:write_json(root/'current.json',{'release':version,'manifest_sha256':checksum(manifest)})
    return {'version':version,'changed_files':list(changed),'objects':len(verified),'verified':proof['current_observations']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('step',choices=('stage','install','scores','seal'))
    p.add_argument('--parent',required=True);p.add_argument('--stage',type=Path,required=True);p.add_argument('--donor',type=Path,action='append',default=[])
    p.add_argument('--receipt',type=Path,action='append',default=[]);p.add_argument('--root',type=Path,default=PUBLIC);p.add_argument('--no-activate',action='store_true')
    a=p.parse_args();mf=a.root/'releases'/_name(a.parent)/'release.json';base=load(mf)|{'sha256':checksum(mf)}
    if a.step=='stage':res=parent_stage(a.root,a.parent,a.stage,donors=a.donor)
    elif a.step=='install':
        for r in a.receipt:install(a.stage,base,r)
        res={'installed':len(a.receipt)}
    elif a.step=='scores':
        [r]=a.receipt;d=scores(a.stage,a.root,a.parent,r);res={'changes':d['changed_environment_scores'],'compared':d['all_compared_environments']}
    else:res=seal(a.stage,a.root,a.parent,receipts=a.receipt,activate=not a.no_activate)
    print(json.dumps(res,ensure_ascii=False))


if __name__=='__main__':main()
