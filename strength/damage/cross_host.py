"""Move an unstarted printed identity/shelf/level through a durable, two-host release."""
from contextlib import closing,contextmanager
from pathlib import Path
import argparse
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import time
from .allocations import STAGE,active,host,key
from .assignment import SLOTS,original_slot,policy
from .handoff import atomic
from .store import ROOT,connection,digest,file_sha
from .resumed import work as pc_directory,state as resumed_state,plan_file,writable_plan,pause_file,new_grant


def manifest(stage):
    f=plan_file(stage)
    if not f.is_file():return {'sha256':None,'grants':[]}
    d=json.loads(f.read_bytes());assert d['sha256']==digest({k:v for k,v in d.items() if k!='sha256'})
    return d


def evidence(stage,case):
    from .scope import included
    from .source_revision import needed
    from .edition import patch_proof
    from .source_snapshot import pin
    who,shelf,lv=case
    if not isinstance(who,str) or shelf not in ('same','related','selective') or type(lv) is not int or not 1<=lv<=20:
        raise ValueError(('invalid published identity, shelf or actual level',case))
    with closing(connection(stage/'damage.sqlite3')) as d:
        r=d.execute('SELECT id,base,method,calculation_key FROM identity WHERE identity=? AND shelf=?',(who,shelf)).fetchone()
        if not r or not included(stage,who):raise ValueError(('unregistered or historical character',case))
        rows=sorted(x[0] for x in d.execute('SELECT lane FROM cell WHERE who=? AND level=?',(r['id'],lv)))
    from .store import LANES
    if rows!=sorted(LANES):raise ValueError(('ineligible published level',case))
    rule=patch_proof()
    return {'class':r['base'],'method':r['method'],'source_key':r['calculation_key'],'source_rule':needed(who,lv),
            'rules_revision':rule['current'],'target_sha256':rule['targets_sha256'],'physical':rule['dice'],
            'initial_policy':policy()['sha256'],'public_scope':file_sha(stage/'public-scope.csv'),'source_bundle':pin(),'axes':rows}


