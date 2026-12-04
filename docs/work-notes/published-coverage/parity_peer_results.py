"""Paid and ordinary official peers, measured at the same published local site."""
from collections import defaultdict,Counter
from functools import lru_cache
from statistics import mean
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,gzip,os,subprocess,shutil,zipfile
from library import TMP,HERE,CORE,read,write
from prepare import readzip,writezip
from run_trial import digest
from parity_peer_inputs import WORK,WHO,FIELD_JOBS,ARCHIVE,MANIFEST,add_stats,controls,legacy,damage,standard,standard_live,public
from parity_peer_scenes import PAID
from parity_residual_results import dump,runargs,getrows
from setting_damage import compact_cards
from barbs_fixed_service import ORIGINAL

def sources(lv,env,confirm=False):
    ds=[];field={};receipts=[];base=WORK/('confirmation' if confirm else 'measured')/env
    f=f'level-{lv}.json.gz'
    for tag in ('day0','day1','field0'):
        p=base/tag/f;cert=p.with_name(f'level-{lv}.receipt.json')
        raw=readzip(p);r=json.loads(cert.read_text('utf8'))
        assert r['result']==digest(p)
        if tag.startswith('day'):ds.append(getrows(raw,tag)[1])
        else:field={(k,i,c,b):(x,y) for k,_l,i,c,b,_p,x,y in raw['data']}
        receipts.append((env,lv,tag,str(p.relative_to(TMP)),r['result'],digest(cert)))
    return ds,field,receipts

def previous(lv,env):
    from barbs_results import absolute
    return absolute('final-production',env,lv,'on')

def ensure_original(lv,missing):
    assert set(missing)<=set(CORE)
    root=WORK/'fixed-native';root.mkdir(exist_ok=True)
    f=f'level-{lv}.json.gz';pub=WORK/'actors'/'world.json.gz'
    if not (root/'world.json.gz').exists():shutil.copyfile(pub,root/'world.json.gz')
    p=root/f;keys=set(missing)|{'Ref','Bard'}
    if not p.exists() or set(readzip(p)['families'])!=keys:writezip(p,compact_cards(ORIGINAL/f,keys))
    return root

def confirmation(a):
    """Only missing fixed-native cells need a second run when no signed identical
    common scene exists. Keep adopted branches in the first run."""
    plan=json.loads((WORK/'plan.json').read_text('utf8'));root=WORK/'fixed-native';jobs=[];audit=[]
    for lv in a.levels:
        block=[(key.split('/',1)[1],row) for key,row in plan.items() if key.startswith(f'{lv}/')]
        if not block:continue
        need=set(CORE)-set(block[0][1]['native'])
        if not need:continue
        ensure_original(lv,need)
        for env,s in block:
            try:previous(lv,env)
            except FileNotFoundError:
                for tag in ('day0','day1','field0'):jobs.append((lv,env,tag,sorted(need|{'Ref','Bard'}),s['days']))
                audit.append((lv,env,'缺同版本端点，仅补确认不足的正常职业','、'.join(sorted(need))))
            else:audit.append((lv,env,'沿用确已签出的相同行动和各席位','、'.join(sorted(need))))
    write('parity-peer-native-reuse.csv',['等级','环境','处理','普通职业'],audit)
    def work(spec):
        lv,env,tag,keys,kk=spec;folder=WORK/'confirmation'/env/tag;folder.mkdir(exist_ok=True,parents=True)
        f=f'level-{lv}.json.gz';p=folder/f;rc=p.with_name(f'level-{lv}.receipt.json')
        cmd=runargs(tag,lv,env)
        if tag.startswith('day'):cmd=[q for q in cmd if not q.startswith('days=')]+['days='+','.join(map(str,kk))]
        sig=[digest(WORK/'engine.json'),digest(root/f),digest(root/'world.json.gz'),keys,cmd]
        if p.exists() and rc.exists():
            old=json.loads(rc.read_text('utf8'))
            if old['measurement']==sig and old['result']==digest(p):return
        app='tier-adventure-days/'+('trial' if tag.startswith('day') else 'field-trial')+'/roll.mjs'
        result=subprocess.run(['node',str(WORK/'engine'/app),*cmd,'keys='+'|'.join(keys),
            ('run=' if tag.startswith('day') else 'folder=')+os.path.relpath(folder,root)],
            capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(root),'DND5R_BARBS':'on'})
        if result.returncode:raise RuntimeError((lv,env,tag,result.stderr.decode('utf8','replace')[-1100:]))
        dump(rc,dict(result=digest(p),measurement=sig))
    from concurrent.futures import as_completed
    with ThreadPoolExecutor(a.jobs) as pool:
        tasks={pool.submit(work,j):j for j in jobs}
        for i,f in enumerate(as_completed(tasks),1):
            f.result()
            if i==1 or i%45==0 or i==len(jobs):print(i,len(jobs),'missing fixed-native confirmations',flush=True)

