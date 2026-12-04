"""Reclaim only incomplete, released numerical cells from a transient SQLite writer conflict."""
from contextlib import closing
from pathlib import Path
import json,os,time
from .assignment import policy,slot_for
from .handoff import atomic
from .store import connection,digest,LANES

def enroll(stage):
    from .scope import included
    from .resume import pool
    stage=Path(stage);root=stage/'damage-work';cost=root/'costs.sqlite3';jobs=root/'priority';ed=policy()['edition']
    if not cost.is_file():return {'observed':0,'open':0,'new':0}
    with closing(connection(cost)) as src:
        rows=list(src.execute("""SELECT identity,shelf,level,max(id) FROM cost WHERE error LIKE '%database is locked%'
                OR error LIKE '%database table is locked%' GROUP BY identity,shelf,level"""))
    cases={(w,s,lv):last for w,s,lv,last in rows}
    for file in root.glob('queue-*/dispatch-*.json'):
        try:failed=json.loads(file.read_bytes()).get('failed',[])
        except FileNotFoundError:continue
        for r in failed:
            if r.get('identity') and ('database is locked' in r.get('error','') or 'database table is locked' in r.get('error','')):
                cases.setdefault((r['identity'],r['shelf'],r['level']),file.stem)
    for f in (jobs/'failed').glob('*.json'):
        try:report=json.loads(f.read_bytes())
        except FileNotFoundError:continue
        err=report.get('error','');q=report.get('request')
        if not q or not ('database is locked' in err or 'database table is locked' in err):continue
        history=jobs/'retryable-writer'/'previous';history.mkdir(parents=True,exist_ok=True)
        try:os.replace(f,history/(str(time.time_ns())+'-'+f.name))
        except FileNotFoundError:continue
        if not any((jobs/d/f.name).exists() for d in ('pending','claimed','complete')):
            atomic(jobs/'pending'/f.name,json.dumps(q,ensure_ascii=False).encode())
    in_progress=set()
    for phase in ('pending','claimed'):
        for path in (jobs/phase).glob('000-released-sqlite-writer-*.json'):
            try:in_progress.add(tuple(json.loads(path.read_bytes())['source_case']))
            except FileNotFoundError:pass
    retained=[];fresh=0;done=0;protected=set(map(tuple,json.loads((stage/'damage-flow-dispatch.json').read_bytes())['primary_inflight'])) if (stage/'damage-flow-dispatch.json').is_file() else set()
    with closing(connection(stage/'damage.sqlite3')) as db:
        for (who,shelf,lv),last in cases.items():
            view=db.execute('SELECT id,base FROM identity WHERE identity=? AND shelf=?',(who,shelf)).fetchone()
            if not view or not included(stage,who) or slot_for(who,view[1],lv,shelf) is not None:continue
            n=db.execute('SELECT count(*) FROM current_cell v JOIN cell c ON c.id=v.cell WHERE c.who=? AND c.level=? AND v.edition=?',
                         (view[0],lv,ed)).fetchone()[0]
            if n==len(LANES):done+=1;continue
            retained.append((who,shelf,lv,last,n));name='000-released-sqlite-writer-'+digest((who,shelf,lv,last))[:20]+'.json'
            if (who,shelf,lv) in in_progress:continue
            old=jobs/'complete'/name
            if old.is_file():
                history=jobs/'retryable-writer'/'previous';history.mkdir(parents=True,exist_ok=True)
                try:os.replace(old,history/(str(time.time_ns())+'-'+name))
                except FileNotFoundError:pass
            if any((jobs/q/name).is_file() for q in ('pending','claimed','complete','failed')):continue
            paid=db.execute('SELECT count(*) FROM current_fixed WHERE edition=? AND who=? AND level=?',(ed,view[0],lv)).fetchone()[0]
            req={'operation':'finish-shared-inputs','source_case':[who,shelf,lv],'released_sqlite_error':last,
                 'already_committed_fixed_rows':paid,
                 'flow_pool':'primary' if (view[1],lv) in protected else pool(view[1],lv)}
            atomic(jobs/'pending'/name,json.dumps(req,ensure_ascii=False).encode());fresh+=1
    result={'observed':len(cases),'subsequently_closed':done,'open':len(retained),'new':fresh,'incomplete':retained,'at':time.time()}
    atomic(root/'sqlite-writer-recovery.json',json.dumps(result,ensure_ascii=False,indent=2).encode());return result

def final(stage):
    """Bind recoverable writer timeouts to the eventual six signed results without re-running a solver."""
    stage=Path(stage);root=stage/'damage-work';status=enroll(stage)
    if status['open']:return {'complete':False,'unrecovered':status['open']}
    from .scope import included
    keys={}
    if (root/'costs.sqlite3').is_file():
        with closing(connection(root/'costs.sqlite3')) as d:
            for who,sh,lv,last in d.execute("""SELECT identity,shelf,level,max(id) FROM cost
                    WHERE error LIKE '%database is locked%' OR error LIKE '%database table is locked%' GROUP BY identity,shelf,level"""):
                keys[who,sh,lv]=last
    for f in root.glob('queue-*/dispatch-*.json'):
        for row in json.loads(f.read_bytes()).get('failed',[]):
            if row.get('identity') and ('database is locked' in row.get('error','') or 'database table is locked' in row.get('error','')):
                keys.setdefault((row['identity'],row['shelf'],row['level']),f.stem)
    cases=[];ed=policy()['edition']
    with closing(connection(stage/'damage.sqlite3')) as d:
        for (who,sh,lv),prior in sorted(keys.items()):
            if not included(stage,who):continue
            rows=list(d.execute('''SELECT c.lane,v.proof,v.profile_count FROM identity i JOIN cell c ON c.who=i.id
              JOIN current_cell v ON v.cell=c.id WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=? ORDER BY c.lane''',(who,sh,lv,ed)))
            if {q[0] for q in rows}!=set(LANES):return {'complete':False,'unresolved':[who,sh,lv]}
            cases.append({'case':[who,sh,lv],'prior_error_evidence':prior,'signed_lanes':{q[0]:[q[1],q[2]] for q in rows}})
    out={'complete':True,'edition':ed,'cases':cases,'real_subject_levels':len(cases),'six_signed_lanes_per_level':len(cases)*6,
         'ordered_evidence_sha256':digest(cases)}
    atomic(stage/'damage-sqlite-writer-recovery.json',json.dumps(out,ensure_ascii=False,indent=2).encode());return out