def untouched(ledger,case):
    who,shelf,lv=case;report={};file=ledger/'damage.sqlite3';ed=policy()['edition']
    if file.is_file():
        with closing(connection(file)) as d:
            tables={x[0] for x in d.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            args=(who,shelf,lv,ed)
            if 'current_fixed' in tables:report['fixed']=d.execute('SELECT count(*) FROM current_fixed f JOIN identity i ON i.id=f.who WHERE i.identity=? AND i.shelf=? AND f.level=? AND f.edition=?',args).fetchone()[0]
            if 'current_cell' in tables:report['cells']=d.execute('SELECT count(*) FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON i.id=c.who WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?',args).fetchone()[0]
    f=ledger/'damage-actions.sqlite3'
    if f.is_file():
        with closing(connection(f)) as d:report['started_character']=int(bool(d.execute('SELECT 1 FROM actor_card WHERE identity=? AND shelf=? AND level=? LIMIT 1',case).fetchone()))
    f=ledger/'damage-work/costs.sqlite3'
    if f.is_file():
        with closing(connection(f)) as d:report['worked_intervals']=d.execute('SELECT count(*) FROM cost WHERE identity=? AND shelf=? AND level=?',case).fetchone()[0]
    if any(report.values()):raise ValueError(('existing or partially computed case cannot move',case,report))
    return report


@contextmanager
def donor_lock(stage,case,initial):
    if os.name=='posix':
        from .cohort_lock import claim
        with claim(stage,*case,policy()['edition']) as allowed:
            if not allowed:raise ValueError(('original FLOW worker still owns this case',case))
            yield None
        return
    from .pc_claims import process
    work=pc_directory(stage)
    with closing(sqlite3.connect(work/'pc-cohorts.sqlite3',timeout=60,isolation_level=None)) as d:
        d.execute('BEGIN IMMEDIATE')
        try:
            for pid,birth,state in d.execute('SELECT pid,birth,state FROM unit WHERE identity=? AND shelf=? AND level=?',case):
                if state=='running' and process(pid)==birth:raise ValueError(('original PC worker still owns this case',case,pid))
                raise ValueError(('this PC case was already taken, keep its existing producer',case,state))
            yield d;d.commit()
        except BaseException:d.rollback();raise


def not_in_live_pack(stage,cls,lv):
    if os.name!='posix':return
    with closing(connection(stage/'damage.sqlite3')) as d:
        classes={r[0]:r[1] for r in d.execute('SELECT identity,base FROM identity')}
    for f in (stage/'damage-work').glob('queue-*/dispatch-*.json'):
        if not (Path('/proc')/f.stem.split('-')[-1]).exists():continue
        for name,level,n in json.loads(f.read_bytes()).get('active',()):
            if classes.get(name,name)==cls and level==lv:raise ValueError(('a current FLOW production pack contains this class/level',cls,lv))


def reserve(stage,request):
    case=request['case'];who,shelf,lv=case;e=evidence(stage,case);previous=original_slot(who,e['class'],lv)
    origin='NERO-PC' if previous is not None else 'NERO-FLOW';receiver=request['receiver']
    if {origin,receiver}!={'NERO-PC','NERO-FLOW'} or host()!=origin:raise ValueError(('wrong donor or receiver',origin,receiver,host()))
    f=stage/'damage-work/cross-host/reserved'/(key(*case)+'.json')
    if f.is_file():
        g=json.loads(f.read_bytes())
        if g['origin']!=origin or g['receiver']!=receiver or g['proof']!=digest({k:v for k,v in g.items() if k!='proof'}):raise ValueError('different previous release')
        return g
    if key(*case) in active(fresh=True):raise ValueError(('case already transferred',case))
    not_in_live_pack(stage,e['class'],lv)
    ledger=stage if previous is None else pc_directory(stage)/SLOTS[previous][0]
    with donor_lock(stage,case,previous) as claims:
        zero=untouched(ledger,case);r={'case':list(case),'origin':origin,'receiver':receiver,'original_pc_slot':previous,
            'pc_slot':int(digest((e['class'],lv))[:12],16)%len(SLOTS) if receiver=='NERO-PC' else None,
            'source':e,'unstarted':zero,'released_at':time.time(),'donor_release':'no fixed, numerical, candidate or worked interval and no live original owner'}
        if request.get('scheduling_evidence'):r['scheduling_evidence']=request['scheduling_evidence']
        r['proof']=digest(r)
        if claims:
            claims.execute('CREATE TABLE IF NOT EXISTS cross_host_departure(identity TEXT,shelf TEXT,level INTEGER,proof TEXT,PRIMARY KEY(identity,shelf,level)) WITHOUT ROWID')
            claims.execute('INSERT OR REPLACE INTO cross_host_departure VALUES(?,?,?,?)',(*case,r['proof']))
            claims.execute("CREATE TRIGGER IF NOT EXISTS closed_local_host_assignment BEFORE INSERT ON unit WHEN NEW.state='running' AND EXISTS(SELECT 1 FROM cross_host_departure x WHERE x.identity=NEW.identity AND x.shelf=NEW.shelf AND x.level=NEW.level) BEGIN SELECT RAISE(ABORT,'SIGNED_TRANSFER_TO_NERO_FLOW_BEFORE_NEW_WORK'); END")
        atomic(f,json.dumps(r,ensure_ascii=False,indent=2).encode())
    return r


def propose(stage,grants):
    last=manifest(stage);all_rows={key(*r['case']):r for r in last['grants']}
    for r in grants:
        k=key(*r['case'])
        if k in all_rows and all_rows[k]!=r:raise ValueError(('another route already owns this case',r['case']))
        all_rows[k]=r
    body={'schema':1,'initial_policy':policy()['sha256'],'edition':policy()['edition'],'previous':last['sha256'],'grants':[all_rows[k] for k in sorted(all_rows)]}
    return {**body,'proposal':digest(body)}


def prepare(stage,proposal):
    body={k:v for k,v in proposal.items() if k!='proposal'};h=proposal['proposal']
    if digest(body)!=h:raise ValueError('supplemental plan hash')
    current=manifest(stage);previous={r['proof'] for r in current['grants']}
    if current.get('proposal')==h:return current['acknowledgments'][host()]
    if body['previous']!=current['sha256']:raise ValueError('supplemental plan predecessor changed')
    known={r['proof'] for r in body['grants']}
    if not previous<=known:raise ValueError('a supplemental plan cannot drop an existing assignment')
    cases=set()
    for r in body['grants']:
        who,shelf,level=r['case'];case=who,shelf,level
        if case in cases or r['proof']!=digest({k:v for k,v in r.items() if k!='proof'}):raise ValueError(('conflicting source grant',case))
        cases.add(case)
        if r['proof'] in previous:continue
        proof=evidence(stage,case)
        expected=dict(r['source']);frozen=expected.pop('source_bundle');proof.pop('source_bundle')
        if not isinstance(frozen,str) or len(frozen)!=64 or any(t not in '0123456789abcdef' for t in frozen):raise ValueError('invalid numerical source reference')
        stamp=ROOT/'tmp/strength-vectors/damage-code'/frozen/'snapshot-ready.json'
        oldslot=original_slot(who,proof['class'],level);donor='NERO-PC' if oldslot is not None else 'NERO-FLOW'
        if (proof!=expected or any(r['unstarted'].values()) or not stamp.is_file() or digest(json.loads(stamp.read_bytes()))!=frozen
                or r['origin']!=donor or set((r['origin'],r['receiver']))!={'NERO-PC','NERO-FLOW'} or r['original_pc_slot']!=oldslot):
            raise ValueError(('other host uses different physical inputs or existing work',case))
        if r['origin']==host():
            donor=stage/'damage-work/cross-host/reserved'/(key(*case)+'.json')
            if not donor.is_file() or json.loads(donor.read_bytes())!=r:raise ValueError(('original signed release is missing',case))
        else:
            ledger=pc_directory(stage)/SLOTS[r['pc_slot']][0] if host()=='NERO-PC' else stage
            untouched(ledger,case)
    ack=digest((host(),h,'physically verified source and donor unclaimed release'))
    atomic(stage/'damage-work/cross-host/prepared'/(h+'.json'),json.dumps({'proposal':proposal,'host':host(),'ack':ack},ensure_ascii=False).encode())
    return ack


def commit(stage,proposal,acknowledgments):
    h=proposal['proposal'];previous=manifest(stage)
    if not isinstance(h,str) or len(h)!=64 or any(t not in '0123456789abcdef' for t in h):raise ValueError('invalid plan key')
    if previous.get('proposal')==h and previous.get('acknowledgments')==acknowledgments:return previous['sha256']
    if previous['sha256']!=proposal['previous']:raise ValueError('unrelated or concurrent supplemental plan')
    wanted={s:digest((s,h,'physically verified source and donor unclaimed release')) for s in ('NERO-PC','NERO-FLOW')}
    if wanted!=acknowledgments:raise ValueError('both host acknowledgments are required')
    f=stage/'damage-work/cross-host/prepared'/(h+'.json')
    if not f.is_file() or json.loads(f.read_bytes())!={'proposal':proposal,'host':host(),'ack':wanted[host()]}:raise ValueError('local admission receipt mismatch')
    body={**proposal,'acknowledgments':wanted};body['sha256']=digest(body);raw=json.dumps(body,ensure_ascii=False,indent=2).encode()
    atomic(stage/'damage-work/cross-host/history'/(body['sha256']+'.json'),raw);atomic(writable_plan(stage),raw)
    return body['sha256']


def request_remote(op,data):
    from .artifacts import SSH,BASE
    if op not in ('head','reserve','prepare','commit','vacant','available_work','candidate','returned','launch','accept_packet','packet','confirm','reservations','qualification','phase','inbound'):raise ValueError(op)
    run=subprocess.run([*SSH,'cd '+shlex.quote(BASE)+' && python3 -B -m strength.damage.cross_host '+op],input=json.dumps(data).encode(),capture_output=True,timeout=240)
    if run.returncode==255:raise ConnectionError(('FLOW connection unavailable',op,run.stderr.decode(errors='replace')[-600:]))
    if run.returncode:raise RuntimeError(('FLOW handoff command',op,run.stderr.decode(errors='replace')[-2200:]))
    return json.loads(run.stdout)


def packet_id(name):
    if not isinstance(name,str) or len(name)!=72 or not name.endswith('.json.gz') or any(z not in '0123456789abcdef' for z in name[:64]):raise ValueError('invalid canonical physical packet ID')
    return name


def fetch_or_send(local,remote,*,download):
    from .artifacts import SSH,BASE
    local=Path(local);local.parent.mkdir(parents=True,exist_ok=True)
    if not remote.startswith(BASE+'/tmp/strength-vectors/stage/') or '..' in Path(remote).parts or '"' in remote:raise ValueError('outside the agreed project transport endpoint')
    if download:
        temp=local.with_suffix('.download-'+str(os.getpid()));batch=f'get "{remote}" "{temp.resolve().as_posix()}"\n'
    else:
        temp=remote+'.upload-'+str(os.getpid());batch=f'put "{local.resolve().as_posix()}" "{temp}"\nrename "{temp}" "{remote}"\n'
    run=subprocess.run(['sftp','-q','-b','-','-l','24576',*SSH[1:]],input=batch.encode(),capture_output=True,timeout=900)
    if run.returncode:raise OSError(run.stderr.decode(errors='replace')[-1000:])
    if download:os.replace(temp,local)


def sync_returns(stage=STAGE):
    if os.name!='nt':raise ValueError('the cross-host transport runs from the authenticated PC endpoint')
    root=stage/'damage-work/cross-host';result={}
    for g in manifest(stage)['grants']:
        if not new_grant(stage,g):continue
        h=g['proof'];file=root/'both-verified'/(h+'.json')
        if file.is_file():continue
        case=g['case']
        if g['receiver']==host():
            local=pc_directory(stage)/SLOTS[g['pc_slot']][0]
            if not (local/'damage.sqlite3').is_file():continue
            try:here=verified_case(local,case)
            except ValueError as exc:
                if 'not yet completely signed' in str(exc):continue
                raise
            remote=request_remote('returned',{'proof':h})
            if remote is None:
                from .handoff import export
                packet=export(local,*case,policy()['edition']);target=request_remote('packet',{'proof':h,'name':packet.name})
                if not target['present']:fetch_or_send(packet,target['path'],download=False)
                remote=request_remote('accept_packet',{'proof':h,'name':packet.name})
        else:
            target=request_remote('packet',{'proof':h});
            if not target['present']:continue
            from .planner import plan
            from .variant import initialize
            from .handoff import accept
            pc=root/'independent-pc-verification';request=plan(stage,identity=case[0],shelves=[case[1]],levels=[case[2]])
            initialize(stage,pc,request['tasks'],policy()['edition'],{'resources':[],'scenes':[]})
            packet=root/'returned-packets'/packet_id(target['name'])
            if not packet.exists():fetch_or_send(packet,target['path'],download=True)
            accept(pc,packet);here=verified_case(pc,case);remote=target['receipt']
        if not remote or remote['source_grant']!=h or remote['ten_unrounded_by_lane']!=here or remote['result_sha256']!=digest(here):
            raise ValueError(('two hosts give different complete physical values',case))
        record={'grant':h,'case':case,'original_owner':g['origin'],'new_producer':g['receiver'],'six_lanes':6,'checked_unrounded_scalars':60,
            'ordered_result':remote['result_sha256'],'values':here,'verification_hosts':['NERO-PC','NERO-FLOW']}
        if request_remote('confirm',record)!=record['ordered_result']:raise ValueError(('primary return readback mismatch',case))
        atomic(file,json.dumps(record,ensure_ascii=False,indent=2).encode());result[h]=record['ordered_result']
    return result


def ensure_pc_monitor(stage):
    if os.name!='nt':return
    if resumed_state(stage)[0]:
        from .resumed import ensure_monitor
        return ensure_monitor(stage)
    from .pc_claims import process
    work=stage.parent/'pc-production';watch=work/'finalizer.lease.json';registered=json.loads(watch.read_bytes()) if watch.is_file() else None
    if not registered or process(registered['pid'])!=registered['birth']:
        subprocess.Popen([sys.executable,'-Bu','-m','strength.damage.pc_finalize','--source',str(stage),'--work',str(work)],creationflags=subprocess.CREATE_NO_WINDOW)


def confirmations(stage,*,write=False):
    from .handoff import COLUMNS
    from .store import LANES
    m=manifest(stage);known=m['grants'];found=[];absent=[];records={};portable=stage/'damage-cross-host-returns.json';stored={}
    if portable.is_file():
        prior=json.loads(portable.read_bytes());supplied=prior.get('cases',{})
        if prior.get('sha256')!=digest(supplied):raise ValueError('cross-host portable numerical receipts changed')
        if prior.get('manifest')==m['sha256']:stored=supplied
    for g in known:
        f=stage/'damage-work/cross-host/both-verified'/(g['proof']+'.json')
        r=json.loads(f.read_bytes()) if f.is_file() else stored.get(g['proof'])
        if r is None and os.name=='posix':
            from .pause_takeover import continued_receipt
            r=continued_receipt(stage,g)
        if r is None:absent.append(g['case']);continue
        v=r['values']
        if (r['grant']!=g['proof'] or r['case']!=g['case'] or r['ordered_result']!=digest(v)
                or r['original_owner']!=g['origin'] or r['new_producer']!=g['receiver']
                or set(v)!=set(LANES) or any(set(n['values'])!=set(COLUMNS) for n in v.values())
                or r['six_lanes']!=len(LANES) or r['checked_unrounded_scalars']!=len(LANES)*len(COLUMNS)
                or (r['verification_hosts']!=['NERO-PC','NERO-FLOW'] and
                    (r.get('resolution')!='frozen Windows checkpoint and independent FLOW reconstruction' or
                     r['verification_hosts']!=['NERO-PC frozen checkpoint','NERO-FLOW']))):
            raise ValueError(('changed supplemental result acceptance',g['case']))
        found.append((g['case'],g['proof'],r['ordered_result']));records[g['proof']]=r
    if write and found and not absent:atomic(portable,json.dumps({'manifest':m['sha256'],'cases':records,'sha256':digest(records)},ensure_ascii=False,indent=2).encode())
    result={'complete':not absent,'assignments':len(known),'verified_returned_levels':len(found),'pending':absent,
            'signed_manifest':m['sha256'],'ordered_receipts':digest(found)}
    result['live_two_host_comparisons']=sum('resolution' not in r for r in records.values())
    result['stopped_host_checkpoint_reconstructions']=sum('resolution' in r for r in records.values())
    if write and known:
        from .transfer_sources import archive
        result['actual_evaluator_snapshots']=archive(stage,known)
    return result


def qualification(stage):
    f=stage/'damage-cross-host-controls.json';proof=json.loads(f.read_bytes());cases=proof.get('cases',())
    if (proof.get('compared_unrounded_scalars')!=120 or {r['origin'] for r in cases}!={'NERO-PC','NERO-FLOW'} or
            not all(r['compared_scalars']==60 and r['historical_ten_exact'] and r['repeated_merge_identical'] for r in cases)
            or not proof.get('expected_original_executors_excluded')):raise ValueError('two-host numerical controls missing')
    return file_sha(f)


def vacant():
    """Observed available real CPU leases. Exclude the Windows system seat."""
    if os.name=='nt':
        from strength.windows_cpu import ROLES
        import msvcrt
        ctl=ROOT/'tmp/strength-vectors'
        if not json.loads((ctl/'execution-policy.json').read_bytes()).get('new_local_cpu_workers'):return []
        free=[]
        for n in (*ROLES['dpr'],10,12,14):
            if n in (10,12,14) and (pc_directory(ctl/'stage')/f'assist{n}.pause').exists():continue
            f=ctl/'windows-cpu-leases'/f'core-{n:02}.lock'
            with f.open('a+b') as handle:
                handle.seek(0)
                try:msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                except OSError:continue
                handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1);free.append(n)
        return free
    import fcntl
    folder=Path.home()/'.cache/dnd5r-compute';free=[]
    for f in sorted(folder.glob('cpu-slot-*.lock')):
        with f.open('a+b') as handle:
            try:fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            fcntl.flock(handle.fileno(),fcntl.LOCK_UN);free.append(int(f.stem.rsplit('-',1)[1]))
    return free