def merge_local(lv,env,plan):
    days,field,receipts=sources(lv,env);needed=set(CORE)-set(plan['native']);_,shares=add_stats()
    confirmed=WORK/'confirmation'/env/'field0'/f'level-{lv}.json.gz'
    other_day=other_field={}
    if needed:
        if confirmed.exists():
            d2,other_field,extra=sources(lv,env,True);receipts+=extra
            for tag,secondary in zip(days,d2):
                for key,r in secondary.items():
                    if key[0] in ('Ref','Bard'):assert all(abs(x-y)<1e-10 for x,y in zip(r['means'],tag[key]['means']))
            other_day=d2
        else:other_day,other_field=previous(lv,env)
    newday=[];newfield=[];endpoint=[]
    for di in plan['days']:
        for sh in (0,1):
            ref=[z['Ref',di,sh]['means'][0] for z in days]
            for key in WHO:
                k='Bard' if key=='Bard@fixed' else key;p=0 if key=='Bard@fixed' or k+PAID not in plan['paid'] else shares.get(k,0)
                kk=k,di,sh; native=days if kk in days[0] else other_day
                base=[z[kk]['means'][0] for z in native]
                extra=[z[k+PAID,di,sh]['means'][0] for z in days] if p else base
                val=100*mean((1-p)*n+p*b-c for n,b,c in zip(base,extra,ref))
                newday.append([key,di,sh,val]);endpoint.append(['day',key,di,sh,0,p,*base,*extra,*ref])
    for i,c,lock in FIELD_JOBS:
        for key in WHO:
            k='Bard' if key=='Bard@fixed' else key;p=0 if key=='Bard@fixed' or k+PAID not in plan['paid'] else shares.get(k,0)
            kk=k,i,c,lock;base=field.get(kk,other_field.get(kk));assert base is not None,(env,lv,kk)
            extra=field[k+PAID,i,c,lock] if p else base
            val=[(1-p)*x+p*y for x,y in zip(base,extra)]
            newfield.append([key,i,c,lock,val]);endpoint.append(['field',key,i,c,lock,p,*base,*extra,*field['Ref',i,c,lock]])
    f=f'level-{lv}.json.gz';dest=WORK/'local'/env/f
    writezip(dest,dict(day=newday,field=newfield));parents=WORK/'source'/env/f;writezip(parents,endpoint)
    dump(dest.with_name(f'level-{lv}.receipt.json'),dict(result=digest(dest),dices=[870251,431887,1512201,8804107],
           endpoint=digest(parents),inputs=receipts))
    return receipts

