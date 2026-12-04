"""Run the quarter-card replacement on top of an exact absolute, by joint engine and level."""
import argparse,os,json,hashlib,time,shutil,subprocess
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from barbs_inputs import WORK,packed,save
from barbs_named_jobs import LROOT,jdump,study,get_cards
from barbs_guard_engine import guarded
from barbs_named_engine import BASIC,build,sha,finish_snapshot
from barbs_source_layer import participants
from barbs_named_join import SPEC,AMB
from library import TMP,HERE,write_bytes

build=lru_cache(12)(build)
FIXROOT=WORK/'fixed-run'
ORIGINAL=WORK/'inputs-annotated/official'
def qinfo(path):return json.loads(path.read_text('utf8'))
def livefile(path,timeout=0):
    if timeout:
        while not path.is_file():time.sleep(25)
    return path.is_file()
def snapshot_dir(core):
    # The signed physical runtime is immutable. Only the observations driver is added to this private copy.
    code=sha(HERE/'barbs_fixed_rear.mjs')[:16]
    dest=FIXROOT/'engines'/(core.name+'-'+code)
    if not (dest/'ready.json').is_file():
        import tempfile
        dest.parent.mkdir(parents=True,exist_ok=True);t=Path(tempfile.mkdtemp(dir=dest.parent))
        shutil.copytree(core,t,dirs_exist_ok=True);shutil.copyfile(HERE/'barbs_fixed_rear.mjs',t/'published-coverage/barbs_fixed_rear.mjs')
        jdump(t/'ready.json',{'signed':sha(core/'engine.json'),'driver':sha(HERE/'barbs_fixed_rear.mjs')})
        finish_snapshot(t,dest,'ready.json')
    return dest

def prepared(path):
    return {f"{q['key']}|{q['day']}|{q['shell']}":q for q in packed(path)['rows']}

@lru_cache(30)
def old_controls(group,region,lv):
    """Only Ref and the original fourth seat are needed to compare a separate publication's scored subjects."""
    rawroot=TMP/'parity'/group.removeprefix('final-');base=FIXROOT/'old-controls'/group
    w=rawroot/'world.json.gz';base.mkdir(parents=True,exist_ok=True)
    if not (base/w.name).exists():write_bytes(base/w.name,w.read_bytes())
    src=base/f'level-{lv}.json.gz'
    if not src.is_file():
        data=packed(rawroot/src.name);keep={};mini={'profiles':[],'families':{},'gearWeights':data['gearWeights']}
        def index(i):
            if i not in keep:keep[i]=len(mini['profiles']);mini['profiles'].append(data['profiles'][i])
            return keep[i]
        for name in ('Ref','Bard'):
            mini['families'][name]=[[[[[index(i) for i in choices],w] for choices,w in gear] for gear in window] for window in data['families'][name]]
        save(src,mini)
    engine=build(BASIC);allrows=[]
    full=rawroot/'batches/complete'/region
    tier=(lv>=5)+(lv>=11)+(lv>=17);di=range(5*tier,5*tier+5)
    for rep in (0,1):
        upstream=full/f'day{rep}'/f'level-{lv}.json.gz'
        old={s:r for s,r in prepared(upstream).items() if r['key'] in ('Ref','Bard')} if upstream.is_file() else {}
        changes=[18] if old and tier==3 and region=='standard' else [] if old else list(di)
        if changes:
            out=base/'measurements'/region/engine.name/f'day{rep}'/('-'.join(map(str,changes)))/src.name
            if not out.is_file():
                args=['node',str(engine/'tier-adventure-days/trial/roll.mjs'),f'levels={lv}','keys=Ref|Bard','n=512','screen=48',
                      f'seed={(870251,431887)[rep]}',f'train={(290117,913991)[rep]}','days='+','.join(map(str,changes)),
                      'run='+str(out.parent)]
                if region!='standard':args.append('setting='+region)
                proc=subprocess.run(args,env={**os.environ,'DND5R_TRIAL_CACHE':str(base),'DND5R_BARBS':'on'},capture_output=True,encoding='utf8',errors='replace')
                if proc.returncode:raise RuntimeError(('独立场上替补核对失败',proc.stderr[:1100]))
            old.update(prepared(out))
        allrows.append(old)
    return allrows