def local_work(stage):
    """Find an unowned local main-roster task before borrowing another machine's queue."""
    from .assignment import slot_for
    from .seal import scope_cells
    from .menu_leases import available
    if host()=='NERO-PC' and resumed_state(stage)[0]:
        inbound=available_inbound(stage)
        return {'ready':bool(inbound),'example':inbound[0] if inbound else None}
    from .cohort_lock import claim
    from .source_revision import needed,proven
    ed=policy()['edition'];party=host();reserved_dir=stage/'damage-work/cross-host/reserved'
    with closing(connection(stage/'damage.sqlite3')) as db:maps,_=scope_cells(stage,db)
    cases={}
    for _,name,shelf,lv,lane,cls,_ in maps.values():
        slot=slot_for(name,cls,lv,shelf)
        if (slot is not None)==(party=='NERO-PC'):cases[name,shelf,lv]=slot
    roots=[stage] if party=='NERO-FLOW' else [pc_directory(stage)/name for name,_ in SLOTS]
    signed={};held=set()
    if party=='NERO-PC':
        from .pc_claims import process
        with closing(connection(pc_directory(stage)/'pc-cohorts.sqlite3')) as db:
            held={tuple(r[:3]) for r in db.execute("SELECT identity,shelf,level,pid,birth FROM unit WHERE state='running'") if process(r[3])==r[4]}
    for ledger in roots:
        if not (ledger/'damage.sqlite3').is_file():continue
        with closing(connection(ledger/'damage.sqlite3')) as db:
            for who,shelf,lv,cid in db.execute('SELECT i.identity,i.shelf,c.level,c.id FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON i.id=c.who WHERE v.edition=?',(ed,)):
                k=who,shelf,lv
                if k not in cases:continue
                rule=needed(who,lv)
                if not rule or proven(db,ed,cid,rule):signed[k]=signed.get(k,0)+1
    for case,slot in cases.items():
        if signed.get(case,0)==6 or case in held or (reserved_dir/(key(*case)+'.json')).is_file():continue
        ledger=stage if slot is None else pc_directory(stage)/SLOTS[slot][0]
        if not available(ledger,*case):continue
        with claim(ledger,*case,ed) as free:
            if free:return {'ready':True,'example':list(case)}
    return {'ready':False}


