"""Resume a stopped Windows role on FLOW from the frozen card and journal, including partial levels."""
from __future__ import annotations
from contextlib import closing
from functools import lru_cache
from pathlib import Path
import argparse
import json
import os
import sqlite3
import time
import zlib
from .store import LANES,connection,digest,file_sha,unpack
from .pause_transport import CUT

FILE='damage-flow-checkpoint-handoff.json'

def frozen(stage):return Path(stage).parent/('pc-frozen-'+CUT)

@lru_cache(maxsize=8)
def _load(path,stamp):
    doc=json.loads(path.read_bytes())
    if digest({k:v for k,v in doc.items() if k!='sha256'})!=doc['sha256'] or doc['cut']!=CUT:
        raise ValueError('modified FLOW-only checkpoint manifest')
    return doc,{tuple(r['case']):r for r in doc['cases']}

def manifest(stage):
    p=Path(stage)/FILE
    if not p.is_file():return {},{}
    return _load(p,p.stat().st_mtime_ns)

def authorized(stage,who,shelf,lv):return manifest(stage)[1].get((who,shelf,lv))

_where=None
_until=0.
_active={}
def current(who,shelf,lv):
    global _where,_until,_active
    from .allocations import STAGE
    now=time.monotonic()
    if _where!=STAGE or now>=_until:
        _where=STAGE;_until=now+.5;_active=manifest(STAGE)[1]
    return _active.get((who,shelf,lv))

def actual_frozen_ledger(work):
    from .allocations import STAGE
    from .assignment import SLOTS
    p=Path(work).resolve();parent=frozen(STAGE).resolve()
    return os.name=='posix' and p.parent==parent and p.name in {r[0] for r in SLOTS} and (parent/'ready'/('numbers-'+p.name+'.json')).is_file()

def approved_file(root,group):
    doc=json.loads((root/'inventory.json').read_bytes());marker=root/'ready'/(group+'.json')
    if doc['cut']!=CUT or not marker.is_file():raise FileNotFoundError(('frozen group not yet delivered',group))
    expected=doc['groups'][group];seen=json.loads(marker.read_bytes())
    if seen['cut']!=CUT or seen['files']!=len(expected) or seen['bytes']!=sum(r['bytes'] for r in expected):raise ValueError(('bad transport completion',group))
    for item in expected:
        p=(root/item['relative']).resolve()
        if not p.is_relative_to(root.resolve()) or p.stat().st_size!=item['bytes']:raise ValueError(('changed frozen byte range',group,p))
    return expected

def compare_level(row,ref):
    from .handoff import COLUMNS
    return row['proof']==ref['proof'] and all(row[k]==ref[k] for k in COLUMNS) and row['profile_count']==ref['profile_count']

def carry(source,dest,who,shelf,lv,edition):
    from .source_revision import needed,prepare,proven
    src_id=source.execute('SELECT id FROM identity WHERE identity=? AND shelf=?',(who,shelf)).fetchone()[0]
    dst_id=dest.execute('SELECT id FROM identity WHERE identity=? AND shelf=?',(who,shelf)).fetchone()[0]
    rule=needed(who,lv);fixed=[];closed={};imported=0
    for lane in LANES:
        x=source.execute('SELECT id FROM cell WHERE who=? AND level=? AND lane=?',(src_id,lv,lane)).fetchone()[0]
        y=dest.execute('SELECT id FROM cell WHERE who=? AND level=? AND lane=?',(dst_id,lv,lane)).fetchone()[0]
        if x!=y:raise ValueError(('incompatible cell number',who,shelf,lv,lane))
        final=source.execute('SELECT * FROM current_cell WHERE cell=? AND edition=?',(x,edition)).fetchone()
        if final and (not rule or proven(source,edition,x,rule)):
            current_row=dest.execute('SELECT * FROM current_cell WHERE cell=? AND edition=?',(y,edition)).fetchone()
            if not current_row or not compare_level(final,current_row):raise ValueError(('signed frozen cell not yet installed',who,shelf,lv,lane))
            closed[lane]=final['proof']
        if rule:
            tag=source.execute('SELECT rule,proof FROM active_source_lane WHERE edition=? AND cell=?',(edition,x)).fetchone()
            if not tag or tag[0]!=rule:continue
            if lane not in closed:prepare(dest,edition,y,rule)
        entries=source.execute('''SELECT a.profile,a.weight,a.measurement,a.receipt,a.provenance,b.body,b.sha256
            FROM current_fixed a JOIN current_value b ON a.measurement=b.measurement
            WHERE a.edition=? AND a.who=? AND a.level=? AND a.lane=? ORDER BY a.profile''',(edition,src_id,lv,lane))
        with dest:
            for profile,w,measure,proof,provenance,body,sha in entries:
                if digest(unpack(provenance))!=proof or digest(body)!=sha:raise ValueError(('invalid paid checkpoint',who,shelf,lv,lane,profile))
                ref=dest.execute('SELECT weight,measurement,receipt FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?',
                                 (edition,dst_id,lv,lane,profile)).fetchone()
                if ref:
                    if tuple(ref)!=(w,measure,proof):raise ValueError(('paid card differs from previously accepted receipt',who,shelf,lv,lane,profile))
                else:
                    v=dest.execute('SELECT sha256,body FROM current_value WHERE measurement=?',(measure,)).fetchone()
                    if v and v[0]!=sha and zlib.decompress(v[1])!=zlib.decompress(body):raise ValueError(('different frozen physical payload',measure))
                    dest.execute('INSERT OR IGNORE INTO current_value VALUES(?,?,?)',(measure,body,sha))
                    dest.execute('INSERT INTO current_fixed VALUES(?,?,?,?,?,?,?,?,?)',(edition,dst_id,lv,lane,profile,w,measure,proof,provenance));imported+=1
                fixed.append([lane,profile,w,measure,proof])
    return {'case':[who,shelf,lv],'frozen_completed_lanes':closed,'frozen_fixed':fixed,'newly_imported_partial_profiles':imported}