def standard_file(lv):
    from barbs_results import absolute
    agreed=0
    try:
        from barbs_base_priority import absolute as just_official
        ds,fields=just_official(lv,'on')
    except FileNotFoundError:ds,fields=absolute('official','standard',lv,'on')
    else:
        try:full_days,full_fields=absolute('official','standard',lv,'on')
        except FileNotFoundError:pass
        else:
            for j in (0,1):
                for k,row in ds[j].items():
                    if k[0] not in WHO:continue
                    assert all(abs(x-y)<1e-11 for x,y in zip(row['means'],full_days[j][k]['means'])),('official day participant split',lv,k,j)
                    agreed+=len(row['means'])
            for k,x in fields.items():
                if k[0] not in WHO:continue
                assert all(abs(a-b)<1e-11 for a,b in zip(x,full_fields[k])),('official field participant split',lv,k)
                agreed+=2
    days,f=standard_live(lv)
    selected={(k,d,s) for k,d,s in ds[0] if (k,d,s) in days or (k.endswith(PAID) and (k.removesuffix(PAID),d,s) in days)}
    folds=[['day',k,d,s,*[rep[k,d,s]['means'] for rep in ds], [rep['Ref',d,s]['means'][0] for rep in ds]]
           for k,d,s in sorted(selected)]
    folds.extend(['field',k,i,c,b,*v] for (k,i,c,b),v in f.items())
    folds.extend(['field',k,i,c,b,*v] for (k,i,c,b),v in fields.items() if k.endswith(PAID) and (k.removesuffix(PAID),i,c,b) in f)
    name=f'level-{lv}.json.gz';writezip(WORK/'source/standard'/name,folds)
    dest=WORK/'standard'/name
    writezip(dest,dict(day=[[*ix,v] for ix,v in days.items()],field=[[*ix,list(v)] for ix,v in f.items()]))
    priority=TMP/'barbs/priority-13/results'/name;raw=priority.with_suffix('.receipt.json')
    providers={str(q.relative_to(TMP)):digest(q) for q in (priority,raw) if q.exists()}
    dump(dest.with_name(f'level-{lv}.receipt.json'),dict(result=digest(dest),fullProvider=providers,endpoint=digest(WORK/'source/standard'/name),n=2048,
        sameAvailableFullRosterValues=agreed))

def publish(a):
    plan=json.loads((WORK/'plan.json').read_text('utf8'));receipts=[]
    for lv in a.levels:
        for key,params in plan.items():
            sn,env=key.split('/',1)
            if int(sn)==lv:receipts+=merge_local(lv,env,params)
    write('parity-peer-regional-receipts.csv.gz',['环境','等级','试验','实际路径','结果SHA256','来源收据SHA256'],receipts)
    localcheck(a)
    print(len(receipts),'core local proof files',flush=True)

def localcheck(a):
    plan=json.loads((WORK/'plan.json').read_text('utf8'));rows=[]
    for key,_ in plan.items():
        lv,env=key.split('/',1);lv=int(lv)
        if lv not in a.levels:continue
        name=f'level-{lv}.json.gz';value=readzip(WORK/'local'/env/name);original=readzip(WORK/'source'/env/name)
        day={(k,di,s):x for k,di,s,x in value['day']};field={(k,i,c,h):xs for k,i,c,h,xs in value['field']}
        maximum=0.;counts=Counter()
        for kind,k,i,j,h,p,a0,a1,b0,b1,r0,r1 in original:
            assert 0<=p<=1 and all(-1e-10<=s<=1+1e-10 for s in (a0,a1,b0,b1,r0,r1))
            if k in ('Ref','Bard@fixed'):assert p==0
            weighted=[(1-p)*x+p*y for x,y in ((a0,b0),(a1,b1))]
            if kind=='day':
                x=100*((weighted[0]-r0)+(weighted[1]-r1))/2
                err=abs(day[k,i,j]-x)
                if k=='Ref':assert abs(x)<1e-9
            else:err=max(abs(m-n) for m,n in zip(weighted,field[k,i,j,h]))
            maximum=max(maximum,err);counts[kind]+=1
        assert maximum<1e-9 and counts=={'day':len(day),'field':len(field)}
        rows.append((lv,env,counts['day'],counts['field'],maximum))
    write('parity-peer-local-validation.csv',['等级','环境','由原始本人和替补复原的双岗坐标','由普通和付费端点复原的岗位坐标','最大算术差'],rows)
    print(len(rows),'local domains:',sum(x[2] for x in rows),'day seats;',sum(x[3] for x in rows),'field seats',flush=True)

def stage(a):
    plan=json.loads((WORK/'plan.json').read_text('utf8'));ready=[];pending=[]
    for lv in a.levels:
        try:
            standard_file(lv);ready.append(['standard',lv])
        except FileNotFoundError:pending.append(['standard',lv])
        for key,s in plan.items():
            sn,env=key.split('/',1)
            if int(sn)!=lv:continue
            try:
                merge_local(lv,env,s);ready.append([env,lv])
            except FileNotFoundError:pending.append([env,lv])
    print(len(ready),'ready /',len(pending),'await same-physics confirmation',flush=True)