def candidates(stage,request):
    from .seal import scope_cells
    from statistics import median
    from collections import defaultdict
    public=stage/'damage.sqlite3';working=set();confirmed={};group_count={};ed=policy()['edition']
    lo=request.get('min_level',11);hi=request.get('max_level',20)
    if not 1<=lo<=hi<=20:raise ValueError(('invalid transfer level window',lo,hi))
    def tier(level):return 1+(level>=5)+(level>=11)+(level>=17)
    with closing(connection(public)) as db:
        registered,people=scope_cells(stage,db)
        rows={(who,shelf,lv,cls) for _,who,shelf,lv,_,cls,_ in registered.values() if who in people}
        clids={(who,shelf):(cls,typ) for _,who,shelf,lv,lane,cls,typ in registered.values()}
    sampled=defaultdict(list)
    roots=[stage] if host()=='NERO-FLOW' else [pc_directory(stage)/name for name,_ in SLOTS]
    for root in roots:
        if not (root/'damage.sqlite3').is_file():continue
        with closing(connection(root/'damage.sqlite3')) as db:
            for who,shelf,lv,cls in db.execute('SELECT i.identity,i.shelf,f.level,i.base FROM current_fixed f JOIN identity i ON i.id=f.who WHERE f.edition=? GROUP BY i.id,f.level',(ed,)):
                working.add((who,shelf,lv));confirmed[cls,lv]=confirmed.get((cls,lv),0)+1
        cost=root/'damage-work/costs.sqlite3'
        if cost.is_file():
            with closing(connection(cost)) as db:
                for who,sh,lv,seconds in db.execute("""SELECT identity,shelf,level,sum(seconds) FROM cost WHERE level BETWEEN ? AND ?
                        GROUP BY identity,shelf,level HAVING sum(coalesce(json_extract(stats,'$.signed_cells'),0))>=6 AND sum(seconds)>0""",(lo,hi)):
                    if (who,sh) in clids:sampled[clids[who,sh],lv].append(seconds)
    if host()=='NERO-PC':
        with closing(connection(pc_directory(stage)/'pc-cohorts.sqlite3')) as db:working.update(tuple(x) for x in db.execute('SELECT identity,shelf,level FROM unit WHERE edition=?',(ed,)))
    else:
        with closing(connection(public)) as db:classes=dict(db.execute('SELECT identity,base FROM identity'))
        hot=set()
        for f in (stage/'damage-work').glob('queue-*/dispatch-*.json'):
            if (Path('/proc')/f.stem.split('-')[-1]).exists():hot.update((classes.get(k,k),lv) for k,lv,_ in json.loads(f.read_bytes()).get('active',()))
        rows={r for r in rows if (r[3],r[2]) not in hot}
    existing=active(fresh=True);options=[]
    for who,shelf,lv,cls in rows:
        case=who,shelf,lv
        if case in working or key(*case) in existing:continue
        owner='NERO-PC' if original_slot(who,cls,lv) is not None else 'NERO-FLOW'
        if owner!=host() or request.get('classes') and cls not in request['classes'] or not lo<=lv<=hi:continue
        group_count[cls,lv]=group_count.get((cls,lv),0)+1;options.append((case,cls))
    costed={'Wizard','Bard','Sorcerer','Cleric','Warlock','Druid','Paladin','Artificer'}
    assessed=[]
    for case,cls in options:
        who,s,lv=case;typ=clids[who,s];matches=sampled[typ,lv];basis='same class, source family and level'
        if len(matches)<2:
            matches=[v for (kind,l),values in sampled.items() if kind==typ and tier(l)==tier(lv) for v in values];basis='same class, source family and tier'
        if len(matches)<2:continue
        estimate=median(matches)
        if estimate<request.get('minimum_measured_seconds',120):continue
        assessed.append({'case':case,'class':cls,'remaining_in_group':group_count[cls,lv],'already_started_in_group':confirmed.get((cls,lv),0),
                         'median_active_seconds':estimate,'observed_complete_cases':len(matches),'estimate_basis':basis})
    # A cluster which has not been warmed on the original host avoids throwing
    # away locality already paid for by that host. Multiple sibling transfers
    # share the new host's exact joint-menu and raw-numerical caches.
    return sorted(assessed,key=lambda r:(r['class'] not in costed,r['already_started_in_group']>0,-r['median_active_seconds'],
                  -r['remaining_in_group'],r['class'],r['case']))[:request.get('limit',8)]