def setup(group,env,lv,layer,only_rep=None):
    base=TMP/'parity'/group.removeprefix('final-')
    if layer in ('common','ambuscade','specialist'):
        upstream=base/'batches/complete'/env
        paths=[upstream/f'day{j}'/f'level-{lv}.json.gz' for j in (0,1)]
        needed_reps=(0,1) if only_rep is None else (only_rep,)
        if not all(paths[j].is_file() for j in needed_reps):return None
        stages=[prepared(paths[j]) if j in needed_reps else {} for j in (0,1)]
        if layer=='ambuscade':core=build(TMP/'ambuscade-turn/engine');primary=AMB
        elif layer=='specialist':core=build(TMP/'specialist-actions/engine');primary=SPEC
        else:core=build(BASIC);primary=None
        original={s.rsplit('|',2)[0] for j in needed_reps for s in stages[j]}
        roster=original if primary is None else original&set(primary)
        if layer=='common' and group!='final-selective':
            roster={k for k in roster if not (k in AMB and lv<=5 or k in SPEC and lv>=SPEC[k] or 'Warlord/' in k and '/KT-CLL' in k)}
        if group=='final-selective' and layer=='common':roster&={'Ref','Bard','Gunslinger/Spellslinger/ValdaGunslinger [关联出版物·仅换燃烧之手]'}
        if not roster:return 'empty'
        # The normal reference and comparator also inherit the common complete high-tier scenario corrections.
        if layer=='common' or layer!='common' and env=='standard' and lv>=11:
            regular=build(BASIC)
            if group=='final-selective':
                # A separately signed f756 third card is absent from the original equipment-series register.
                modes='selective';stock=FIXROOT/'selective-old'/env/f'L{lv}.json.gz'
                if stage_special_selective(lv,group,env,base,stage=stock,engine=regular)=='pending':return None
                rows=packed(stock)
                for j in (0,1):stages[j].update(rows['days'][j])
            else:
                wanted=study([],group,env,lv,'common')
                if wanted:
                    patches=LROOT/'common'/regular.name/group/env/f'L{lv}'
                    for j in needed_reps:
                        f=patches/f'on-{j}/complete.json'
                        if not f.is_file():return None
                        rr=qinfo(f)
                        for mode in rr['files']:
                            ff=f.parent/mode/f'level-{lv}.json.gz';loaded=prepared(ff)
                            for rec in rr['index']:
                                if rec['nova']!=mode:continue
                                k,di,sh=rec['key'],rec['day'],rec['shell'];code=f'{k}|{di}|{sh}'
                                if layer=='common' or k in ('Bard','Ref'):stages[j][code]=loaded[code]
        if layer=='ambuscade':
            for j in (0,1):
                f=TMP/'ambuscade-turn/measured/on/standard'/f'day{j}'/f'level-{lv}.json.gz'
                if not f.exists():return None
                stages[j].update({k:v for k,v in prepared(f).items() if k.rsplit('|',2)[0] in roster})
        elif layer=='specialist':
            needed=study([],group,env,lv,'specialist')
            roster={k for _,k,_,_ in needed}
            if not roster:return 'empty'
            for j in (0,1):
                f=LROOT/'specialist'/core.name/group/env/f'L{lv}'/f'on-{j}/complete.json'
                if not f.exists():return None
                for nova in qinfo(f)['files']:
                    rows=prepared(f.parent/nova/f'level-{lv}.json.gz')
                    stages[j].update({k:v for k,v in rows.items() if k.rsplit('|',2)[0] in roster})
    else:
        registration=LROOT/'source-layers'/layer/'registration.json'
        if not registration.is_file():return None
        meta=qinfo(registration);inputmeta=qinfo(LROOT/'source-layers'/f'{layer}-input.json')
        if [group,env,lv] not in meta['jobs']:return 'empty'
        f=LROOT/'source-layers'/layer/'resolved'/group/env/f'L{lv}.json.gz'
        if not f.is_file():return None
        joint=packed(f);roster={code.rsplit('|',2)[0] for d in joint['days'] for code,v in d.items() if 'on' in v}
        if not roster:return 'empty'
        base=Path(inputmeta['inputs'][group]);core=build(Path(inputmeta['engine']))
        stages=[dict(d) for d in old_controls(group,env,lv)]
        for j in (0,1):
            for k,x in joint['days'][j].items():
                if 'on' in x:stages[j][k]=x['on']
    return base,core,roster,layer=='common',stages

