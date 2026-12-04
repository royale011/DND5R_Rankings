"""Build only eligible fixed sheets and publish union results on both real party shells."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import hashlib,json,os,shutil,subprocess
from parity_residual_run import WORK,PARITY,HERE,TMP,CONTROLS,ENTRY,digest,readzip,writezip,write,read,SPECIAL
from parity_residual_choices import FOCUS,PATHS,fix_raw
from specialist_results import getrows,runargs,dump,allsettings
from settings import families
from ambuscade_turn import ENGINE,frozen
from setting_damage import compact_cards,SEEDS as REGSEEDS

tags=('day0','day1','field0')
control=set(CONTROLS)
def sha(obj):
    return hashlib.sha256(json.dumps(obj,separators=(',',':'),ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def enrolled(symbol,s):
    if s.cls in FOCUS:return FOCUS[s.cls]
    if s.cls in ('Psion','Illrigger','Pugilist','Blood Hunter'):return PATHS.get(s.name,100)
    return 100

def role_levels():
    from parity_inputs import subjects
    registry=subjects('shelves')
    return {key:enrolled(key,s) for key,s in registry.items() if enrolled(key,s)<=s.limit}

def origin(k):
    return k.removesuffix(' [关联出版物]').removesuffix(' [关联出版物·仅换燃烧之手]')

def cards(a):
    from book_parents import register
    parents,_=register();minimum=role_levels();plan={};rows=[];tasks=[];private=defaultdict(dict)
    groupworld={}
    for g in ('production','shelves','selective'):
        dst=WORK/g;dst.mkdir(exist_ok=True,parents=True);shutil.copyfile(PARITY/g/'world.json.gz',dst/'world.json.gz')
        groupworld[g]=readzip(dst/'world.json.gz')
    shares={};roster=json.loads((PARITY/'setting-damage/roster.json').read_text('utf8'))
    for r in read(HERE/'setting-shares.csv.gz'):
        if float(r['场景内采用率'])<=0:continue
        k=r['人物'];lv=int(r['等级']);env=r['环境']
        for key in {k,k+' [关联出版物]',parents.get(k),parents.get(k+' [关联出版物]')}:
            if key:shares.setdefault((key,lv),set()).add(env)
    for lv in a.levels:
        f=f'level-{lv}.json.gz';rec={}
        for g in ('production','shelves','selective'):
            path=PARITY/g/f;source=readzip(path)
            chosen={k for k in source['families'] if minimum.get(origin(k),100)<=lv}
            raw=compact_cards(path,chosen|control)
            before=raw['profiles'];new=[]
            for sht in before:new.append(fix_raw(sht))
            assert all(n==o for n,o in zip(new,before) if not n.get('publication',{}).get('residual'))
            raw['profiles']=new
            writezip(WORK/g/f,raw)
            for k in sorted(chosen):
                pids={i for prep in raw['families'][k] for stock in prep for ids,wt in stock for i in ids}
                assert all(new[i].get('publication',{}).get('residual') for i in pids),(lv,g,k)
                # The global spell store differs across production/shelves. Select
                # and hash precisely the shelf and cards of the matched identity.
                sheet=[[[(list(map(lambda i:sha(new[i]),ii)),wt) for ii,wt in stock] for stock in window] for window in raw['families'][k]]
                sig=sha([sheet,groupworld[g]['publishedTables'].get(k)])
                previous=rec.get((k,sig))
                if not previous:rec[k,sig]=[g,[]]
                rec[k,sig][1].append(g)
                rows.append((g,k,lv,len(pids),len({sha(new[i]) for i in pids}),sig,digest(path),digest(WORK/g/f)))
        for (k,sig),(g,groups) in rec.items():
            for env in ['standard',*sorted(shares.get((k,lv),()))]:
                if env!='standard' and k not in roster.get(f'{lv}/{env}',{}):continue
                private[lv].setdefault((g,env),[]).append(k)
                for gg in groups:
                    for tag in tags:
                        tasks.append(dict(group=gg,key=k,lv=lv,env=env,kind=tag,file=f"parity-residual/joined/{g}/batches/full/{env}/{tag}/{f}"))
                    if env!='standard':
                        tasks.append(dict(group=gg,key=k,lv=lv,env=env,kind='regionalWindows',file=f"parity-residual/setting-damage/samples/{f}"))
        plan[lv]=[dict(group=group,env=env,keys=sorted(keys)) for (group,env),keys in sorted(private[lv].items())]
    digestPath=WORK/'engine.json';version=hashlib.sha256(digestPath.read_bytes()).hexdigest()[:18]
    paired=[dict(group=row['group'],key=row['key'],lv=row['lv'],env='standard',kind='controlled',
                 file='/'.join(row['file'].split('/')[:3])+f"/legacy/level-{row['lv']}.json.gz")
            for row in tasks if row['env']=='standard' and row['kind']=='day0']
    dump(WORK/'plan.json',plan);dump(WORK/'affected.json',dict(engine=version,parent='d27a6723140481b50f',controls=list(CONTROLS),tasks=[*tasks,*paired]))
    write('parity-residual-inputs.csv',['组','身份','等级','付费输入数','唯一修正张数','逐卡及同书权限SHA256','原整级SHA256','局部新量SHA256'],rows)
    prepregion(plan)
    print(len(minimum),'source identities;',len(rows),'group-levels;',len(tasks),'declared raw destinations',flush=True)

def panels(a):
    from parity_residual_probes import run
    run(a)

def ward(a):
    from parity_residual_ward import run
    run(a)

def rules(a):
    from parity_residual_evidence import run
    run()

def check(a):
    p=subprocess.run(['node',str(HERE/'parity_residual_checks.mjs')],capture_output=True)
    if p.returncode:raise ValueError(p.stderr.decode('utf8','replace')[-1800:])
    probes=json.loads((WORK/'controls.json').read_text('utf8'))
    write('parity-residual-rule-controls.csv',['对照','实际','预期'],((name,json.dumps(v,ensure_ascii=False),json.dumps(oracle,ensure_ascii=False)) for name,v,oracle in probes))
    print(len(probes),'source controls',flush=True)

def legacy(a):
    from parity_residual_legacy import run
    run(a)

def manifest(a):
    f=WORK/'affected.json';data=json.loads(f.read_text('utf8'))
    base=[r for r in data['tasks'] if r['kind']!='controlled']
    rows=[dict(group=r['group'],key=r['key'],lv=r['lv'],env='standard',kind='controlled',
               file='/'.join(r['file'].split('/')[:3])+f"/legacy/level-{r['lv']}.json.gz")
          for r in base if r['env']=='standard' and r['kind']=='day0']
    assert len({(r['group'],r['key'],r['lv']) for r in rows})==len(rows)
    dump(f,{**data,"tasks":[*base,*rows]})
    print(len(base),len(rows),digest(f),flush=True)

def prepregion(plan):
    site=WORK/'setting-damage';site.mkdir(exist_ok=True)
    source=SPECIAL/'setting-damage'
    plants=PARITY/'setting-damage'
    register=json.loads((plants/'roster.json').read_text('utf8'))
    newer={};groups={}
    for level,entries in plan.items():
        want=defaultdict(set)
        for row in entries:
            env=row['env'];g=row['group']
            if env=='standard':continue
            key=f'{level}/{env}';found=newer.setdefault(key,{})
            for k in set(row['keys'])|control:
                found[k]=register[key][k];want['production' if k in control else g].add(k)
        if not want:continue
        groups[level]={g:compact_cards(WORK/g/f'level-{level}.json.gz',ids) for g,ids in want.items()}
        writezip(site/f'cards-{level}.json.gz',groups[level])
    dump(site/'roster.json',newer);shutil.copyfile(source/'panels.json',site/'panels.json')
    r=(source/'runner.mjs').read_text('utf8')
    assert r.count('day.specialistPositions=partyPosition;')==1
    r=r.replace('day.specialistPositions=partyPosition;','day.residualPositions=partyPosition;day.specialistPositions=partyPosition;')
    (site/'runner.mjs').write_text(r,'utf8');shutil.copytree(WORK/'engine',site/'runtime',dirs_exist_ok=True)
    shutil.copyfile(WORK/'engine.json',site/'runtime-manifest.json');(site/'samples').mkdir(exist_ok=True)

def run(a):
    plan=json.loads((WORK/'plan.json').read_text('utf8'));jobs=[]
    for lv in a.levels:
        for d in plan[str(lv)]:
            for tag in tags:jobs.append((lv,d['group'],d['env'],tag,set(d['keys'])))
    def worker(job):
        lv,g,env,tag,keys=job;folder=WORK/g;f=f'level-{lv}.json.gz'
        dest=WORK/'joined'/g/'batches/full'/env/tag;dest.mkdir(exist_ok=True,parents=True)
        raw=dest/f;proof=dest/f'level-{lv}.receipt.json';events=dest/f'level-{lv}.events.json'
        spec=[digest(folder/f),digest(folder/'world.json.gz'),digest(WORK/'engine.json'),sorted(keys),runargs(tag,lv,env)]
        if raw.exists() and proof.exists() and json.loads(proof.read_text('utf8'))==[spec,digest(raw)]:return
        out=os.path.relpath(dest,folder);cmd=['node',str(WORK/'engine'/ENTRY[tag[:-1]]),*runargs(tag,lv,env),
            'keys='+'|'.join(sorted(keys|control)),('run=' if tag.startswith('day') else 'folder=')+out]
        r=subprocess.run(cmd,capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(folder),'DND5R_BARBS':'on','DND5R_RESIDUAL_EVENTS':str(events)})
        if r.returncode:raise RuntimeError((lv,g,env,tag,r.stderr.decode('utf8','replace')[-2000:]))
        data=readzip(raw);_,ix=getrows(data,tag);assert {q[0] for q in ix}==keys|control
        dump(proof,[spec,digest(raw)])
    with ThreadPoolExecutor(a.jobs) as pool:
        fs={pool.submit(worker,j):j for j in jobs}
        for i,f in enumerate(as_completed(fs),1):
            f.result()
            if i==1 or i%20==0 or i==len(fs):print(i,len(fs),fs[f][:4],flush=True)

def regions(a):
    site=WORK/'setting-damage'
    def worker(lv):
        f=f'level-{lv}.json.gz';cards=site/f'cards-{lv}.json.gz'
        if not cards.exists():return
        raw=site/'samples'/f;receipt=raw.with_name(f'level-{lv}.receipt.json')
        sig=[digest(site/q) for q in ('runner.mjs','roster.json','panels.json','runtime-manifest.json')]+[digest(cards)]
        if raw.exists() and receipt.exists() and json.loads(receipt.read_text('utf8'))==[sig,digest(raw)]:return
        r=subprocess.run(['node',str(site/'runner.mjs'),str(lv),'128',*map(str,REGSEEDS)],capture_output=True,env={**os.environ,'DND5R_BARBS':'on'})
        if r.returncode:raise RuntimeError((lv,r.stderr.decode('utf8','replace')[-1800:]))
        dump(receipt,[sig,digest(raw)])
    with ThreadPoolExecutor(a.jobs) as pool:list(pool.map(worker,a.levels))
    print('regional 2 x 128',flush=True)

def reference_job(g,env,lv,tag,keys):
    """Frozen result for exactly these choices, or the unchanged full parent batch."""
    import gzip
    src=PARITY/g;f=f'level-{lv}.json.gz';core=control|keys
    candidates=[src/'batches/complete'/env/tag/f]
    if g=='selective':candidates+=[src/'batches/full'/env/tag/f]
    for path in candidates:
        receipt=path.with_name(f'level-{lv}.receipt.json')
        if not path.exists() or not receipt.exists():continue
        v=json.loads(receipt.read_text('utf8'));job=v.get('job',{})
        if job.get('engine')!=ENGINE or job.get('barbsMode')!='on' or job.get('n')!=512 or job.get('screen')!=48:continue
        if digest(path)!=v.get('result'):raise ValueError(('prior file hash',path))
        allowed=set(job['keys'])
        if core<=allowed:return path
    # A parent stage may still be measuring the full 595-seat matrix. The
    # matched sparse OFF replay is independent and can be reused afterward.
    out=WORK/'prior'/g;out.mkdir(exist_ok=True,parents=True)
    copied=out/f;world=out/'world.json.gz'
    mapping=(src/f,src/'world.json.gz');meta=out/f'{lv}.inputs.json'
    wanted=set().union(*(set(row['keys']) for row in json.loads((WORK/'plan.json').read_text('utf8'))[str(lv)] if row['group']==g))|control
    if not copied.exists():
        writezip(copied,compact_cards(mapping[0],wanted))
    if not world.exists():shutil.copyfile(mapping[1],world)
    local=out/'result'/env/tag;local.mkdir(exist_ok=True,parents=True)
    file=local/f;rc=local/f'level-{lv}.receipt.json'
    stamp=[digest(copied),digest(world),ENGINE,sorted(core),runargs(tag,lv,env)]
    if file.exists() and rc.exists() and json.loads(rc.read_text('utf8'))==[stamp,digest(file)]:return file
    cmd=['node',str(frozen()/ENTRY[tag[:-1]]),*runargs(tag,lv,env),'keys='+'|'.join(sorted(core)),
         ('run=' if tag.startswith('day') else 'folder=')+local.relative_to(out).as_posix()]
    p=subprocess.run(cmd,capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(out),'DND5R_BARBS':'on'})
    if p.returncode:raise ValueError((env,lv,g,tag,p.stderr.decode('utf8','replace')[-1300:]))
    dump(rc,[stamp,digest(file)]);return file

def compare(a):
    from collections import Counter
    plan=json.loads((WORK/'plan.json').read_text('utf8'));jobs=[]
    for lv in a.levels:
        for row in plan[str(lv)]:
            for tag in tags:jobs.append((lv,row['group'],row['env'],tag,set(row['keys'])))
    prior=WORK/'prior'
    # Precreate one immutable compact OFF sheet per group/level to prevent
    # simultaneously starting comparison workers from racing on gzip writes.
    for lv,g in sorted({(x[0],x[1]) for x in jobs}):
        src=PARITY/g;folder=prior/g;folder.mkdir(exist_ok=True,parents=True)
        f=f'level-{lv}.json.gz'
        keys=set().union(*(set(row['keys']) for row in plan[str(lv)] if row['group']==g))|control
        if not (folder/f).is_file():writezip(folder/f,compact_cards(src/f,keys))
        if not (folder/'world.json.gz').exists():shutil.copyfile(src/'world.json.gz',folder/'world.json.gz')
    def one(j):
        lv,g,env,tag,keys=j;off=reference_job(g,env,lv,tag,keys)
        return [lv,g,env,tag,str(off.relative_to(TMP)),digest(off)]
    with ThreadPoolExecutor(a.jobs) as pool:
        offs=list(pool.map(one,jobs))
    for lv in a.levels:
        chunk=[r for r in offs if r[0]==lv]
        if chunk:dump(WORK/'prior'/f'level-{lv}.json',chunk)
    print(len(offs),'matched original runs',flush=True)

def join(a):
    from collections import Counter
    tables=json.loads((WORK/'plan.json').read_text('utf8'));receipt=[];changes=[];events=[];regions=[]
    for lv in a.levels:
        f=f'level-{lv}.json.gz';lookup=WORK/'prior'/f'level-{lv}.json'
        refs={(g,env,tag):(TMP/path,sha0) for l,g,env,tag,path,sha0 in (json.loads(lookup.read_text('utf8')) if lookup.exists() else [])}
        for row in tables[str(lv)]:
            group,env,selected=row['group'],row['env'],set(row['keys'])
            for tag in tags:
                dst=WORK/'joined'/group/'batches/full'/env/tag/f;source,sig=refs[group,env,tag]
                observed=readzip(dst);_,after=getrows(observed,tag);_,before=getrows(readzip(source),tag)
                fixed=0;by=Counter()
                for k,r in after.items():
                    b=before[k]
                    if k[0] in control:
                        assert b==r,('fixed benchmark changed',group,env,lv,tag,k)
                        fixed+=1
                    else:
                        assert k[0] in selected;by[k[0]]+=int(b!=r)
                should=len([q for q in before if q[0] in control]);assert fixed==should
                efile=dst.with_name(f'level-{lv}.events.json')
                if efile.exists():
                    for desc,num in json.loads(efile.read_text('utf8')).items():
                        phase,_lvl,day,who,name=desc.split('|');events.append((lv,group,env,tag,phase,day,who,name,num))
                receipt.append((group,env,lv,tag,fixed,str(source.relative_to(TMP)),sig,str(dst.relative_to(TMP)),digest(dst)))
                changes.extend((group,env,lv,tag,k,by[k]) for k in sorted(selected))
        loc=WORK/'setting-damage/samples'/f
        if loc.exists():
            old=PARITY/'setting-damage/samples'/f;x=readzip(loc);b=readzip(old);assert x['n']==b['n']==128 and x['seeds']==b['seeds']
            for env,rr in x['regions'].items():
                for k,arr in rr.items():
                    assert len(arr)==8 and all(len(o)==2 and all(len(z)==2 and all(len(s)==2 and all(len(v)==8 for v in s) for s in z) for z in o) for o in arr)
                    prev=b['regions'][env][k]
                    if k in control:assert prev==arr,(lv,env,k,'regional comparator')
                    regions.append((lv,env,k,k in control,sum(g!=h for g,h in zip(prev,arr)),digest(old),digest(loc)))
    write('parity-residual-event-receipts.csv',['组','环境','等级','批次','逐位相同的参照原始行','原路径','原SHA256','修正路径','实测SHA256'],receipt)
    write('parity-residual-event-deltas.csv.gz',['组','环境','等级','批次','真实受评身份','实际改变记录数'],changes)
    write('parity-residual-event-triggers.csv.gz',['等级','组','环境','批次','训练／确认','日号','本职或子职','具名事件','发生次数'],events)
    write('parity-residual-regional-checks.csv.gz',['等级','环境','席位','固定参照','八窗改变数','原SHA256','新SHA256'],regions)
    print(sum(r[4] for r in receipt),'unchanged referee records;',sum(r[-1] for r in changes),'changed rows;',len(regions),'regional identity levels',flush=True)
