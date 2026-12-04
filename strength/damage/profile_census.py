"""Exact number and funding shares of the legal fixed choices before any attack is rolled."""
from collections import Counter
from contextlib import closing
from math import fsum
from pathlib import Path
import argparse
import hashlib
import json
import os
import sqlite3
import struct
import subprocess
import sys
from .store import ROOT,connection,digest,file_sha,legacy_imports
from .handoff import atomic

FILE='damage-profile-census.sqlite3'


def shares_hash(weights):return hashlib.sha256(b''.join(struct.pack('>d',v) for v in sorted(weights))).hexdigest()


def shares(name,level,shelf):
    from .cards import registries
    from .published import fixed_choices
    from dpr.resource_matrix.model import CLASSES
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from official_damage_barbs_inputs import entry
    from extension_damage_sources import cohort
    specs,extensions,others=registries();source=name;paid=name.endswith(' [已付款本职]')
    if paid:
        source=name.removesuffix(' [已付款本职]')
        if source=='Bard' or level<4:paid=False
    if not paid and (source in specs or source in CLASSES or source in ('EldritchKnight','ValorTurret')):
        spec=specs.get(source);cls=source.split('/',1)[0]
        if spec and spec.name=='Eldritch Knight':source,cls,spec='EldritchKnight','EldritchKnight',None
        portion=entry(source,level)[0]
        result=[weight*r for weight in probabilities(cls,level,spec).values() if weight for r in ((1-portion,portion) if portion else (1.,))]
    elif not paid and source in extensions:
        result=[w for w,_ in cohort(source,level,{'same':0,'related':1,'selective':2}[shelf])]
    else:
        _,split,careers=fixed_choices(others[source],level,shelf,paid_parent=paid)
        result=[stock*budget[career] for career in careers for stock,_,budget,_,_ in split if career in budget]
    if not result or min(result)<0 or abs(fsum(result)-1)>1e-10:raise ValueError(('invalid printed fixed-choice purchases',name,shelf,level))
    return len(result),shares_hash(result)


def basis(stage):
    from .store import HERE
    import inspect
    from .published import fixed_choices
    from .assignment import policy
    files=[ROOT/'dpr/resource_matrix/subclasses'/name for name in ('adoption.py','resources.py','paladin_paths.py')]
    files.extend(HERE/name for name in ('official_damage_barbs_inputs.py','extension_damage_sources.py','characters.py','warlord_pack.py','warlord_pack_cards.py'))
    return digest((policy()['edition'],file_sha(stage/'public-scope.csv'),inspect.getsource(shares),inspect.getsource(fixed_choices),
                   {p.name:file_sha(p) for p in files}))


def level(stage,n):
    from .seal import scope_cells
    legacy_imports();stage=Path(stage);sign=basis(stage);out=stage/'damage-work/profile-census'/(str(n)+'-'+sign[:16]+'.json')
    if out.is_file():return out
    with closing(connection(stage/'damage.sqlite3')) as db:wanted,_=scope_cells(stage,db)
    rows=[]
    for who,shelf,lv,cls,method in sorted({(who,shelf,lv,cls,method) for _,who,shelf,lv,_,cls,method in wanted.values() if lv==n}):
        val,h=shares(who,n,shelf);rows.append([who,shelf,n,cls,method,val,h])
    result={'basis':sign,'level':n,'rows':rows,'ordered_sha256':digest(rows)}
    atomic(out,json.dumps(result,ensure_ascii=False,separators=(',',':')).encode());return out


def combine(stage):
    from .seal import scope_cells
    legacy_imports();stage=Path(stage);sign=basis(stage);records=[]
    for n in range(1,21):
        f=stage/'damage-work/profile-census'/(str(n)+'-'+sign[:16]+'.json');v=json.loads(f.read_bytes());rows=v['rows']
        if v['basis']!=sign or v['level']!=n or v['ordered_sha256']!=digest(rows):raise ValueError(('invalid source-choice census',n))
        records.extend(rows)
    with closing(connection(stage/'damage.sqlite3')) as source:wanted,_=scope_cells(stage,source)
    expected={(x[1],x[2],x[3]) for x in wanted.values()}
    if {tuple(r[:3]) for r in records}!=expected or len(records)!=len(expected):raise ValueError('fixed-portfolio census does not cover the registered case-level domain')
    f=stage/FILE;tmp=f.with_suffix('.building');by_tier=Counter();by_method=Counter()
    with closing(sqlite3.connect(tmp)) as d,d:
        d.execute('CREATE TABLE IF NOT EXISTS census(identity TEXT,shelf TEXT,level INTEGER,class TEXT,method TEXT,profiles INTEGER,weight_sha256 TEXT, PRIMARY KEY(identity,shelf,level)) WITHOUT ROWID')
        d.execute('DELETE FROM census');d.executemany('INSERT INTO census VALUES(?,?,?,?,?,?,?)',records);d.commit()
        if d.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('census integrity')
    os.replace(tmp,f)
    for _,_,lv,cls,method,n,_ in records:by_tier[1+(lv>=5)+(lv>=11)+(lv>=17)]+=n*6;by_method[method]+=n*6
    receipt={'file':FILE,'file_sha256':file_sha(f),'source_basis':sign,'identity_shelf_levels':len(records),'physical_lane_cells':len(wanted),
             'fixed_career_lanes':sum(by_tier.values()),'fixed_careers':sum(by_tier.values())//6,'by_tier':dict(sorted(by_tier.items())),
             'by_source_method':dict(sorted(by_method.items())),'ordered_source_records':digest(records),
             'units':'One fixed career contributes separately to each of six standard lanes. Equal physical menus can serve several paid careers.'}
    atomic(stage/'damage-profile-census.json',json.dumps(receipt,ensure_ascii=False,indent=2).encode());return receipt