def stage_special_selective(lv,group,env,base,stage,engine):
    if stage.is_file():return 'ok'
    if lv<11:save(stage,{'days':[{},{}]});return 'ok'
    from barbs_named_jobs import execute
    key='Gunslinger/Spellslinger/ValdaGunslinger [关联出版物·仅换燃烧之手]'
    p=packed(base/f'level-{lv}.json.gz');assert key in p['families']
    days=(14,) if lv<=16 else (15,18)
    delta={(j,k,di,sh):('original',True,'full-day') for j in (0,1) for k in (key,'Ref','Bard') for di in days for sh in (0,1)}
    merges=[]
    for rep in (0,1):
        execute(group,env,lv,'selective',engine,rep,'on',delta,input_root=base)
        f=LROOT/'selective'/engine.name/group/env/f'L{lv}'/f'on-{rep}/original'/f'level-{lv}.json.gz';merges.append(prepared(f))
    save(stage,{'days':merges});return 'ok'

def lock_cell(folder):
    """Lock the single advisory byte; Windows releases it even if a worker is interrupted."""
    from contextlib import contextmanager
    @contextmanager
    def held():
        folder.mkdir(exist_ok=True,parents=True)
        with (folder/'working.lock').open('a+b') as f:
            if not f.tell():f.write(b'0');f.flush()
            f.seek(0)
            if os.name=='nt':
                import msvcrt
                while True:
                    try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
                    except OSError:time.sleep(3);f.seek(0)
                try:yield
                finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX)
                try:yield
                finally:fcntl.flock(f,fcntl.LOCK_UN)
    return held()

def perform(group,env,lv,layer,only_rep=None):
    with lock_cell(FIXROOT/'locks'/layer/group/env/f'L{lv}'):
        return _perform(group,env,lv,layer,only_rep)

def _perform(group,env,lv,layer,only_rep=None):
    got=setup(group,env,lv,layer,only_rep)
    if not got:return False
    if got=='empty':return True
    src,core,roster,standard,stages=got
    eng=snapshot_dir(guarded(core));out=FIXROOT/'resolved-reactions'/layer/group/env/f'L{lv}'
    scc_keys=set(get_cards(group,lv)['sccKeys'])
    for j in ((0,1) if only_rep is None else (only_rep,)):
        dest=out/f'confirmation{j}.json.gz'
        rec=out/f'confirmation{j}.receipt.json'
        if rec.is_file() and dest.is_file():
            previous=qinfo(rec)
            if previous['engine']==eng.name and previous['input']==sha(src/f'level-{lv}.json.gz') and previous['official']==sha(ORIGINAL/f'level-{lv}.json.gz'):continue
            history=FIXROOT/'previous-windows'/previous['engine']/layer/group/env/f'L{lv}'
            history.mkdir(parents=True,exist_ok=True)
            for prior in (dest,rec,out/f'baseline{j}.json.gz'):
                if prior.exists() and not (history/prior.name).exists():shutil.copy2(prior,history/prior.name)
        daily=defaultdict(lambda:defaultdict(dict))
        for code,old in stages[j].items():
            k,di,sh=code.rsplit('|',2);di=int(di);sh=int(sh)
            if k not in roster and k not in ('Ref','Bard'):continue
            if not sh and k not in ('Ref','Bard'):
                if di!=18 and k not in scc_keys:continue
            if not sh and not standard and k not in roster and k!='Ref':continue
            if k=='Bard' and standard:
                daily[di][sh]['Bard@fixed']=old
            if sh or k=='Ref' or di==18 or k in scc_keys:daily[di][sh][k]=old
        for di,row in daily.items():
            for sh,k in row.items():
                if 'Ref' not in k:raise ValueError(('missing ref',di,sh,lv,layer))
        for_save={di:{sh:{k:{x:v[x] for x in ('policy','means','se','blocks','gain','draws') if x in v} for k,v in entries.items()}
                         for sh,entries in groups.items()} for di,groups in daily.items()}
        if not for_save:continue
        initial=out/f'unfunded{j}.json.gz';save(initial,{'days':for_save})
        previous=FIXROOT/'results'/layer/group/env/f'L{lv}';pre=previous/f'confirmation{j}.receipt.json';prior=previous/f'confirmation{j}.json.gz';same_fixed=False
        if pre.is_file() and prior.is_file():
            origin=qinfo(pre)
            if origin['original']==core.name and origin['input']==sha(src/f'level-{lv}.json.gz') and origin['sha256']==sha(prior):
                oldrows={(v['day'],v['shell'],v['key']):v for v in packed(prior)['rows']}
                need={(di,sh,k) for di,grouped in for_save.items() for sh,seats in grouped.items() for k in seats}
                if all(coord in oldrows or coord[1]==0 and coord[2]!='Bard@fixed' for coord in need):
                    same_fixed=True
                    for di,sh,k in need:
                        if (di,sh,k) in oldrows:
                            v=oldrows[di,sh,k];for_save[di][sh][k]={x:v[x] for x in ('policy','means','gain','se','blocks','draws','off','legacy') if x in v}
        cf=out/f'baseline{j}.json.gz';save(cf,{'days':for_save})

        cmd=['node',str(eng/'published-coverage/barbs_fixed_rear.mjs'),'region='+env,'source='+str(src),'official='+str(ORIGINAL),f'lv={lv}',f'rep={j}','cells='+str(cf),'dest='+str(dest),'sameFixed='+str(int(same_fixed))]
        proc=subprocess.run(cmd,capture_output=True,encoding='utf8',errors='replace')
        if proc.returncode:
            (out/'failure.txt').write_text(proc.stderr,encoding='utf8');raise RuntimeError((cmd,proc.stderr[:1300]))
        results=packed(dest)
        expected={(di,sh,key) for di,v in daily.items() for sh,entries in v.items() for key in entries}
        found={(v['day'],v['shell'],v['key']) for v in results['rows']}
        if expected!=found:raise ValueError(('fixed support coordinate missing',expected-found,found-expected))
        jdump(rec,{'engine':eng.name,'sha256':sha(dest),'input':sha(src/f'level-{lv}.json.gz'),'official':sha(ORIGINAL/f'level-{lv}.json.gz'),
                   'base':sha(cf),'unfunded':sha(initial),'sameFixed':same_fixed,'guard':guarded(core).name,'original':core.name,'n':512,'screen':48,'count':len(found)})
    return True

