"""Publish one coordinate-complete set of corrected on observations with all overlapping actions active."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_STORED
from contextlib import ExitStack
import argparse,csv,gzip,hashlib,io,json,math,os,tempfile,time
from barbs_named_engine import BASIC,build,sha
from barbs_named_jobs import SPEC,AMB,LROOT,jdump,study
from barbs_inputs import WORK,packed,save
from barbs_named_results import ROOT,stage_versions
from barbs_results import _load
from barbs_projection import writer
from library import HERE,TMP,write_bytes

MODES=('on','off','legacy')
SPECP=TMP/'specialist-actions'
AMBP=TMP/'ambuscade-turn'
def registered():
    result={'common':build(BASIC),'specialist':build(SPECP/'engine')}
    return result

def source_layers():
    return json.loads((LROOT/'source-layers/expected.json').read_text('utf8'))['sources']

def normal_assets(tag):
    jobs=json.loads((WORK/(('official' if tag=='official' else 'published')+'-confirmation-plan.json')).read_text('utf8'))['jobs']
    if tag=='published':jobs.extend([['final-selective','standard',lv,512] for lv in range(1,21)])
    return jobs

def ready(path,wait):
    if not wait:return path.is_file()
    while not path.is_file():time.sleep(45)
    return True

def central(g,r,l):
    from barbs_results import confirm_label
    original,raw=_load(g,r,l,confirm_label(g))
    stage=[{} for _ in range(2)]
    for row in raw['days']:
        who,di,s,j,at,up,off=row[:7];code=f'{who}|{di}|{s}';anchor=original['days'][j][code]
        if raw.get('anchor')=='on' and not raw.get('absolute'):absolute=anchor[2]
        elif len(row)>10 and row[10] is not None:absolute=[(a+b)/raw['n'] for a,b in zip(row[10],up,strict=True)]
        else:raise ValueError(('正常开术基线无绝对值',g,r,l,code))
        stage[j][code]=(row[11][1] if len(row)>11 else anchor[0],absolute)
    fields={k:(q[0],q[1],q[2]) for k,q in original['fields'].items()}
    if g=='official':
        fields={}
        for row in raw['fields']:
            who,i,c,h,j,at,up=row[:7];key=f'{who}|{i}|{c}|{h}'
            n=raw['n'];pol=row[12][1]
            fields.setdefault(key,[pol,None,None])[j+1]=(row[11]+up)/n
    return stage,fields

def raw_row(row,nova,kind,engine,hash_):
    if len(row['means'])!=13 or len(row['blocks'])!=8:raise ValueError(('正常13项或SE分块缺失',row['key']))
    return {k:row[k] for k in ('policy','means','gain','se','blocks','draws','observedSCC') if k in row}|{
        'nova':nova,'kind':kind,'engine':engine,'source':hash_}

def run_level(g,r,lv,engines,wait):
    days=[{},{}];fields={};src={}
    for b,e in engines.items():
        if b=='specialist' and g!='final-production' or g=='final-selective':continue
        needed=study([],g,r,lv,b)
        if not needed:continue
        base=LROOT/b/e.name/g/r/f'L{lv}'
        for j in (0,1):
            for m in MODES:
                f=base/f'{m}-{j}'/'complete.json'
                # The final publication rows already replay the selected new policy for both switches.
                # Earlier counterfactuals need not finish when they are superseded by that exact observation.
                if g!='official' and m!='on' and not f.is_file():continue
                if not ready(f,wait):return None
                w=json.loads(f.read_text('utf8'))
                if (w['engine'],w['mode'],w['rep'])!=(e.name,m,j):raise ValueError(f)
                cells={f"{row['key']}|{row['day']}|{row['shell']}":row for row in w['index']}
                for nova,h in w['files'].items():
                    p=f.parent/nova/f'level-{lv}.json.gz'
                    if sha(p)!=h:raise ValueError(('掷骰文件与签名不同',p))
                    src[str(p.relative_to(WORK))]=h
                    for q in packed(p)['rows']:
                        coord=f"{q['key']}|{q['day']}|{q['shell']}";c=cells.get(coord)
                        if c is None or c['nova']!=nova:continue
                        owner=days[j].setdefault(coord,{})
                        if m in owner:raise ValueError(('修正来源意外交叠',g,r,lv,m,coord))
                        owner[m]=raw_row(q,nova,c['kind'],e.name,h)
        if b=='specialist':
            dep=LROOT/'specialist-fields'/r/f'level-{lv}.json.gz'
            if not ready(dep,wait):return None
            data=packed(dep)
            for q in data['rows']:
                k,l,i,c,h,pol,a,bb=q[:8];code=f'{k}|{i}|{c}|{h}'
                fields[code]={m:[pol,a,bb] for m in MODES}|{'kind':'joint-specialist','engine':data['engine'],'source':data['source']}
    if g=='official':
        strict=WORK/'official-reaction-guard/all'/f'L{lv}'/'guard.json.gz';proof=strict.parent/'receipt.json'
        if not ready(proof,wait):return None
        if sha(strict)!=json.loads(proof.read_text('utf8'))['sha256']:raise ValueError(('正式反应窗口签名不符',lv))
        result_strict=packed(strict)
        for j,period in enumerate(result_strict['days']):
            for code,variants in period.items():days[j].setdefault(code,{}).update(variants)
        src[str(strict.relative_to(WORK))]=sha(strict)
    if g=='final-selective' and lv>=11:
        from barbs_fixed_service import FIXROOT
        f=FIXROOT/'selective-old'/r/f'L{lv}.json.gz'
        if not ready(f,wait):return None
        data=packed(f);digest=sha(f)
        for j in (0,1):
            for code,q in data['days'][j].items():
                v=raw_row(q,'original','full-day',engines['common'].name,digest)
                days[j][code]={m:{**v,'means':v['means'] if m=='on' else v['means'][:6]} for m in MODES}
        src[str(f.relative_to(WORK))]=digest
    if g in ('final-production','final-shelves') and r=='standard' and lv<=5:
        aplan,raw=_load('ambuscade','standard',lv,'ambuscade-confirmation')
        root=AMBP/'measured/on/standard'
        present=set(packed(WORK/'policies'/g/r/f'level-{lv}.json.gz')['subjects'])&AMB
        for j in (0,1):
            f=root/f'day{j}'/f'level-{lv}.json.gz';digest=sha(f);src[str(f.relative_to(TMP))]=digest
            on={f"{r['key']}|{r['day']}|{r['shell']}":r for r in packed(f)['rows'] if r['key'] in present}
            for row in raw['days']:
                k,di,s,rep,at,up,off=row[:7];code=f'{k}|{di}|{s}'
                if j!=rep or k not in present:continue
                q=on[code];v=raw_row(q,'original','joint-ambuscade','8026506d93c2d6231ec6deced6dcd3cfad4866d80b6d422651ef85761cbf6827',digest)
                v['observedSCC']=row[9];rec={'on':v}
                n=raw['n'];base=[a-b/n for a,b in zip(q['means'][:6],up,strict=True)]
                for m,pos,ds in [('off',2,off),('legacy',0,[0.]*6)]:
                    rec[m]={'means':[a+b/n for a,b in zip(base,ds,strict=True)],'policy':row[11][pos] if len(row)>11 else q['policy'],'nova':'original','kind':'joint-ambuscade'}
                if code in days[j]:raise ValueError(('先制与后加规则需联合实测',k,lv))
                days[j][code]=rec
        f=root/'field0'/f'level-{lv}.json.gz';sig=sha(f);src[str(f.relative_to(TMP))]=sig
        for q in packed(f)['data']:
            k,l,i,c,h,pol,a,bb=q[:8]
            if k in present:fields[f'{k}|{i}|{c}|{h}']={m:[pol,a,bb] for m in MODES}|{'kind':'joint-ambuscade','source':sig}
    result={'group':g,'region':r,'level':lv,'days':days,'fields':fields,'files':src,'dependencies':stage_versions(g,r,lv)}
    if g=='official':result['strictScreen']=result_strict['reports'];result['strictChecked']=result_strict['count']
    if g!='official':
        seen={}
        for label in source_layers():
            base=LROOT/'source-layers'/label;registration=base/'registration.json'
            if not ready(registration,wait):return None
            meta=json.loads(registration.read_text('utf8'))
            if [g,r,lv] not in meta['jobs']:continue
            source=base/'resolved'/g/r/f'L{lv}.json.gz'
            if not ready(source,wait):return None
            w=packed(source)
            if w['revision']!=meta['pair']:raise ValueError(('人物对照与指定联合引擎不同',label,g,r,lv))
            for rep in (0,1):
                for k,v in w['days'][rep].items():
                    loc=(rep,k)
                    if loc in seen and seen[loc] not in meta.get('supersedes',[]):raise ValueError(('新出版层互相交叠，需同次实测',g,r,lv,loc,seen[loc],label))
                    seen[loc]=label;days[rep][k]=v
            for k,v in w['fields'].items():
                loc=('field',k)
                if loc in seen and seen[loc] not in meta.get('supersedes',[]):raise ValueError(('岗位需要同次实测',g,r,lv,k))
                seen[loc]=label;fields[k]=v
            src.update(w['files'])
    if g!='official':
        from barbs_fixed_integrate import attach,apply_early
        if not attach(g,r,lv,result,wait) or not apply_early(g,r,lv,result,wait):return None
        # On an unchanged mixed formation with no possible SCC source the two
        # switches have identical cards, policy, resources and random tape.
        from barbs_named_jobs import get_cards
        armed=set(get_cards(g,lv)['sccKeys'])
        for visit in days:
            for code,v in visit.items():
                actor,di,sh=code.rsplit('|',2)
                if 'on' not in v or all(m in v for m in MODES):continue
                if sh!='0' or actor in armed or 'Ref' in armed:raise ValueError(('缺少实际可施放席位的付费开关重放',g,r,lv,code))
                for mode in ('off','legacy'):
                    if mode not in v:v[mode]={**v['on'],'means':v['on']['means'][:6],'equivalence':'四名实际角色均无银光施放入口，锁同一开术策略'}
    for rep in days:
        for code,variants in rep.items():
            for m,v in variants.items():
                if len(v['means'])<6 or any(not math.isfinite(x) or x< -2e-10 or x>1+2e-10 for x in v['means'][:6]):
                    raise ValueError(('联合结果越界',g,r,lv,code,m,v['means'][:6]))
                if m=='on' and (len(v['means'])!=13 or v['se']<0):raise ValueError(('需13项及配对标准误',g,r,lv,code))
    for code,v in fields.items():
        for m in MODES:
            if m in v and any(x is None or not 0<=x<=1+1e-10 for x in v[m][1:3]):raise ValueError(('岗位完成率越界',g,r,lv,code,m))
    save(ROOT/g/r/f'L{lv}.json.gz',result)
    return result

def publish(tag,wait=True):
    inputs=normal_assets(tag);engines=registered()
    for d in (HERE/'barbs-ambuscade-run.json',WORK/(('official' if tag=='official' else 'published')+'-confirmation-complete.json')):
        if not ready(d,wait):return
    dest=HERE/f'barbs-{tag}-resolved-replay.zip'
    with tempfile.NamedTemporaryFile(dir=HERE,delete=False) as tmp:name=Path(tmp.name)
    total=0;different=0;flat=0
    try:
        with ExitStack() as supplemental,ZipFile(name,'w',compression=ZIP_STORED,allowZip64=True) as z,writer(f'barbs-{tag}-resolved-on.csv.gz',
                ['组','环境','等级','项目','确认','人物','日或岗位','队伍或分支','动作锁','范围','采用策略','原主目标','新主目标','达成净差','六项最大差','策略改变','同场配对SE','引擎','原始文件SHA256']) as put:
            paid=None
            if tag=='published':paid=supplemental.enter_context(writer('barbs-fixed-rear-effects.csv.gz',
                ['输入组','环境','等级','确认','身份','冒险日','队伍','联合动作来源','原策略','新策略','替补原策略','替补新策略','重新确认的候选样本','复用候选样本','卡内有法术入口样本',
                 '原绝对达成','新绝对达成','原席位净增','新席位净增','后援或固定诗人自身绝对差pp','后援或固定诗人自身席位净差pp','确认文件SHA256']))
            early=supplemental.enter_context(writer("barbs-early-inheritance-effects.csv.gz",["输入组","环境","实际等级","低级身份","继承本职","项目","确认","日与队伍","已统一后援的旧值","完整本职首席值","首席修正差pp","本职完整确认SHA"])) if tag=="published" else None
            guardlog=supplemental.enter_context(writer(f'barbs-{tag}-reaction-trigger-audit.csv.gz',
                ['组','环境','等级','身份','日','队伍','确认','模式','检查筛选样本','确认检查','旧新反应可用性不一致的读点或样本','已移除对象付款被排除的读点或样本','真实动作或结果有分歧','当前策略下严格规则对总达成的差率','数值来源']))
            for g,r,lv,n in inputs:
                cached=ROOT/g/r/f'L{lv}.json.gz';ready_receipt=cached.with_suffix('.level-receipt.json')
                witness=json.loads(ready_receipt.read_text('utf8')) if ready_receipt.is_file() else {}
                if cached.is_file() and witness.get('dependencies')==stage_versions(g,r,lv) and witness.get('sha256')==sha(cached):
                    got=packed(cached)
                else:got=run_level(g,r,lv,engines,wait)
                if got is None:return
                if paid:
                    for row in got['fixed_reuse']:paid(row)
                if early:
                    for row in got.get('early_aliases',[]):early(row)
                f=ROOT/g/r/f'L{lv}.json.gz';zi=ZipInfo(f'{g}/{r}/L{lv}.json.gz',date_time=(1980,1,1,0,0,0));z.writestr(zi,f.read_bytes())
                if tag=='official':
                    for part in ('all','base'):
                        tr=WORK/'official-reaction-guard'/part/f'L{lv}'/'probe.json.gz'
                        if tr.is_file():
                            zi=ZipInfo(f'official/strict-rolls/L{lv}/{part}.json.gz',date_time=(1980,1,1,0,0,0));z.writestr(zi,tr.read_bytes())
                    for k,di,sh,j,m,actual,trained,checked,_,turn,dead in got.get('strictScreen',[]):
                        guardlog([g,r,lv,k,di,sh,j,m,trained,checked,turn,dead,int(actual),'','同种子分歧探针，真正改变时独立完整确认'])
                else:
                    for j,records in enumerate(got['days']):
                        for code,combined in records.items():
                            q=combined.get('on',{});turn=q.get('windowFlags',0);dead=q.get('removedFlags',0)
                            if turn or dead or q.get('strictActual'):
                                k,di,sh=code.rsplit('|',2);guardlog([g,r,lv,k,di,sh,j,'on','',n,turn,dead,q.get('strictActual',0),(q.get('strictDelta') or [0])[0],q.get('source','')])
                baselines,field=central(g,r,lv)
                for j,entries in enumerate(got['days']):
                    for c,row in entries.items():
                        if 'on' not in row:continue
                        v=row['on'];k,di,shell=c.rsplit('|',2);oldkey=c.replace('Bard@fixed|','Bard|',1) if c.startswith('Bard@fixed|') else c;pol,b=baselines[j][oldkey]
                        diff=max(abs(x-y) for x,y in zip(v['means'][:6],b,strict=True))
                        total+=1;different+=bool(diff>2e-12 or v['policy']!=pol)
                        put([g,r,lv,'冒险日',j,k,di,shell,'',v['kind'],v['policy'],b[0],v['means'][0],v['means'][0]-b[0],diff,int(v['policy']!=pol),v['se'],v.get('engine',''),v['source']])
                for c,v in got['fields'].items():
                    k,i,b,h=c.rsplit('|',3);old=field[c.replace('Bard@fixed|','Bard|',1) if c.startswith('Bard@fixed|') else c]
                    for j in (0,1):
                        q=v['on'];diff=q[j+1]-old[j+1];flat+=1;different+=bool(abs(diff)>2e-12 or old[0]!=q[0])
                        put([g,r,lv,'岗位',j,k,i,b,h,v['kind'],q[0],old[j+1],q[j+1],diff,abs(diff),int(old[0]!=q[0]),'',v.get('engine',''),v['source']])
        from official_damage_atomic import replace
        replace(name,dest)
    finally:name.unlink(missing_ok=True)
    manifest={'scope':tag,'jobs':len(inputs),'days':total,'fields':flat,'changed_outcome_or_policy':different,'engines':{k:v.name for k,v in engines.items()},
              'sourceLayers':[] if tag=='official' else source_layers(),'archive':dest.name,'sha256':sha(dest)}
    jdump(HERE/f'barbs-{tag}-resolved-run.json',manifest);print(manifest,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tag',choices=('official','published'));p.add_argument('--available-only',action='store_true')
    args=p.parse_args();publish(args.tag,not args.available_only)