def read_census(stage):
    stage=Path(stage);file=stage/FILE;receipt=json.loads((stage/'damage-profile-census.json').read_bytes())
    if file_sha(file)!=receipt['file_sha256']:raise ValueError('fixed-choice census bytes changed')
    with closing(connection(file)) as db:
        return {(who,shelf,lv):(count,h) for who,shelf,lv,count,h in db.execute('SELECT identity,shelf,level,profiles,weight_sha256 FROM census')},receipt


def coverage(stage,*,check_weights=True):
    """Count current fixed observations once, on the host responsible for that level/shelf."""
    from itertools import groupby
    from .assignment import SLOTS,original_slot,policy
    from .source_revision import needed
    from .allocations import host,key
    from .cross_host import manifest
    import time
    stage=Path(stage);file=stage/FILE;ed=policy()['edition'];me=host();source,receipt=read_census(stage);owned=set();tier_totals=Counter()
    plan=manifest(stage);supplement={key(*g['case']):g for g in plan['grants']}
    from .pause_takeover import manifest as flow_only
    pause=flow_only(stage)[0]
    from .resumed import state as resumed_state,new_grant,work as pc_work
    resumed=resumed_state(stage)[0]
    with closing(connection(file)) as db:
        for name,shelf,lv,cls,n in db.execute('SELECT identity,shelf,level,class,profiles FROM census'):
            g=supplement.get(key(name,shelf,lv)) if supplement else None
            responsible=g['receiver'] if g else ('NERO-PC' if original_slot(name,cls,lv) is not None else 'NERO-FLOW')
            if pause:
                responsible=g['receiver'] if resumed and g and new_grant(stage,g) else 'NERO-FLOW'
            if responsible==me:
                owned.add((name,shelf,lv));tier_totals[1+(lv>=5)+(lv>=11)+(lv>=17)]+=n*6
    sources=[stage] if me=='NERO-FLOW' else [pc_work(stage)/name for name,_ in SLOTS]
    totals=Counter();tier_observed=Counter();issues=[];groups_seen=set()
    for p in sources:
        if not (p/'damage.sqlite3').is_file():continue
        with closing(connection(p/'damage.sqlite3')) as db:
            db.execute('BEGIN');ids={r[0]:(r[1],r[2]) for r in db.execute('SELECT id,identity,shelf FROM identity')}
            signed={tuple(r[:3]):r[3] for r in db.execute('SELECT c.who,c.level,c.lane,v.proof FROM current_cell v JOIN cell c ON c.id=v.cell WHERE v.edition=?',(ed,))}
            accepted={tuple(r[:3]):(r[3],r[4]) for r in db.execute('SELECT c.who,c.level,c.lane,v.rule,v.proof FROM active_source_lane v JOIN cell c ON c.id=v.cell WHERE v.edition=?',(ed,))}
            rows=db.execute('SELECT who,level,lane,weight FROM current_fixed WHERE edition=? ORDER BY who,level,lane',(ed,)) if check_weights else db.execute(
                    'SELECT who,level,lane,count(*) FROM current_fixed WHERE edition=? GROUP BY who,level,lane ORDER BY who,level,lane',(ed,))
            for local,values in groupby(rows,key=lambda r:tuple(r[:3])):
                pid,lv,lane=local;name,shelf=ids[pid];case=name,shelf,lv
                if case not in owned:continue
                weights=[float(r[3]) for r in values] if check_weights else None;n=len(weights) if weights is not None else next(values)[3]
                req=needed(name,lv);auth=accepted.get(local,(None,None))
                if req and (auth[0]!=req or local in signed and auth[1]!=signed[local]):
                    totals['preceding_rule_terms_excluded']+=n;continue
                k=(*case,lane)
                if k in groups_seen:raise ValueError(('two numerical shards for one assigned lane',k))
                groups_seen.add(k);qty,h=source[case]
                if n>qty or local in signed and n!=qty or n==qty and weights is not None and h!=shares_hash(weights):
                    issues.append({'identity':name,'shelf':shelf,'level':lv,'lane':lane,'expected':qty,'actual':n,'expected_weight_hash':h,'observed_weight_hash':shares_hash(weights) if weights is not None else None,'signed':local in signed});continue
                totals['valid_fixed_choice_lanes']+=n;tier_observed[1+(lv>=5)+(lv>=11)+(lv>=17)]+=n
                if n==qty:totals['complete_source_weight_distributions_checked' if check_weights else 'complete_source_cardinalities_checked']+=1
                if local in signed:totals['aggregated_complete_lanes']+=1
                else:totals['fully_priced_choices_in_open_lanes']+=n
    if manifest(stage)['sha256']!=plan['sha256']:raise RuntimeError('a supplemental owner changed while sampling; read this host again')
    doc={'host':me,'edition':ed,'scope_sha256':receipt['file_sha256'],'supplemental_assignment':plan['sha256'],'exact_weights_checked':check_weights,'at':time.time(),'expected_fixed_career_lanes':sum(tier_totals.values()),
         'observed':dict(totals),'expected_by_tier':dict(sorted(tier_totals.items())),'actual_by_tier':dict(sorted(tier_observed.items())),
         'issues':issues,'phase':'count and exact multiset of prepaid choice fractions; unfinished lanes carry no inferred zero'}
    f=stage/'damage-work/profile-census'/(('coverage-' if check_weights else 'counts-')+me+'.json');atomic(f,json.dumps(doc,ensure_ascii=False,indent=2).encode())
    if issues:raise ValueError(('source purchase list differs from priced numerical choices',len(issues),issues[:3]))
    return doc