def register(stage):
    from .allocations import active
    from .assignment import SLOTS,policy,registered_slot
    from .cohort_lock import claim
    from .cross_host import manifest as assignments
    from .handoff import atomic,export,accept
    from .seal import scope_cells
    from .source_revision import needed,proven
    from .resume import pool
    stage=Path(stage).resolve();raw=frozen(stage);ed=policy()['edition']
    if os.name!='posix':raise RuntimeError('a stopped host cannot run a numerical checkpoint import')
    approved_file(raw,'meta')
    policy_doc=json.loads((raw/'meta/execution-policy.json').read_bytes())
    if policy_doc.get('mode')!='flow-only' or any(policy_doc.get(k) is not False for k in
            ('new_local_cpu_workers','new_local_gpu_workers','allow_local_fallback')):raise ValueError('Windows not paused')
    stopped=json.loads((raw/'meta/windows-dpr-pause-20261203-2302.json').read_text('utf-8-sig'))
    if [pid for pid in stopped['still_seen'] if pid is not None]:raise ValueError('a frozen donor worker is still live')
    if json.loads((raw/'meta/damage-hosts.json').read_bytes())!=policy():raise ValueError('changed original host registration')
    original=json.loads((stage/'damage-compute-handoffs.json').read_bytes())
    if original!=json.loads((raw/'meta/damage-compute-handoffs.json').read_bytes()):raise ValueError('hosts did not freeze at the same assignment')
    for name,_ in SLOTS:approved_file(raw,'numbers-'+name)
    existing,_=manifest(stage)
    if existing:return enqueue(stage,existing)
    cases=[];audits=[];grant_by_case={tuple(v['case']):v for v in active(fresh=True).values()};dirs=[raw/name for name,_ in SLOTS]
    with closing(connection(stage/'damage.sqlite3',write=True)) as dst:
        expected,_=scope_cells(stage,dst);cases_in_scope={(v[1],v[2],v[3]):v[5] for v in expected.values()}
        for idx,folder in enumerate(dirs):
            dbfile=folder/'damage.sqlite3';sums={r['relative']:file_sha(raw/r['relative']) for r in approved_file(raw,'numbers-'+folder.name)}
            using=sorted(k for k,cls in cases_in_scope.items() if registered_slot(k[0],cls,k[2],k[1])==idx)
            sealed=0;received=0
            with closing(connection(dbfile)) as src:
                if src.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError(('damaged stopped database',dbfile))
                for who,sh,lv in using:
                    rule=needed(who,lv);new=[];finished=0
                    for row in src.execute('''SELECT v.*,c.lane FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON c.who=i.id
                              WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?''',(who,sh,lv,ed)):
                        if rule and not proven(src,ed,row['cell'],rule):continue
                        ref=dst.execute('SELECT * FROM current_cell WHERE cell=? AND edition=?',(row['cell'],ed)).fetchone()
                        if ref and compare_level(row,ref):finished+=1
                        else:new.append(row['lane'])
                    if new:
                        packet=export(folder,who,sh,lv,ed,lanes=new,frozen_pc=True)
                        if not packet:raise ValueError(('missing complete checkpoint packet',who,sh,lv))
                        accept(stage,packet);finished+=len(new);received+=len(new)
                    sealed+=finished
                    grant=grant_by_case.get((who,sh,lv))
                    acknowledge=grant and not (stage/'damage-work/cross-host/both-verified'/(grant['proof']+'.json')).is_file()
                    if finished==6 and not acknowledge:continue
                    with claim(stage,who,sh,lv,ed) as held:
                        if not held:raise RuntimeError(('paused Windows case still leased on FLOW; retry without duplicate work',who,sh,lv))
                        item=carry(src,dst,who,sh,lv,ed)
                    item.update(original_slot=idx,base=cases_in_scope[who,sh,lv],preceding_grant=grant['proof'] if grant else None)
                    cases.append(item)
            audits.append({'ledger':folder.name,'frozen_file_sha256':sums,'assigned_levels':len(using),'previously_committed_lanes':sealed,'late_complete_lanes_imported':received})
    body={'cut':CUT,'edition':ed,'previous_assignment':assignments(stage)['sha256'],'pause_input_sha256':file_sha(raw/'meta/execution-policy.json'),
          'takeover_host':'NERO-FLOW','frozen_host':'NERO-PC','sources':audits,'cases':cases}
    body['sha256']=digest(body);atomic(stage/FILE,json.dumps(body,ensure_ascii=False,indent=2).encode())
    return enqueue(stage,body)