def verified_case(folder,case):
    from math import fsum
    from .handoff import COLUMNS
    from .store import unpack,LANES
    who,shelf,lv=case;ed=policy()['edition'];record={}
    with closing(connection(folder/'damage.sqlite3')) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='current_cell'").fetchone():
            raise ValueError(('transferred case not yet completely signed',case))
        entity=db.execute('SELECT id FROM identity WHERE identity=? AND shelf=?',(who,shelf)).fetchone()
        if entity is None:
            raise ValueError(('transferred case not yet completely signed',case))
        who_id=entity[0]
        for row in db.execute('SELECT c.lane,v.* FROM current_cell v JOIN cell c ON c.id=v.cell WHERE c.who=? AND c.level=? AND v.edition=?',(who_id,lv,ed)):
            terms=list(db.execute('SELECT f.profile,f.weight,f.measurement,f.receipt,v.body FROM current_fixed f JOIN current_value v ON v.measurement=f.measurement WHERE f.who=? AND f.level=? AND f.lane=? AND f.edition=? ORDER BY f.profile',(who_id,lv,row['lane'],ed)))
            if len(terms)!=row['profile_count'] or digest([tuple(t)[:4] for t in terms])!=row['proof']:raise ValueError(('assignment fixed provenance differs',case,row['lane']))
            samples=[(float(t['weight']),unpack(t['body'])) for t in terms]
            fields=[fsum(w*x[v][k] for w,x in samples) for k in ('attributed','pct','unitAttributed') for v in ('N','own')]
            fields.extend(fsum(w*x[k] for w,x in samples) for k in ('base','unit','scarce','rich'))
            if fields!=[row[k] for k in COLUMNS] or abs(fsum(w for w,_ in samples)-1)>1e-11:raise ValueError(('assignment unrounded numbers differ',case,row['lane']))
            record[row['lane']]={'proof':row['proof'],'profiles':len(terms),'values':dict(zip(COLUMNS,fields))}
    if set(record)!=set(LANES):raise ValueError(('transferred case not yet completely signed',case))
    return record


def work_one(stage,grant):
    from .allocations import grant as effective
    from .planner import plan
    from .replay import _run_taskset,replay
    from .cohort_lock import claim
    from .source_snapshot import pin
    from .menu_leases import other_work_first,available
    case=grant['case'];who,shelf,lv=case;edition=policy()['edition'];role=host()
    if role!=grant['receiver'] or effective(*case,fresh=True)!=grant:raise ValueError(('not the newly signed numerical owner',case))
    if not (os.environ.get('DND5R_VECTOR_CPU_MASK') if os.name=='nt' else os.environ.get('DND5R_FLOW_PHYSICAL_CPUS')):raise RuntimeError('a real, available machine CPU lease is required')
    now=evidence(stage,case);then=dict(grant['source']);now.pop('source_bundle');then.pop('source_bundle')
    if now!=then:raise ValueError(('source or physical conditions changed since the release',case))
    tasks=plan(stage,identity=who,shelves=[shelf],levels=[lv],register=os.name=='posix')['tasks']
    if len(tasks)!=6:raise ValueError(('missing registered comparison on transferred level',case))
    if os.name=='nt':
        from .pc_claims import Claims
        from .yield_seat import PCLoanCheckpoint
        pc=pc_directory(stage);seat=grant['pc_slot'];dest=pc/SLOTS[seat][0]
        cpu=int(os.environ['DND5R_VECTOR_CPU_MASK'],16).bit_length()-1
        if cpu in (10,12,14) and os.environ.get('DND5R_CROSS_WORKER')=='1':
            os.environ.update(DND5R_PC_LOAN_SLOT=str(cpu),DND5R_PC_LOAN_FOLDER=str(pc))
            if (pc/f'assist{cpu}.pause').is_file():return False
        with closing(Claims(pc,50+int(os.environ['DND5R_VECTOR_CPU_MASK'],16).bit_length(),edition)) as holds:
            if not holds.completed(case):
                if not holds.take(case,seat):return False
                try:
                    with other_work_first():v=replay(stage,tasks=tasks,variant_dir=dest)
                    holds.finish(case,'partial' if v.get('deferred_shared_lanes') else 'signed')
                    if v.get('deferred_shared_lanes'):return False
                except PCLoanCheckpoint:holds.finish(case,'partial: requested native CPU returned after fixed receipt');return False
                except BaseException:holds.finish(case,'failed');raise
    else:
        dest=stage;pc=None
        with claim(stage,*case,edition) as held:
            if not held or not available(stage,*case):return False
            # The ordinary FLOW planner also sees the new ownership. The same
            # case lease gates both workers, independent of where a free core was.
            from .yield_seat import ElasticYield
            try:
                with other_work_first():v=_run_taskset(stage,tasks,accepted_host_grant=grant['proof'])
            except ElasticYield:return False
            if v.get('deferred_shared_lanes'):return False
    from .handoff import export
    packet=export(dest,*case,edition)
    if not packet:raise ValueError(('transferred case missing its transport proof',case))
    result=verified_case(dest,case);body={'source_grant':grant['proof'],'assignment':manifest(stage)['sha256'],'host':role,'case':case,'packet':packet.name,
         'ten_unrounded_by_lane':result,'source_at_evaluation':pin(),'source_at_release':grant['source']['source_bundle'],'result_sha256':digest(result)}
    f=stage/'damage-work/cross-host/completed'/(grant['proof']+'.json');atomic(f,json.dumps(body,ensure_ascii=False,indent=2).encode());return True


