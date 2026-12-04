"""Reconstruct the Battle Smith's last missing pre-correction menus with every other input fixed."""
from contextlib import closing, nullcontext
from math import fsum
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import os
import sqlite3

from .assignment import policy
from .handoff import COLUMNS,atomic
from .named_defender import OFFICIAL,REVISION
from .store import LANES,connection,digest,file_sha,packed,unpack

MISSING=(13,14,15,16)
CONTROL=9
FILE='damage-battle-smith-pairs.sqlite3'


def setup(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS observation(level INTEGER,lane TEXT,profile TEXT,weight TEXT,
      current_fixed TEXT,old_menu TEXT,physics TEXT,proof BLOB,payload BLOB,
      PRIMARY KEY(level,lane,profile)) WITHOUT ROWID;''')


def coordinates(value):
    values=[value[view][attr] for attr in ('attributed','pct','unitAttributed') for view in ('N','own')]
    return tuple(values+[value[k] for k in ('base','unit','scarce','rich')])


def run_level(stage,work,level):
    from .cards import all_builds
    from .edition import retrieve,signed_key
    from .execute import calculate
    from .sampler import Sampler
    from .source_revision import needed,proven
    if level not in (*MISSING,CONTROL):raise ValueError(('unexpected counterfactual level',level))
    stage=Path(stage);work=Path(work);folder=work/str(level);folder.mkdir(parents=True,exist_ok=True)
    ed=policy()['edition'];rule=needed(OFFICIAL,level);scenario=digest({'resources':[],'scenes':[]})
    with closing(connection(stage/'damage.sqlite3')) as parent,closing(sqlite3.connect(folder/FILE)) as out:
        setup(out)
        person=parent.execute("SELECT id FROM identity WHERE identity=? AND shelf='same'",(OFFICIAL,)).fetchone()[0]
        for lane in LANES:
            cell=parent.execute('SELECT id FROM cell WHERE who=? AND level=? AND lane=?',(person,level,lane)).fetchone()[0]
            if not rule or not proven(parent,ed,cell,rule):raise ValueError(('corrected EFA parent still unsigned',level,lane))
        terms={(r['lane'],r['profile']):r for r in parent.execute('SELECT lane,profile,weight,receipt FROM current_fixed WHERE edition=? AND who=? AND level=?',(ed,person,level))}
        prev={(r[0],r[1]):(r[2],r[3]) for r in out.execute('SELECT lane,profile,weight,current_fixed FROM observation WHERE level=?',(level,))}
        seen=set()
        with patch('strength.damage.named_defender.official_source',lambda who:nullcontext()),Sampler(folder,'official','Artificer',level,local_only=True) as sampler:
            for card in all_builds(OFFICIAL,level):
                for lane in LANES:
                    key=lane,card.label;seen.add(key);ref=terms[key]
                    if str(card.weight)!=ref['weight']:raise ValueError(('fixed build share changed',level,key))
                    if prev.get(key)==(ref['weight'],ref['receipt']):continue
                    stored=retrieve(card,lane,OFFICIAL)
                    if stored:
                        value,p=stored;menu=p['raw_key']
                    else:
                        menu,observed,value=calculate(folder,OFFICIAL,'same',card,lane,source_version='v2.41.4',
                            scenario=scenario,local_only=True,sampler=sampler)
                        with closing(connection(folder/'damage-actions.sqlite3')) as graph:
                            execution=graph.execute('SELECT rules,body FROM evaluation WHERE menu=? AND physics=? AND measurement_key=?',
                                                    (menu,sampler.physics,observed)).fetchone()
                            if (not execution or digest(unpack(execution['body']))!=digest(value) or
                                    digest((menu,execution['rules'],sampler.physics,value))!=observed):
                                raise ValueError(('counterfactual differs from its physical action graph',level,lane,card.label))
                        p={'menu':menu,'measurement':observed,'physics':sampler.physics,'full_policy_and_opportunity_payment':True,
                           'rules':execution['rules'],'original_portfolio_signature':signed_key(card,lane)}
                    p={**p,'source_bundle':os.environ.get('DND5R_DAMAGE_SOURCE_BUNDLE'),'edition':ed,
                       'intervention':'suppress only the EFA Battle Smith correction to command, reach and shared Arcane Jolt'}
                    with out:
                        out.execute('INSERT OR REPLACE INTO observation VALUES(?,?,?,?,?,?,?,?,?)',
                            (level,lane,card.label,ref['weight'],ref['receipt'],menu,p['physics'],packed(p),packed(value)))
        if seen!=set(terms):raise ValueError(('counterfactual did not cover every funded profile',level,seen^set(terms)))
        return {'level':level,'fixed_lanes':len(seen),'already_saved':len(prev),'new_raw_tickets':sampler.issued}


def read(stage,*,candidate=None):
    from .source_revision import needed,proven
    stage=Path(stage);file=Path(candidate) if candidate else stage/FILE
    if not file.is_file():return {}
    ed=policy()['edition'];result={}
    with closing(connection(stage/'damage.sqlite3')) as base,closing(connection(file)) as pair:
        person=base.execute("SELECT id FROM identity WHERE identity=? AND shelf='same'",(OFFICIAL,)).fetchone()[0]
        for level in (*MISSING,CONTROL):
            for lane in LANES:
                cell=base.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(person,level,lane)).fetchone()[0]
                if not proven(base,ed,cell,needed(OFFICIAL,level)):raise ValueError(('printed correction changed',level,lane))
                rows=list(pair.execute('SELECT * FROM observation WHERE level=? AND lane=? ORDER BY profile',(level,lane)))
                ref=list(base.execute('''SELECT f.profile,f.weight,f.receipt,v.body FROM current_fixed f JOIN current_value v ON f.measurement=v.measurement
                    WHERE f.edition=? AND f.who=? AND f.level=? AND f.lane=? ORDER BY f.profile''',(ed,person,level,lane)))
                actual=[(r['profile'],r['weight'],r['current_fixed']) for r in rows]
                if not rows or actual!=[(r['profile'],r['weight'],r['receipt']) for r in ref]:raise ValueError(('changed source funding or absent counterfactual',level,lane))
                if abs(fsum(float(r[1]) for r in actual)-1)>1e-11:raise ValueError(('incomplete repertoire',level,lane))
                old=[];new=[];proof=[]
                for r,reference in zip(rows,ref,strict=True):
                    v=unpack(r['payload']);p=unpack(r['proof']);a=coordinates(v);b=coordinates(unpack(reference['body']))
                    if r['old_menu']!=(p.get('raw_key') or p['menu']) or r['physics']!=p['physics']:raise ValueError(('source binding',level,lane))
                    if p.get('measurement') and digest((r['old_menu'],p['rules'],p['physics'],v))!=p['measurement']:
                        raise ValueError(('changed counterfactual output',level,lane,r['profile']))
                    w=float(r['weight']);old.append(tuple(w*x for x in a));new.append(tuple(w*x for x in b))
                    proof.append((r['profile'],r['weight'],r['current_fixed'],r['old_menu'],digest(p),digest(v)))
                previous=tuple(fsum(col) for col in zip(*old,strict=True));current=tuple(fsum(col) for col in zip(*new,strict=True))
                origin=base.execute('SELECT * FROM current_cell WHERE edition=? AND cell=?',(ed,cell)).fetchone()
                if not origin or current!=tuple(origin[k] for k in COLUMNS):raise ValueError(('corrected source could not be reconstructed',level,lane))
                result[level,lane]={'old':dict(zip(COLUMNS,previous,strict=True)),'new':dict(zip(COLUMNS,current,strict=True)),
                                    'proof':digest((ed,digest(REVISION),OFFICIAL,level,lane,proof))}
    return result


def install(stage,work):
    stage=Path(stage);work=Path(work);pending=stage/(FILE+'.building');target=stage/FILE
    with closing(sqlite3.connect(pending)) as db:
        setup(db)
        with db:
            db.execute('DELETE FROM observation')
            for level in (CONTROL,*MISSING):
                with closing(connection(work/str(level)/FILE)) as partial:
                    db.executemany('INSERT INTO observation VALUES(?,?,?,?,?,?,?,?,?)',partial.execute('SELECT * FROM observation'))
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('counterfactual integrity')
    full=read(stage,candidate=pending)
    if len(full)!=30:raise ValueError('the four missing levels and their full control are incomplete')
    previous=stage/'damage-battle-smith-delta.json'
    pre=json.loads(previous.read_bytes())
    for row in pre['levels']:
        if row['level']!=CONTROL:continue
        r=full[CONTROL,row['lane']]
        baseline=row['prior_same_edition_if_available']
        if baseline is None or max(abs(a-r['old'][k]) for a,k in zip(baseline,pre['columns'],strict=True))>1e-10:
            raise ValueError(('new ablation failed its independent previously signed control',CONTROL,row['lane'],baseline,r['old']))
    if not (work/'prior-partial-comparison.json').is_file():atomic(work/'prior-partial-comparison.json',previous.read_bytes())
    os.replace(pending,target)
    return {'checked_levels':[CONTROL,*MISSING],'verified_independent_control_lanes':6,'total_paired_lanes':len(full),'sha256':file_sha(target)}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('op',choices=('level','install'));p.add_argument('stage',type=Path)
    p.add_argument('work',type=Path);p.add_argument('level',type=int,nargs='?')
    a=p.parse_args()
    from .source_snapshot import entry
    operation='run_level' if a.op=='level' else 'install'
    params=(a.stage,a.work,a.level) if a.op=='level' else (a.stage,a.work)
    print(json.dumps(entry('defender_pairs',operation,operation,*params),ensure_ascii=False))
