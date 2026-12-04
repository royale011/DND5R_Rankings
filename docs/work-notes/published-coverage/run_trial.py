"""Freeze the executable and the exact set of eligible levels before launching paired day, field and damage jobs."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from hashlib import file_digest,sha256
import os,re,json,gzip,subprocess,argparse,shutil
from library import HERE,ROOT,TMP,read,load,write_bytes
NOTES=HERE.parent
TRIAL=NOTES/'tier-adventure-days/trial';FIELD=TRIAL.parent/'field-trial'
ENTRIES={'day':TRIAL/'roll.mjs','field':FIELD/'roll.mjs','harm':HERE/'harm.mjs'}
def digest(p):
    with p.open('rb') as stream:return file_digest(stream,'sha256').hexdigest()
def snapshot(folder):
    todo=list(ENTRIES.values());deps={FIELD/'field-settings.json'}
    while todo:
        p=todo.pop()
        if p in deps:continue
        deps.add(p)
        text=p.read_text('utf8')
        for part in re.findall(r"""(?:from\s*|import\s*)["'](\.[^"']+\.mjs)["']""",text):
            q=(p.parent/part).resolve();q.relative_to(NOTES);todo.append(q)
        for part in re.findall(r"""new\s+URL\(\s*["'](\.[^"']+\.json)["']\s*,\s*import\.meta\.url\s*\)""",text):
            q=(p.parent/part).resolve();q.relative_to(NOTES);deps.add(q)
    manifest={p.relative_to(NOTES).as_posix():digest(p) for p in sorted(deps)}
    key=sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18];base=folder/'engines'/key
    for p in deps:
        dest=base/p.relative_to(NOTES);dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.is_file():shutil.copyfile(p,dest)
        if digest(dest)!=manifest[p.relative_to(NOTES).as_posix()]:raise ValueError(dest)
    return key,base,manifest
def run(a):
    folder=a.input.resolve()
    if a.engine:
        recorded=folder/'batches'/a.engine_from/'engine.json'
        restored=folder.parent/'manifests'/(a.engine+'.json')
        if restored.is_file():recorded=restored
        manifest=load(recorded)
        engine=sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]
        if engine!=a.engine:raise ValueError(('requested version does not match source list',recorded,engine))
        base=folder.parent/'engines'/engine
        for name,expected in manifest.items():
            entry=(base/name).resolve();entry.relative_to(base.resolve())
            if digest(entry)!=expected:raise ValueError(('archived executable',entry))
    else:engine,base,manifest=snapshot(folder.parent)
    selection=load(a.selection) if a.selection else {}
    rematch={tuple(v) for v in load(a.jobs_file)} if a.jobs_file else set()
    src_txt=gzip.decompress((HERE/'setting-shares.csv.gz').read_bytes()).decode('utf-8-sig')
    import csv,io
    use={}
    parent_map={}
    if a.parent_study:
        from book_parents import register
        parent_map,_=register()
    for r in csv.DictReader(io.StringIO(src_txt)):
        if float(r['场景内采用率'])>0:
            cell=use.setdefault((r['环境'],int(r['等级'])),set());k=r['人物']
            if a.parent_study:
                cell.add(k)
                cell.update(v for q in (k,k+' [关联出版物]') if (v:=parent_map.get(q)))
            else:cell.add(k)
    jobs=[];ed=folder/'batches'/a.label;ed.mkdir(parents=True,exist_ok=True)
    if a.tasks==['harm'] or 'harm' in a.tasks:
        from dpr.resource_matrix.model import targets,LANES
        target_file=folder/'targets.json'
        if not (a.engine and target_file.is_file()):
            encoded=json.dumps({lv:{l:targets()[lv,l] for l in LANES} for lv in range(1,21)}).encode()
            write_bytes(target_file,encoded)
    world_hash=digest(folder/'world.json.gz')
    for lv in a.levels:
        data=folder/f'level-{lv}.json.gz';keys=set(json.loads(gzip.decompress(data.read_bytes()))['families'])
        data_hash=digest(data)
        control=set('Ref Artificer Barbarian Bard Cleric Druid Fighter Monk Paladin Ranger Rogue Sorcerer Warlock Wizard'.split())
        regions=['standard',*(s for (s,l) in sorted(use) if l==lv)]
        for region in regions:
            if a.regions and region not in a.regions:continue
            included=keys if region=='standard' else (control|{k for k in keys if k in use[region,lv] or k.removesuffix(' [关联出版物]') in use[region,lv]})
            if (a.selection or a.keys) and not (a.full_settings and region!='standard'):
                wanted=set(selection.get(str(lv),())) if a.selection else set(a.keys)
                included=included&(wanted|control)
                if not included-control:continue
            if len(included-control)==0 and region!='standard':continue
            if a.controls_only:included=keys&control
            for task in a.tasks:
                if region!='standard' and task=='harm':continue
                if rematch and (region,task,lv) not in rematch:continue
                run_keys=keys if task=='harm' and a.full_harm and region=='standard' else included
                for rep in ((0,1) if task in ('day','harm') else (0,)):
                    n=a.n if task!='harm' else a.harm;screen=a.screen
                    seed=((870251,431887) if task=='day' else (1639701,6757021))[rep]
                    out=Path('batches')/a.label/region/(task+str(rep))
                    job=dict(engine=engine,input=data_hash,world=world_hash,tierLevel=lv,task=task,setting=region,
                             keys=sorted(run_keys),n=n,screen=screen,seed=seed,out=out.as_posix())
                    if getattr(a,'barbs_mode',None):
                        job['barbsMode']=a.barbs_mode
                        if task=='field':
                            job['seed']=1512201
                            job['seeds']=[1512201,8804107]
                    jobs.append(job)
    if getattr(a,'plan_only',False):
        from collections import Counter
        print(f'{len(jobs)} jobs; {dict(Counter(j["task"] for j in jobs))}; engine {engine}; n={a.n} per seed')
        return
    def worker(job):
        task=job['task'];lv=job['tierLevel'];out=folder/job['out'];out.mkdir(parents=True,exist_ok=True)
        raw=out/f'level-{lv}.json.gz';stamp=out/f'level-{lv}.receipt.json'
        if raw.is_file() and stamp.is_file():
            old=load(stamp)
            if old.get('job')==job and old.get('result')==digest(raw):return 'cached',task,lv
        cmd=['node',str(base/ENTRIES[task].relative_to(NOTES)),f'levels={lv}',f"n={job['n']}",f"screen={job['screen']}",f"seed={job['seed']}",
             ('run=' if task=='day' else 'folder=')+job['out']]
        if job['setting']!='standard':cmd+=['setting='+job['setting']]
        if job['setting']!='standard' or a.keys or a.selection or a.controls_only:cmd+=['keys='+'|'.join(job['keys'])]
        if task=='day':cmd+=['days='+','.join(str(i) for i in range((0 if lv<=4 else 5 if lv<=10 else 10 if lv<=16 else 15),(5 if lv<=4 else 10 if lv<=10 else 15 if lv<=16 else 20))),
                              'train='+('290117' if job['seed']==870251 else '913991')]
        env={**os.environ,'DND5R_TRIAL_CACHE':str(folder)}
        if 'barbsMode' in job:env['DND5R_BARBS']=job['barbsMode']
        result=subprocess.run(cmd,env=env,capture_output=True,encoding='utf8',errors='replace')
        if result.returncode:raise RuntimeError((task,job['setting'],lv,result.stderr[-2400:]))
        outdata=json.loads(gzip.decompress(raw.read_bytes()))
        if job.get('seeds') and outdata.get('seeds')!=job['seeds']:
            raise ValueError(('field confirmation seeds',lv,outdata.get('seeds')))
        rows=outdata.get('all',outdata.get('rows',outdata.get('data')))
        observed={r['key'] if isinstance(r,dict) else r[0] for r in rows}
        if observed!=set(job['keys']):raise ValueError(('roster',task,lv,observed^set(job['keys'])))
        write_bytes(stamp,json.dumps({'job':job,'result':digest(raw)},ensure_ascii=False,sort_keys=True).encode())
        return job['setting'],task,lv
    write_bytes(ed/'engine.json',json.dumps(manifest,indent=2,sort_keys=True).encode())
    print(f'{len(jobs)} jobs; engine {engine}; n={a.n} per seed',flush=True)
    with ThreadPoolExecutor(a.workers) as pool:
        futures={pool.submit(worker,j):j for j in jobs}
        for i,f in enumerate(as_completed(futures),1):
            try:r=f.result()
            except BaseException:
                for job in futures:job.cancel()
                raise
            if i==1 or i%10==0 or i==len(jobs):print(i,len(jobs),r,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--input',type=Path,default=TMP/'current');a.add_argument('--tasks',nargs='+',choices=tuple(ENTRIES),default=list(ENTRIES))
    a.add_argument('--regions',nargs='+');a.add_argument('--keys',nargs='+');a.add_argument('--selection',type=Path);a.add_argument('--levels',type=int,nargs='+',default=list(range(1,21)))
    a.add_argument('--jobs-file',type=Path);a.add_argument('--full-harm',action='store_true');a.add_argument('--full-settings',action='store_true');a.add_argument('--parent-study',action='store_true')
    a.add_argument('--engine',help='Reuse an existing transitive executable manifest after validating all file hashes.')
    a.add_argument('--engine-from',default='delta',help='Label owning the requested manifest.')
    a.add_argument('--controls-only',action='store_true',help='Replay the 13 fixed class sheets and their ordinary substitute in each setting.')
    a.add_argument('--workers',type=int,default=4);a.add_argument('--n',type=int,default=512);a.add_argument('--screen',type=int,default=64)
    a.add_argument('--harm',type=int,default=1024);a.add_argument('--label',default='main')
    a.add_argument('--plan-only',action='store_true')
    a.add_argument('--barbs-mode',choices=('on','off','legacy'));run(a.parse_args())