def enqueue(stage,doc):
    from .resume import pool
    from .handoff import atomic
    work=Path(stage)/'damage-work/priority'
    kept=set(map(tuple,json.loads((Path(stage)/'damage-flow-dispatch.json').read_bytes())['primary_inflight']))
    for r in doc['cases']:
        if len(r['frozen_completed_lanes'])==6:continue
        who,sh,lv=r['case'];cls=r['base'];name='000-pc-paused-'+digest((doc['sha256'],who,sh,lv))[:24]+'.json'
        old=work/'complete'/name
        if old.is_file() and not complete_case(stage,who,sh,lv,doc['edition']):
            audit=work.parent/'frozen-claim-history';audit.mkdir(exist_ok=True)
            os.replace(old,audit/(str(time.time_ns())+'-'+name))
        if not any((work/d/name).is_file() for d in ('pending','claimed','complete','failed')):
            atomic(work/'pending'/name,json.dumps({'operation':'finish-shared-inputs','source_case':r['case'],
                   'flow_pool':'primary' if (cls,lv) in kept else pool(cls,lv),'stopped_host_cut':doc['sha256']},ensure_ascii=False).encode())
    return {'cut':doc['sha256'],'affected_levels':len(doc['cases']),
            'preserved_fixed':sum(len(x['frozen_fixed']) for x in doc['cases']),
            'new_partial':sum(x['newly_imported_partial_profiles'] for x in doc['cases']),
            'late_complete_lanes':sum(x['late_complete_lanes_imported'] for x in doc['sources']),
            'pending_lanes':sum(6-len(x['frozen_completed_lanes']) for x in doc['cases'])}

def complete_case(stage,who,shelf,lv,edition):
    with closing(connection(Path(stage)/'damage.sqlite3')) as db:
        rows={r[0] for r in db.execute('''SELECT c.lane FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON i.id=c.who
                              WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?''',(who,shelf,lv,edition))}
    return rows==set(LANES)


def continued_receipt(stage,grant):
    from .assignment import policy
    from .cross_host import verified_case
    stage=Path(stage);doc,items=manifest(stage);case=tuple(grant['case']);entry=items.get(case)
    if not entry or entry['preceding_grant']!=grant['proof']:return None
    with closing(connection(stage/'damage.sqlite3')) as db:
        person=db.execute('SELECT id FROM identity WHERE identity=? AND shelf=?',case[:2]).fetchone()[0]
        count=db.execute('SELECT count(*) FROM current_cell v JOIN cell c ON c.id=v.cell WHERE c.who=? AND c.level=? AND v.edition=?',
                         (person,case[2],policy()['edition'])).fetchone()[0]
        if count!=6:return None
        fixed={(r[0],r[1]):tuple(r[2:]) for r in db.execute('SELECT lane,profile,weight,measurement,receipt FROM current_fixed WHERE who=? AND level=? AND edition=?',
                                                             (person,case[2],policy()['edition']))}
        if any(fixed.get((lane,card))!=(w,k,p) for lane,card,w,k,p in entry['frozen_fixed']):raise ValueError(('changed paid card in FLOW continuation',case))
    values=verified_case(stage,case);closed=entry['frozen_completed_lanes']
    if any(values[lane]['proof']!=proof for lane,proof in closed.items()):raise ValueError(('changed committed Windows lane',case))
    return {'grant':grant['proof'],'case':list(case),'original_owner':grant['origin'],'new_producer':grant['receiver'],
            'resolution':'frozen Windows checkpoint and independent FLOW reconstruction','cutover':doc['sha256'],
            'frozen_windows_lanes':sorted(closed),'preserved_windows_fixed':len(entry['frozen_fixed']),
            'completed_by_flow':sorted(set(LANES)-set(closed)),'six_lanes':6,'checked_unrounded_scalars':60,
            'ordered_result':digest(values),'values':values,'verification_hosts':['NERO-PC frozen checkpoint','NERO-FLOW']}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);a=p.parse_args()
    print(json.dumps(register(a.stage),ensure_ascii=False))