def seal(a):
    import time
    requested=set(range(1,21));done=set();errors={}
    while done!=requested:
        promoted=[]
        for lv in sorted(requested-done):
            try:standard_file(lv)
            except FileNotFoundError as e:errors[lv]=str(e)
            else:done.add(lv);promoted.append(lv)
        if promoted:print('official 2048 sample levels',sorted(done),flush=True)
        if done!=requested:time.sleep(25)
    verify(a)

def verify(a):
    from parity_peer_inputs import load,from_archive
    for lv in a.levels:standard_file(lv)
    controls();raw=damage()
    for lv,data in raw.items():writezip(WORK/'damage'/f'level-{lv}.json.gz',[[*key,x] for key,x in data.items()])
    plan=json.loads((WORK/'plan.json').read_text('utf8'));fs=[];proof=[];witness=[]
    for lv in range(1,21):
        f=f'level-{lv}.json.gz'
        fs.extend(str(Path(folder)/f) for folder in ('controlled','damage','standard','source/standard'))
        fs.extend(str(Path(folder)/f'level-{lv}.receipt.json') for folder in ('controlled','standard'))
        for env in ['standard',*(n.split('/',1)[1] for n in plan if n.startswith(f'{lv}/'))]:
            d=load(lv,env);assert set(d)=={'legacy','harm','field','day'} and set(d['legacy'])==set(WHO)
            assert len(d['field'])==len(WHO)*len(FIELD_JOBS) and len(d['harm'])==len(WHO)*6
            if env!='standard':fs+= [f'local/{env}/{f}',f'local/{env}/level-{lv}.receipt.json',f'source/{env}/{f}']
            witness.append((lv,env,len(d['legacy']),len(d['day']),len(d['field']),len(d['harm'])))
    for f in ('engine.json','plan.json'):fs.append(f)
    for r in read(HERE/'parity-peer-regional-receipts.csv.gz'):
        p=TMP/r['实际路径'];assert digest(p)==r['结果SHA256']
        proof.append({**r,'actorsSHA256':json.loads(p.with_name(p.name.replace('.json.gz','.receipt.json')).read_text('utf8'))['measurement'][1]})
    source_table=WORK/'sources.json';dump(source_table,proof);fs.append('sources.json')
    source_artifacts=[HERE/'parity_peer_inputs.py',HERE/'parity_peer_scenes.py',HERE/'parity_peer_results.py',HERE/'barbs_base_priority.py',
        HERE/'barbs_results.py',HERE/'barbs-fixed-roster-levels.csv',HERE/'parity-peer-card-scope.csv',
        TMP/'parity/results/official-parity-probe-cells.csv.gz',HERE/'official-ward.csv.gz',HERE/'official-alarms.csv.gz',
        HERE/'official-paid-ward.csv.gz',HERE/'official-paid-civil.csv.gz',HERE/'official-paid-joint.csv.gz',
        HERE.parent/'overall-score-trial/civil-levels.csv.gz',HERE.parent/'overall-score-trial/joint-levels.csv.gz']
    staged=TMP/'parity/results/dpr-run.json'
    if staged.exists():source_artifacts.extend((staged,staged.with_name('dpr-levels.csv.gz')))
    else:source_artifacts.extend(q for q in (HERE/'dpr-run.json',HERE/'dpr-levels.csv.gz') if q.exists())
    source_artifacts.extend(WORK/'actors'/f'level-{lv}.json.gz' for lv in range(1,21))
    source_artifacts.extend(q for q in (WORK/'actors/world.json.gz',WORK/'corrected-field-filter.json',
        HERE/'barbs-official-run.json',TMP/'barbs/base-priority/run.json') if q.exists())
    dump(WORK/'source-signatures.json',{str(p.relative_to(HERE.parents[2]).as_posix()):digest(p) for p in source_artifacts if p.exists()})
    fs.append('source-signatures.json')
    actual=sorted(set(Path(n).as_posix() for n in fs))
    hashes={};dest=ARCHIVE.with_suffix('.pending')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as packet:
        for n in actual:
            data=(WORK/n).read_bytes();hashes[n]=hashlib.sha256(data).hexdigest();packet.writestr(n,data)
    os.replace(dest,ARCHIVE);dump(MANIFEST,dict(sha256=digest(ARCHIVE),files=hashes,officialRanks=13,
        source='signed official individual cards, actual standard fourth seat, source-qualified local encounters',localPairs=len(plan),
        commonControls=len(WHO),kinds=['legacy','field','day','harm']))
    public.cache_clear()
    for lv,env,*_ in witness:
        archived=from_archive(lv,env);current=load(lv,env)
        assert archived==current,('restored qualification',lv,env)
    write('parity-peer-data-coverage.csv',['等级','场景','独立受控身份数','双岗日×阵容座位数','正式门槛的岗位坐标数','伤害坐标数'],witness)
    threshold_table(witness)
    print(len(hashes),'archive members;',len(witness),'complete level and site groups;',digest(ARCHIVE),flush=True)

