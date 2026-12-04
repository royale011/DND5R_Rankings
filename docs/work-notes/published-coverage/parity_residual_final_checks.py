"""Full seated stats for the three last cross-class adjudications and their matched controls."""
import json,subprocess
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from functools import cache
from parity_residual_final import WORK,FINAL,PARITY,HERE,TMP,CORE,CONTROLS,EX,WARPER,evasion,mobility,origin,digest,readzip,writezip,write,read,dump,getrows

def install():
    import legacy_checks as lc
    import combat,trial
    from mechanics import R,best
    from characters import PublishedCard
    base=tuple(lc.PANEL);oldfast=combat.fast_distance;oldtransfer=combat.transfer
    def fast(c,resource=True):
        done=oldfast(c,resource)
        if not isinstance(c,PublishedCard):return done
        if c.cls=='Expert Sidekick' and c.lv>=2 or c.cls=='Ranger (Revised)' and c.lv>=8:
            return max(done,(2*c.speed,'实际可用的附赠疾走，主动作仍空闲'),key=lambda q:q[0])
        if c.cls=='Gunslinger' and c.lv>=2 and resource:
            return max(done,(c.speed+15,'花一枚 Risk 冲滚15尺并装填'),key=lambda q:q[0])
        if c.cls=='Psion' and c.source.name=='Metamorph' and c.lv>=10 and resource:
            if c.ready and c.mode in ('救援','变形'):
                return max(done,(2*(c.speed+5),'已付灵能骰预置Superior Stride，当前附赠疾走'),key=lambda q:q[0])
            return max(done,(c.speed+5,'本回合附赠启动Mutable Form'),key=lambda q:q[0])
        return done
    def transferring(c,distance,remote=False,liquid=False,group=False):
        older=oldtransfer(c,distance,remote,liquid,group)
        if not isinstance(c,PublishedCard) or c.key!=WARPER or c.lv<3:return older
        # In the split C window the person, their evidence, and visible dry bank
        # are the objective. The caster may stay at the station; no swimming,
        # second Bonus Action, self-target or rival landing point is invented.
        if not remote and liquid and group and distance<=30:
            return best(older,R(F(1),'岸边愿意失败的单一乘员到30尺内可见空落点'))
        return older
    combat.fast_distance=fast;combat.transfer=transferring
    def alive(c):
        result=list(base[0](c))
        if isinstance(c,PublishedCard) and evasion(c.key,c.lv):
            t=c.t-1;hp=(c.hp+3)//4;damage=(12,20,36,54)[t]
            chance=combat.self_save(c,'dex',combat.DC[t],'blast').p
            result[1]=best(result[1],R(chance+(1-chance)*int(damage//2<hp),'本卡印刷Evasion：成功0，失败半伤'))
        return tuple(result)
    def mobile(c):
        result=list(base[5](c))
        if isinstance(c,PublishedCard) and c.key==WARPER and c.lv>=3:
            t=c.t-1;s=c.speed+30;low=(30,45,60,60)[t];far=(45,60,80,100)[t]
            # One free spell and two separately paid dice suffice over the
            # three independent turns; each consumes its own Bonus Action.
            result[3]=best(result[3],R(F(int(s>=low)+int(s>=far),2),'三回合共用每日迷踪步和两枚刷新骰'))
        return tuple(result)
    lc.PANEL=trial.PANEL=tuple(alive if i==0 else mobile if i==5 else x for i,x in enumerate(base))

def one(task):
    import parity_residual_legacy as original
    import parity_residual_probes as previous
    from pathlib import Path
    from parity_probe_cards import install as base_tools
    prior=previous.install
    def together():prior();install()
    previous.install=together
    oldroot=original.WORK
    original.WORK=FINAL
    lv,g,keys=task;src=FINAL/'inputs'/g
    dest=FINAL/g;dest.mkdir(exist_ok=True,parents=True)
    import shutil
    f=f'level-{lv}.json.gz'
    if not (dest/f).exists():shutil.copyfile(src/f,dest/f)
    r=original.worker((lv,g,keys));proof=FINAL/'joined'/g/'legacy'/f'level-{lv}.receipt.json'
    v=json.loads(proof.read_text('utf8'));v['finalControlledRules']=digest(HERE/'parity_residual_final_checks.py')
    dump(proof,v);return r

def legacy(a):
    from parity_residual_legacy import prepare_guard
    import parity_residual_legacy as base
    saved=base.WORK;base.WORK=FINAL;prepare_guard();base.WORK=saved
    base_manifest=json.loads((FINAL/'affected.json').read_text('utf8'));keys=defaultdict(set)
    for r in base_manifest['tasks']:
        if r['kind']!='controlled' or '/final/' not in r['file'] or r['lv'] not in a.levels:continue
        path=r['file'].split('/')[3];keys[r['lv'],path].add(r['key'])
    jobs=[(lv,g,sorted(xx)) for (lv,g),xx in sorted(keys.items())]
    with ProcessPoolExecutor(max_workers=a.jobs,max_tasks_per_child=1) as pool:
        for i,v in enumerate(pool.map(one,jobs),1):
            if i==1 or i%5==0 or i==len(jobs):print(i,len(jobs),v,flush=True)

def check(a):
    r=subprocess.run(['node',str(HERE/'residual_mobility_checks.mjs')],capture_output=True)
    if r.returncode:raise RuntimeError(r.stderr.decode('utf8','replace')[-1400:])
    print(r.stdout.decode('utf8','replace'),flush=True)

def prior_batch(g,lv,kind,keys):
    import os
    from ambuscade_turn import frozen,ENGINE
    from specialist_results import runargs
    f=f'level-{lv}.json.gz';base=PARITY/g/'batches/complete/standard'/kind/f
    if base.exists():
        data=readzip(base);_,ix=getrows(data,kind)
        if keys|CORE <= {a[0] for a in ix}:return base
    root=FINAL/'original'/g;outdir=root/'batches'/kind
    root.mkdir(exist_ok=True,parents=True);outdir.mkdir(exist_ok=True,parents=True)
    import shutil
    world=PARITY/g/'world.json.gz';src=PARITY/g/f
    if not (root/'world.json.gz').exists():shutil.copyfile(world,root/'world.json.gz')
    # The complete card stays byte-identical to production and covers all
    # same-book/linked variants on this grade, including a later independent job.
    if not (root/f).exists():shutil.copyfile(src,root/f)
    stored=outdir/f;receipt=outdir/f'level-{lv}.receipt.json'
    spec=[ENGINE,digest(src),digest(world),sorted(keys),runargs(kind,lv,'standard')]
    if stored.exists() and receipt.exists():
        r=json.loads(receipt.read_text('utf8'))
        if r['spec']==spec and r['result']==digest(stored):return stored
    cmd=['node',str(frozen()/('tier-adventure-days/trial/roll.mjs' if kind.startswith('day') else 'tier-adventure-days/field-trial/roll.mjs')),
        *runargs(kind,lv,'standard'),'keys='+'|'.join(sorted(keys|CORE)),('run=' if kind.startswith('day') else 'folder=')+outdir.relative_to(root).as_posix()]
    p=subprocess.run(cmd,capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(root),'DND5R_BARBS':'on'})
    if p.returncode:raise RuntimeError((lv,g,kind,p.stderr.decode('utf8','replace')[-1600:]))
    dump(receipt,dict(spec=spec,result=digest(stored)));return stored

def join(a):
    from collections import Counter,defaultdict
    from concurrent.futures import ThreadPoolExecutor
    from parity_residual_results import control
    index=json.loads((FINAL/'affected.json').read_text('utf8'));by=defaultdict(set)
    for r in index['tasks']:
        if r['lv'] not in a.levels:continue
        by[r['file'],r['kind'],r['env'],r['lv']].add(r['key'])
    sourceRefs={};allrows=[];diff=[];transitions=[];proof=[]
    for (rel,kind,env,lv),ks in by.items():
        f=TMP/rel;assert f.exists(),f
        raw=readzip(f);sha0=digest(f);receipt=f.with_name(f'level-{lv}.receipt.json')
        if receipt.exists():
            val=json.loads(receipt.read_text('utf8'))
            if isinstance(val,list):
                spec,rs=val;assert rs==sha0
                val=dict(spec=spec,result=rs,sourceDigest=spec[0] if spec else None);dump(receipt,val)
            else:assert val.get('result',val.get('sha256'))==sha0,(f,val)
        else:raise ValueError(('missing actual source receipt',f))
        if kind=='regionalWindows':
            assert raw['n']==128 and raw['regions'][env].keys()>=ks|CORE
        elif kind=='controlled':
            assert set(raw)>=ks|CORE and all(set(raw[k])=={'panel','alarm','civil','joint','ward'} and len(raw[k]['panel'])==11 and
                all(len(z)==4 for z in raw[k]['panel']) and len(raw[k]['alarm'])==24 and len(raw[k]['civil'])==6 and
                len(raw[k]['joint'])==12 and len(raw[k]['ward'])==16 for k in ks|CORE)
        else:
            _,ix=getrows(raw,kind);assert {q[0] for q in ix}>=ks|CORE
        proof.append((index['engine'],lv,kind,env,rel,sha0,digest(receipt),len(ks)))
    jobs=[]
    for lv,zs in json.loads((FINAL/'plan.json').read_text('utf8')).items():
        if int(lv) in a.levels:
            for z in zs:jobs.append((int(lv),z['group'],z['kind'],set(z['keys'])))
    def observe(z):
        lv,g,kind,keys=z;f=f'level-{lv}.json.gz';target=FINAL/'joined'/g/'batches/full/standard'/kind/f
        path=prior_batch(g,lv,kind,keys);_,before=getrows(readzip(path),kind);_,now=getrows(readzip(target),kind)
        assert all(k in before and before[k]==v for k,v in now.items() if k[0] in CORE),(lv,g,kind,'fixed seat')
        earlier=WORK/'joined'/g/'batches/full/standard'/kind/f;middle=getrows(readzip(earlier),kind)[1] if earlier.exists() else {}
        fixed=sum(k[0] in CORE for k in now)
        scores={who:[0,0,0] for who in keys}
        for k,v in now.items():
            if k[0] in CORE:continue
            b=before[k];bridge=middle.get(k,b);s=scores[k[0]];s[0]+=1;s[1]+=int(v!=b);s[2]+=int(v!=bridge)
        out=[(g,lv,kind,k,*v) for k,v in scores.items()]
        return (g,lv,kind,fixed,str(path.relative_to(TMP)),digest(path),str(target.relative_to(TMP)),digest(target)),out
    # Prime original files once before parallel READ-only use.
    import shutil
    for lv,g in sorted({(lv,g) for lv,g,_,_ in jobs}):
        f=f'level-{lv}.json.gz';root=FINAL/'original'/g;root.mkdir(exist_ok=True,parents=True)
        for name in ('world.json.gz',f):
            if not (root/name).exists():shutil.copyfile(PARITY/g/name,root/name)
    with ThreadPoolExecutor(a.jobs) as pool:
        for item,records in pool.map(observe,jobs):allrows.append(item);diff+=records
    # The newest signed production panel may still be absent separately from
    # its legacy-in. Ref/Bard and every other normal class are independently
    # remeasured in these same exact full legacy jobs, so match a real peer job.
    for (rel,kind,env,lv),keys in by.items():
        if kind!='controlled':continue
        f=f'level-{lv}.json.gz';path=TMP/rel;new=readzip(path)
        name=rel.split('/')[3] if '/final/' in rel else rel.split('/')[2]
        candidates=[WORK/'frozen-control-replay/legacy'/f,TMP/'parity-joint-controls/production/legacy'/f,PARITY/'production/legacy'/f]
        signed=next((p for p in candidates if p.exists() and CORE<=set(readzip(p))),None)
        if not signed:
            alt=WORK/'joined'/'production/legacy'/f
            if alt.exists() and alt.resolve()!=path.resolve():signed=alt
            else:
                previous=TMP/'final-production/legacy'/f
                if previous.exists() and CORE<=set(readzip(previous)):signed=previous
        assert signed and signed.exists(),(lv,name,'missing official independent control')
        baseline=readzip(signed)
        for k in CORE:assert baseline[k]==new[k],(kind,lv,name,k,signed)
        for k in keys:
            if k in baseline:transitions.append((name,lv,k,*(sum(1 for a,b in zip(new[k][field],baseline[k][field]) if a!=b) for field in ('panel','ward','alarm','civil','joint'))))
    write('parity-residual-final-receipts.csv',['统一版本','等级','试验','环境','实际文件','原始结果SHA256','收据SHA256','应用身份数'],proof)
    write('parity-residual-final-comparators.csv',['组','等级','批次','原样固定参照行','原始对照路径','原SHA256','新路径','新SHA256'],allrows)
    write('parity-residual-final-deltas.csv.gz',['组','等级','批次','身份','本次实测原始行','较原冻结改变','较上一层改变'],diff)
    compared=legacy_diff(a)
    print(len(proof),'actual adopted files;',sum(r[3] for r in allrows),'untouched comparator rows;',compared,'archived controlled subjects compared',flush=True)

def legacy_diff(a):
    """The fresh peer-only replay validates anchors. Compare the actual subjects
    separately to their previous paid data, retaining the exact comparator path."""
    index=json.loads((FINAL/'affected.json').read_text('utf8'));rows=[]
    for lv in a.levels:
        f=f'level-{lv}.json.gz';sources={}
        requested=[r for r in index['tasks'] if r['lv']==lv and r['kind']=='controlled']
        for q in requested:
            group=q['group'];dst=TMP/q['file'];key=q['key']
            if dst not in sources:sources[dst]=readzip(dst)
            new=sources[dst][key];previous=None;oldname=key
            options=([PARITY/'selective/legacy'/f,TMP/'valda-selective/joined/selective/legacy'/f] if group=='selective' else [])+[
                TMP/'parity-joint-controls'/group/'legacy'/f,PARITY/group/'legacy'/f,TMP/('final-'+group)/'legacy'/f]
            if group=='selective' and key=='Gunslinger/Spellslinger/ValdaGunslinger':
                # parity_selective.prepare copies this very native paid family,
                # then clones and renames only the one-spell exchange.
                options.extend((TMP/'parity-joint-controls/production/legacy'/f,PARITY/'production/legacy'/f,
                                TMP/'final-production/legacy'/f))
            for p in options:
                if not p.exists():continue
                if p not in sources:sources[p]=readzip(p)
                guess=next((n for n in (key,key.replace(' [关联出版物·仅换燃烧之手]',' [关联出版物]')) if n in sources[p]),None)
                if guess:previous=p;oldname=guess;break
            if previous:
                old=sources[previous][oldname];diff=[sum(x!=y for x,y in zip(new[k],old[k])) for k in ('panel','ward','alarm','civil','joint')]
            else:diff=['']*5
            rows.append((group,lv,key,*diff,previous.relative_to(TMP).as_posix() if previous else '',oldname if previous else ''))
    write('parity-residual-final-legacy-differences.csv.gz',['组','等级','身份','变化分项数','变化守闸数','变化警报数','变化民事数','变化联合作业数','原始人物数据源','原卡身份'],rows)
    print(len(rows),'individual complete-subject receipts;',sum(bool(r[-2]) for r in rows),'with a previous paid source',flush=True)
    return len(rows)
