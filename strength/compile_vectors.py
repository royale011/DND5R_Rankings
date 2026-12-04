"""Recompile every public score operand from the measured domains, without a previous score matrix."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import argparse
import json
import math

from . import baseline,basis
from .contracts import LEVELS
from .release import hydrate
from .scoring import Scores
from .storage import ROOT,PUBLIC,atomic_bytes,checksum,csv_rows,new_database,read_only,write_json

CURVES=ROOT/'docs/work-notes/tier-adventure-days/field-trial/conversion.csv'
NAMES=ROOT/'docs/work-notes/published-coverage/identities.csv'
DOMAIN_FILES=('resource-index.sqlite3','public-scope.csv','damage.sqlite3','damage-score-reference.json',
              'damage-class-tiers.sqlite3','damage-class-ready.json','damage-manifest.json','function*.sqlite3','function*.json')


def compile_bank(domains,destination,*,identities=None,curves=CURVES,labels=NAMES):
    domains=Path(domains).resolve();out=Path(destination).resolve()
    if out==domains or out.is_relative_to(PUBLIC):raise ValueError('Choose a new working directory for recomputation')
    out.mkdir(parents=True,exist_ok=True)
    if (out/'release.json').is_file():raise ValueError('Do not replace a released edition')
    scope={r['identity']:r for r in csv_rows(domains/'public-scope.csv') if r['status']=='included'}
    take=set(scope) if identities is None else set(identities)
    if not take or take-scope.keys():raise ValueError(('unknown or empty admitted scope',sorted(take-scope.keys())))
    translations={r['身份']:r['中文'] for r in csv_rows(labels)} if labels.is_file() else {}
    pricing={int(r['Tier']):(float(r['净增中心pp']),float(r['档序中心']),float(r['每pp斜率'])) for r in csv_rows(curves)}
    if set(pricing)!={1,2,3,4}:raise ValueError('The four numerical calibration anchors are required')
    cap_file=domains/'function-damage-gates.sqlite3'
    gate_note=json.loads((domains/'function-damage-gates.json').read_bytes())
    if not gate_note.get('complete') or gate_note['gate_db_sha256']!=checksum(cap_file):raise ValueError('final numerical qualifications required')
    def name(key,shelf):return key+' [关联出版物]' if shelf=='related' else key
    with closing(read_only(cap_file)) as source:
        gates={(r['who'],r['tier'],r['environment']):(r['cap_start_score'],json.loads(r['record'])) for r in source.execute('SELECT * FROM gate_tier')}
    with closing(read_only(domains/'resource-index.sqlite3')) as rules,new_database(out/'baseline.sqlite3',baseline.SCHEMA) as db:
        db.executemany('INSERT INTO calibration VALUES(?,?,?,?)',[(t,*v) for t,v in sorted(pricing.items())])
        rows={r['identity']:dict(r) for r in rules.execute('SELECT * FROM career') if r['identity'] in take}
        shelves={(k,s) for k,s in rules.execute('SELECT DISTINCT identity,variant FROM shelf') if k in take and s in ('same','related')}
        if {k for k,s in shelves if s=='same'}!=take:raise ValueError('An admitted identity is missing its printed bookshelf')
        for sid,(key,shelf) in enumerate(sorted(shelves),1):
            r=rows[key];cap=int(scope[key]['level_limit']);label=name(key,shelf)
            if cap!=r['limit_level']:raise ValueError(('inconsistent printed level limit',key))
            db.execute('INSERT INTO subject VALUES(?,?,?,?,?,?,?,?,?,?,?)',(sid,label,key,r['class_name'],r['name'],translations.get(key) or r['name'],
                       scope[key]['source'],shelf,scope[key]['group'],scope[key]['role'],cap))
            for t,(lo,hi) in enumerate(LEVELS,1):
                if lo>cap:continue
                if any((label,t,e) not in gates for e in ('standard','setting')):raise ValueError(('missing stage qualification',label,t))
                db.execute('INSERT INTO tier VALUES(?,?,?,?)',(sid,t,min(hi,cap)-lo+1,'standard'))
    # The input domains own the individual observations. No published overall numbers enter this compilation.
    with basis.domain_readers(domains,current=True) as readers:
        def observed(key,lv,env,team,shelf):return basis.score_rows(readers,key,lv,env,team,shelf,current=True)
        def gate(key,t,env,shelf):return gates[name(key,shelf),t,env]
        measurements=basis.build(out,providers=observed,gate_provider=gate)
    atomic_bytes(out/'public-scope.csv',(domains/'public-scope.csv').read_bytes())
    proof={'complete':True,'kind':'score-compilation-from-domain-terms','admitted':len(take),'shelves':len(shelves),
           'calibration':checksum(curves),'gate_sha256':gate_note['gate_db_sha256'],'prior_scores_used':False,
           'coverage':measurements,'matrix_sha256':checksum(out/'score-basis.sqlite3')}
    write_json(out/'compile-receipt.json',proof)
    return proof


def compare_bank(folder,reference):
    candidate,original=Scores(folder),Scores(reference);new=candidate.evaluate();old=original.evaluate()
    high=0.;coordinates=0;endpoints=0
    for (key,t),r in new.items():
        historic=old[key,t]
        for a,b in ((r.primary,historic.primary),(r.alternate,historic.alternate)):
            if (a.displayed_score,a.environment,a.cap_start)!=(b.displayed_score,b.environment,b.cap_start):raise ValueError(('recomputed stage',key,t))
            high=max(high,*(abs(x-y) for x,y in zip(a.party_pp,b.party_pp,strict=True)));endpoints+=2
    for key,who in candidate.by_key.items():
        for lv in range(1,who.level_limit+1):
            for env in ('standard','setting'):
                for team in ('mixed','bard'):
                    a=candidate.level_terms(key,lv,env,team);b=original.level_terms(key,lv,env,team)
                    if [(x.term_id,x.group,x.default_weight) for x in a]!=[(x.term_id,x.group,x.default_weight) for x in b]:raise ValueError(('different task definitions',key,lv))
                    high=max(high,*(abs(x.raw_seat_pp-y.raw_seat_pp) for x,y in zip(a,b,strict=True)));coordinates+=len(a)
    if high>1e-8:raise ValueError(('reconstructed numerical data differ',high))
    return {'stages':len(new),'team_endpoints':endpoints,'level_coordinates':coordinates,'maximum_difference_pp':high}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);source=p.add_mutually_exclusive_group()
    source.add_argument('--domain-data',type=Path);source.add_argument('--edition')
    p.add_argument('--out',type=Path,required=True);p.add_argument('--identity',action='append');cmp=p.add_mutually_exclusive_group()
    cmp.add_argument('--compare-edition');cmp.add_argument('--compare-data',type=Path)
    a=p.parse_args();domains=a.domain_data or hydrate(PUBLIC,DOMAIN_FILES,version=a.edition)
    result=compile_bank(domains,a.out,identities=a.identity)
    if a.compare_edition or a.compare_data:
        previous=a.compare_data or hydrate(PUBLIC,('baseline.sqlite3','score-basis.sqlite3'),version=a.compare_edition)
        result['independent_comparison']=compare_bank(a.out,previous);write_json(a.out/'compile-receipt.json',result)
    print(json.dumps(result,ensure_ascii=False))