def received(stage,grant):
    from .source_revision import needed,proven
    case=grant['case'];who,shelf,lv=case;rule=needed(who,lv);ed=policy()['edition']
    with closing(connection(stage/'damage.sqlite3')) as db:
        rows=list(db.execute('SELECT c.id,c.lane,v.proof FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON i.id=c.who WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?',(*case,ed)))
        if len(rows)!=6 or any(rule and not proven(db,ed,r[0],rule) for r in rows):return None
    f=stage/'damage-work/cross-host/returned'/(grant['proof']+'.json')
    if f.is_file():
        existing=json.loads(f.read_bytes());saved=existing['ten_unrounded_by_lane']
        if existing['source_grant']==grant['proof'] and existing['result_sha256']==digest(saved) and all(saved[r[1]]['proof']==r[2] for r in rows):return existing
    output=verified_case(stage,case);doc={'source_grant':grant['proof'],'case':case,'computing_host':grant['receiver'],'verified_host':host(),
            'assignment':manifest(stage)['sha256'],'ten_unrounded_by_lane':output,'result_sha256':digest(output)}
    atomic(f,json.dumps(doc,ensure_ascii=False,indent=2).encode());return doc


def service(stage,only=None):
    """A free real slot takes only its previously released, collectively signed cases."""
    from .source_snapshot import pin,entry
    stage=Path(stage);root=stage/'damage-work/cross-host';tried=set();pin()
    while not pause_file(stage).is_file() and not (stage/'damage-work/postflight.pause').exists():
        if os.name=='posix' and os.environ.get('DND5R_CROSS_ELASTIC_SLOT')=='1':
            from .lease_priority import waiting
            if waiting():return
        found=False
        for grant in manifest(stage)['grants']:
            if not new_grant(stage,grant):continue
            h=grant['proof']
            if grant['receiver']!=host() or h in tried or only is not None and h not in only:continue
            if (root/'completed'/(h+'.json')).exists() or (root/'returned'/(h+'.json')).exists():continue
            tried.add(h)
            previous=os.environ.get('DND5R_TEST_STAGED_SOURCE');os.environ['DND5R_TEST_STAGED_SOURCE']=grant['source']['source_bundle']
            try:finished=entry('cross_host','work_one','work_one',stage,grant)
            finally:
                if previous is None:os.environ.pop('DND5R_TEST_STAGED_SOURCE',None)
                else:os.environ['DND5R_TEST_STAGED_SOURCE']=previous
                pin()
            if finished:
                if os.name=='posix':received(stage,grant)
                found=True;break
        if not found:break


def available_inbound(stage):
    from .cohort_lock import claim
    from .menu_leases import available
    root=stage/'damage-work/cross-host';held=set();work=pc_directory(stage);out=[]
    if os.name=='nt' and (work/'pc-cohorts.sqlite3').is_file():
        from .pc_claims import process
        with closing(connection(work/'pc-cohorts.sqlite3')) as db:
            held={tuple(r[:3]) for r in db.execute("SELECT identity,shelf,level,pid,birth FROM unit WHERE state='running'") if process(r[3])==r[4]}
    for g in manifest(stage)['grants']:
        if not new_grant(stage,g):continue
        h=g['proof'];case=tuple(g['case'])
        if g['receiver']!=host() or case in held or any((root/m/(h+'.json')).exists() for m in ('completed','returned','both-verified')):continue
        ledger=work/SLOTS[g['pc_slot']][0] if os.name=='nt' else stage
        if not available(ledger,*case):continue
        with claim(ledger,*case,policy()['edition']) as free:
            if free:out.append(h)
    return out