def threshold_table(witness):
    from parity_peer_inputs import load
    cuts=[]
    from statistics import mean
    for lv,env,*_ in witness:
        payload=load(lv,env)
        for channel in ('day','field','harm'):
            if channel=='harm' and env!='standard':continue
            data=payload[channel]
            for ix in sorted({key[1:] for key in data}):
                values={k:(100*mean(data[(k,*ix)]) if channel=='field' else 100*data[(k,*ix)] if channel=='harm' else data[(k,*ix)]) for k in WHO}
                for omit in ('扩展主职',*CORE):
                    opponents=sorted(((values[k],k) for k in CORE if k!=omit),key=lambda t:(-t[0],t[1]))
                    second,who=opponents[1];line=second if channel=='day' else max(second,values['Ref'],values['Bard@fixed'])
                    cuts.append((lv,env,channel,'/'.join(map(str,ix)),omit,opponents[0][1],who,second,values['Ref'],values['Bard@fixed'],line))
    write('parity-peer-scene-cuts.csv.gz',['等级','环境','题类','题号/阵容或分支','排除本职','最高对手','第二高对手','第二高结果pp','普通替补pp','固定诗人pp','标准门槛pp'],cuts)

def refresh_harm(a):
    """Refresh the twenty physical slices and their source receipt without a
    second simulation or duplicating the two-hundred-plus functional groups."""
    from official_func_damage_inputs import staged
    from parity_peer_inputs import from_archive,load
    current=staged(TMP/'parity/results')
    if not current:raise FileNotFoundError(TMP/'parity/results/dpr-run.json')
    if not ARCHIVE.exists():raise FileNotFoundError(ARCHIVE)
    public.cache_clear();metadata=public();damage.cache_clear();load.cache_clear()
    values=damage();files=dict(metadata['files']);changes={}
    for lv,v in values.items():
        name=f'damage/level-{lv}.json.gz';p=WORK/name
        writezip(p,[[k,l,val] for (k,l),val in v.items()])
        before=from_archive(lv)['harm']
        if before!=v:changes[name]=p.read_bytes()
    with zipfile.ZipFile(ARCHIVE) as old:
        sources=json.loads(old.read('source-signatures.json'))
    manifest=TMP/'parity/results/dpr-run.json';physical=manifest.with_name('dpr-levels.csv.gz')
    for p in (manifest,physical):sources[p.relative_to(HERE.parents[2]).as_posix()]=digest(p)
    dump(WORK/'source-signatures.json',sources);changes['source-signatures.json']=(WORK/'source-signatures.json').read_bytes()
    dst=ARCHIVE.with_suffix('.pending')
    with zipfile.ZipFile(ARCHIVE) as old,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as new:
        for name in files:
            raw=changes.get(name)
            if raw is None:raw=old.read(name)
            else:files[name]=hashlib.sha256(raw).hexdigest()
            new.writestr(name,raw)
    os.replace(dst,ARCHIVE);dump(MANIFEST,{**metadata,'files':files,'sha256':digest(ARCHIVE),'physicalManifest':digest(manifest)})
    public.cache_clear()
    for lv in range(1,21):assert from_archive(lv)['harm']==values[lv]
    threshold_table([(int(r['等级']),r['场景']) for r in read(HERE/'parity-peer-data-coverage.csv')])
    print(len(changes)-1,'changed level DPR slices;',digest(ARCHIVE),flush=True)