def run(layer,workers,include):
    if layer=='common':
        available=[(g,r,l) for g,r,l,n in qinfo(WORK/'published-confirmation-plan.json')['jobs']]+[('final-selective','standard',l) for l in range(1,21)]
    elif layer=='ambuscade':
        available=[(g,'standard',l) for g in ('final-production','final-shelves') for l in range(1,6)]
    elif layer=='specialist':
        rows=qinfo(TMP/'specialist-actions/affected.json')['tasks'];available=sorted({('final-production',r['env'],r['lv']) for r in rows if r['kind']=='day0'})
    else:
        f=LROOT/'source-layers'/layer/'registration.json'
        while not f.is_file():time.sleep(30)
        available=[tuple(v) for v in qinfo(f)['jobs']]
    if include:available=[x for x in available if x[0] in include]
    queue=list(available);completed=0;running={};limit=workers;recheck={}
    with ThreadPoolExecutor(limit) as pool:
        while queue or running:
            for task in list(queue):
                if len(running)>=limit:break
                g,r,l=task
                if recheck.get(task,0)>time.monotonic():continue
                # Admission checks before launching avoid parking a core on a source still being measured.
                if layer=='common' and not (TMP/'parity'/g.removeprefix('final-')/'batches/complete'/r/'day1'/f'level-{l}.json.gz').is_file():continue
                queue.remove(task);running[pool.submit(perform,*task,layer)]=task
            if running:
                from concurrent.futures import wait,FIRST_COMPLETED
                returned,_=wait(running,timeout=30,return_when=FIRST_COMPLETED)
                for future in returned:
                    task=running.pop(future)
                    try:ready=future.result()
                    except Exception as error:
                        import traceback
                        g,r,l=task;log=FIXROOT/'errors'/layer/g/r/f'L{l}.json'
                        jdump(log,{'task':task,'error':repr(error),'trace':traceback.format_exc(),'time':time.time()})
                        print('waiting after recorded error',layer,*task,repr(error)[:280],flush=True)
                        queue.append(task);recheck[task]=time.monotonic()+180;continue
                    if ready:
                        completed+=1;g,r,l=task;log=FIXROOT/'errors'/layer/g/r/f'L{l}.json'
                        if log.exists():
                            restored=json.loads(log.read_text('utf8'));restored['recovered']=True;jdump(log,restored)
                        print(layer,*task,completed,flush=True)
                    else:queue.append(task);recheck[task]=time.monotonic()+90
                if returned and all(not (FIXROOT/'results'/layer/g/r/f'L{l}').exists() for g,r,l in [task]):
                    time.sleep(1)
            else:time.sleep(30)
    jdump(FIXROOT/'resolved-reactions'/layer/('done-'+('-'.join(include) if include else 'all')+'.json'),{'jobs':len(available),'completed':completed})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--layer',default='common');p.add_argument('--workers',default=2,type=int);p.add_argument('--groups',nargs='+')
    a=p.parse_args();run(a.layer,a.workers,a.groups)