def dispatch(op,data,stage=STAGE):
    if op=='head':return manifest(stage)
    if op=='phase':
        f=stage/'damage-class-ready.json';return {'main_signed':f.is_file() and json.loads(f.read_bytes()).get('complete') is True}
    if op=='inbound':return available_inbound(stage)
    if op=='vacant':return vacant()
    if op=='available_work':return local_work(stage)
    if op=='qualification':return qualification(stage)
    if op=='candidate':return candidates(stage,data)
    if op=='reservations':
        admitted={g['proof'] for g in manifest(stage)['grants']};out=[]
        for f in (stage/'damage-work/cross-host/reserved').glob('*.json'):
            g=json.loads(f.read_bytes())
            if g['receiver']==data['receiver'] and g['proof'] not in admitted:out.append(g)
        return out
    if op=='reserve':return reserve(stage,data)
    if op=='prepare':return prepare(stage,data)
    if op=='commit':return commit(stage,data['proposal'],data['acknowledgments'])
    if op=='returned':
        observed={r['proof']:r for r in manifest(stage)['grants']};g=observed[data['proof']]
        return received(stage,g) if host()=='NERO-FLOW' else None
    if op=='confirm':
        grants={r['proof']:r for r in manifest(stage)['grants']};g=grants[data['grant']];reference=received(stage,g)
        if not reference or data['case']!=g['case'] or data['ordered_result']!=reference['result_sha256'] or data['values']!=reference['ten_unrounded_by_lane']:
            raise ValueError(('independent ten-column acceptance conflict',g['case']))
        atomic(stage/'damage-work/cross-host/both-verified'/(g['proof']+'.json'),json.dumps(data,ensure_ascii=False,indent=2).encode());return reference['result_sha256']
    if op in ('packet','accept_packet'):
        from .handoff import export,accept
        plan={r['proof']:r for r in manifest(stage)['grants']};g=plan[data['proof']]
        if host()!='NERO-FLOW':raise ValueError('the primary result receiver is on FLOW')
        if g['receiver']=='NERO-PC':
            f=stage/'damage-work/cross-host/packets'/packet_id(data['name']);f.parent.mkdir(parents=True,exist_ok=True)
            if op=='accept_packet':
                answer=accept(stage,f)
                if [answer['identity'],answer['shelf'],answer['level']]!=g['case']:raise ValueError('packet belongs to another person')
                return received(stage,g)
            return {'present':f.is_file(),'path':str(f.resolve())}
        if op!='packet':raise ValueError('the original PC verifies the new FLOW packet locally')
        proof=received(stage,g)
        if not proof:return {'present':False}
        f=export(stage,*g['case'],policy()['edition']);return {'present':True,'path':str(f.resolve()),'name':f.name,'receipt':proof}
    if op=='launch':
        limit=data['slots'];allowed=data['grants'];running=[]
        if not isinstance(limit,int) or limit<1 or limit>16:raise ValueError(limit)
        if os.name=='posix':
            for i in range(limit):
                from .postflight import active as running_unit
                name='dnd5r-strength-cross-'+digest(allowed)[:12]+'-'+str(i)
                if running_unit(name):running.append(name);continue
                cmd=['systemd-run','--user','--collect','--unit='+name,'--working-directory='+str(ROOT),'--property=Nice=6','--setenv=DND5R_CROSS_ELASTIC_SLOT='+str(int(i==0)),sys.executable,
                     'strength/flow_cpu.py','--wait','30','--tag','dpr-cross-host','1','--',sys.executable,'-Bu','-m','strength.damage.cross_host','work',*allowed]
                subprocess.run(cmd,check=True,capture_output=True);running.append(name)
        else:
            ensure_pc_monitor(stage)
            free=vacant()
            for cpu in free[:limit]:
                tag='dpr' if cpu in (2,4,6,8) else 'orchestration' if cpu==14 else 'dpr-loan'+str(cpu)
                p=subprocess.Popen([sys.executable,'-B','-m','strength.windows_cpu','--tag',tag,'--slots','1','--wait','30','--',
                    sys.executable,'-Bu','-m','strength.damage.cross_host','work',*allowed],creationflags=subprocess.CREATE_NO_WINDOW,env={**os.environ,'DND5R_CROSS_WORKER':'1'});running.append(p.pid)
        return running
    raise ValueError(op)


def on(machine,op,data):return dispatch(op,data) if host()==machine else request_remote(op,data)


def observed_dispatch(stage):
    """Time occupied by the source release, two acknowledgments and recipient launch."""
    import math
    receipts=stage/'damage-work/cross-host/issued';grants={g['proof']:g for g in manifest(stage)['grants']}
    costs=[]
    for path in receipts.glob('*.json'):
        record=json.loads(path.read_bytes());group=record.get('grants',())
        if not group or any(h not in grants for h in group):continue
        seconds=path.stat().st_mtime-min(grants[h]['released_at'] for h in group)
        if seconds>0:costs.append((seconds/len(group),len(group),record['digest']))
    if len(costs)<10:return None
    costs.sort();p90=costs[math.ceil(.9*len(costs))-1][0]
    return {'actual_release_batches':len(costs),'actual_transferred_levels':sum(row[1] for row in costs),
            'p90_dispatch_seconds_per_level':p90,'minimum_measured_seconds':min(120.,max(30.,8*p90)),
            'observed_batches_sha256':digest(costs)}