def ship(stage):
    from .artifacts import BASE,STAGE as publish,SSH
    import shlex
    stage=Path(stage);folder=BASE+'/'+publish+'/damage-work/census-transfer';subprocess.run([*SSH,'mkdir -p '+shlex.quote(folder)],check=True)
    batch=[]
    for name in (FILE,'damage-profile-census.json'):
        dest=folder+'/'+name;batch.extend([f'put "{(stage/name).resolve().as_posix()}" "{dest}.part"',f'rename "{dest}.part" "{dest}"'])
    subprocess.run(['sftp','-q','-b','-','-l','24576',*SSH[1:]],input=('\n'.join(batch)+'\n').encode(),check=True,stdout=subprocess.DEVNULL)
    subprocess.run([*SSH,'cd '+shlex.quote(BASE)+' && python3 -B -m strength.damage.profile_census install '+shlex.quote(publish)],check=True)


def install(stage):
    stage=Path(stage);src=stage/'damage-work/census-transfer';rows,receipt=read_census(src);legacy_imports()
    if receipt['source_basis']!=basis(stage) or len(rows)!=receipt['identity_shelf_levels'] or 6*sum(v[0] for v in rows.values())!=receipt['fixed_career_lanes']:
        raise ValueError('host fixed-choice census differs from the original source population')
    for name in (FILE,'damage-profile-census.json'):
        srcfile=src/name;dst=stage/name
        if dst.is_file() and file_sha(dst)==file_sha(srcfile):continue
        atomic(dst,srcfile.read_bytes())
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('op',choices=('level','all','combine','verify','coverage','counts','install','ship'));p.add_argument('stage',type=Path);p.add_argument('levels',nargs='*',type=int);p.add_argument('--ship',action='store_true');a=p.parse_args()
    if a.op=='level':
        for n in a.levels:print(level(a.stage,n),flush=True)
    elif a.op=='combine':print(combine(a.stage))
    elif a.op in ('verify','coverage','counts'):print(coverage(a.stage,check_weights=a.op!='counts'))
    elif a.op=='install':print(install(a.stage))
    elif a.op=='ship':ship(a.stage)
    else:
        for n in (20,17,19,18,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1):
            prefix=[sys.executable,'-m','strength.windows_cpu','--tag','orchestration','--slots','1','--wait','3600','--'] if os.name=='nt' else [sys.executable,'strength/flow_cpu.py','--tag','dpr-source-publish','1','--']
            subprocess.run([*prefix,sys.executable,'-B','-X','utf8','-m','strength.damage.profile_census','level',str(a.stage),str(n)],check=True)
        print(combine(a.stage))
        if a.ship:ship(a.stage)