def exchange(receiver,quantity,*,minimum_idle_seconds=30,min_level=11,fill_idle=False):
    if os.name!='nt':raise ValueError('the cross-host coordinator uses NERO-PC and its authenticated FLOW connection')
    donor='NERO-FLOW' if receiver=='NERO-PC' else 'NERO-PC'
    if receiver not in ('NERO-PC','NERO-FLOW') or not isinstance(quantity,int) or not 1<=quantity<=16:raise ValueError((receiver,quantity))
    if minimum_idle_seconds<15:raise ValueError('confirm at least two separated observations of actual free capacity')
    stage=STAGE;root=stage/'damage-work/cross-host';journal=root/'open-plan.json'
    if journal.is_file():
        state=json.loads(journal.read_bytes())
        if (state['donor'],state['receiver'])!=(donor,receiver):raise ValueError('resume the in-progress cross-host exchange first')
        proposal=state['proposal'];fresh=state['fresh'];free=state['free_slots'];head=proposal['previous']
    else:
        orphans=on(donor,'reservations',{'receiver':receiver});first=set(on(receiver,'vacant',{}))
        if not first and not orphans:return {'moved':0,'reason':'receiving physical cores are occupied'}
        if first:time.sleep(minimum_idle_seconds)
        free=sorted(first&set(on(receiver,'vacant',{})))
        if not free and not orphans:return {'moved':0,'reason':'no sustained released physical slot'}
        if not orphans:
            local=on(receiver,'available_work',{})
            if local['ready']:return {'moved':0,'reason':'receiver has its own eligible unclaimed numerical case','local':local['example']}
        if qualification(stage)!=request_remote('qualification',{}):raise ValueError('cross-host control copies differ')
        pc=manifest(stage);flow=request_remote('head',{});head=pc['sha256']
        if pc!=flow:raise ValueError('hosts present different previous supplemental manifests')
        # Recover any release made before a transport interruption from its
        # original signed receipt, rather than generating a second source owner.
        drafts=root/('draft-'+receiver+'.json');grants=json.loads(drafts.read_bytes()) if drafts.is_file() else []
        merged={g['proof']:g for g in [*grants,*orphans]};grants=list(merged.values())
        goals=min(quantity,2*len(free));limit=max(16,goals*4)
        options=on(donor,'candidate',{'limit':limit,'min_level':min_level})
        if fill_idle and len(options)<goals and not orphans:
            measured=observed_dispatch(stage)
            if measured:
                if min_level>5:
                    options.extend(on(donor,'candidate',{'limit':limit,'min_level':5,'max_level':min_level-1,
                                   'minimum_measured_seconds':120}))
                prior_options={tuple(r['case']) for r in options}
                if len(options)<goals:
                    more=on(donor,'candidate',{'limit':limit,'min_level':5,'max_level':20,
                                               'minimum_measured_seconds':measured['minimum_measured_seconds']})
                    options.extend({**r,'released_seat_cost_control':measured} for r in more if tuple(r['case']) not in prior_options)
        taken={tuple(r['case']) for r in grants}
        for option in options:
            if len(grants)>=goals:break
            if tuple(option['case']) in taken:continue
            try:g=on(donor,'reserve',{'receiver':receiver,'case':option['case'],'scheduling_evidence':{k:v for k,v in option.items() if k not in ('case','class')}})
            except (ValueError,RuntimeError) as exc:
                if not any(x in str(exc) for x in ('already taken','existing or partially','still owns this','current FLOW production pack')):raise
                continue
            grants.append(g);taken.add(tuple(g['case']));atomic(drafts,json.dumps(grants,ensure_ascii=False).encode())
        if not grants:return {'moved':0,'reason':'no legally eligible untouched expensive case'}
        proposal=propose(stage,grants);fresh=[g['proof'] for g in grants]
        state={'donor':donor,'receiver':receiver,'free_slots':free,'fresh':fresh,'proposal':proposal}
        atomic(journal,json.dumps(state,ensure_ascii=False,indent=2).encode())
    acknowledgments={machine:on(machine,'prepare',proposal) for machine in ('NERO-PC','NERO-FLOW')}
    payload={'proposal':proposal,'acknowledgments':acknowledgments}
    # The source loses its right to execute before the recipient is admitted.
    former=on(donor,'commit',payload);next_owner=on(receiver,'commit',payload)
    if former!=next_owner or on(donor,'head',{})!=on(receiver,'head',{}):raise ValueError('cross-host commit readback differs')
    ensure_pc_monitor(stage)
    workers=on(receiver,'launch',{'slots':min(len(free),len(fresh)),'grants':fresh}) if free else []
    result={'moved':len(fresh),'previous':head,'digest':former,'receiver':receiver,'grants':fresh,'workers':workers,'observed_free_slots':free,'observed_idle_seconds':minimum_idle_seconds}
    atomic(root/'issued'/(former+'.json'),json.dumps(result,ensure_ascii=False,indent=2).encode())
    journal.unlink(missing_ok=True);(root/('draft-'+receiver+'.json')).unlink(missing_ok=True);return result


def balance():
    from .menu_leases import try_lease
    if os.name!='nt':raise RuntimeError('the two-host coordinator runs on its existing authenticated PC control station')
    root=STAGE/'damage-work/cross-host';keeper=try_lease(root,digest('single idle-seat balancer'))
    if not keeper:return
    with closing(keeper):
        while not pause_file(STAGE).exists():
            ctl=json.loads((ROOT/'tmp/strength-vectors/execution-policy.json').read_bytes())
            if not ctl.get('new_local_cpu_workers'):time.sleep(60);continue
            try:
                if request_remote('phase',{})['main_signed']:return
                pending=root/'open-plan.json';choice=[json.loads(pending.read_bytes())['receiver']] if pending.is_file() else (['NERO-PC'] if resumed_state(STAGE)[0] else ['NERO-PC','NERO-FLOW'])
                for recipient in choice:
                    if not pending.is_file():
                        free=on(recipient,'vacant',{})
                        if not free:continue
                        existing=on(recipient,'inbound',{})
                        if existing:
                            on(recipient,'launch',{'slots':min(len(free),len(existing)),'grants':existing});continue
                    lock=try_lease(root,digest('single assignment coordinator'))
                    if lock is None:continue
                    with closing(lock):report=exchange(recipient,16,fill_idle=True)
                    if report['moved']:
                        atomic(root/'last-real-transfer.json',json.dumps({**report,'at':time.time()},ensure_ascii=False,indent=2).encode());break
            except (OSError,subprocess.SubprocessError) as exc:
                atomic(root/'connection-wait.json',json.dumps({'error':repr(exc),'at':time.time()}).encode())
            except (ValueError,RuntimeError) as exc:
                atomic(root/'allocation-needs-check.json',json.dumps({'error':repr(exc),'at':time.time()}).encode());raise
            time.sleep(180)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('op',choices=('head','vacant','available_work','candidate','reserve','prepare','commit','returned','launch','work','exchange','confirm','accept_packet','packet','reservations','qualification','sync','phase','balance','inbound'))
    parser.add_argument('keys',nargs='*');parser.add_argument('--receiver',choices=('NERO-PC','NERO-FLOW'));parser.add_argument('--cases',type=int,default=2)
    parser.add_argument('--fill-idle',action='store_true',help='use same-tier cost observations for a spare real core after expensive contenders are exhausted')
    args=parser.parse_args()
    if args.op=='work':print(service(STAGE,set(args.keys) if args.keys else None))
    elif args.op=='balance':balance()
    elif args.op=='exchange':
        from .menu_leases import try_lease
        guard=try_lease(STAGE/'damage-work/cross-host',digest('single assignment coordinator'))
        if guard is None:raise RuntimeError('the existing host transfer coordinator still owns this transaction')
        with closing(guard):print(json.dumps(exchange(args.receiver,args.cases,fill_idle=args.fill_idle),ensure_ascii=False))
    elif args.op=='sync':print(json.dumps(sync_returns(STAGE),ensure_ascii=False))
    else:print(json.dumps(dispatch(args.op,json.loads(sys.stdin.buffer.read() or b'{}')),ensure_ascii=False))
