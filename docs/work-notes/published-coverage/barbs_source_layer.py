"""Run a replacement publication or action layer once, including all previous SCC corrections."""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from barbs_inputs import WORK,packed,save
from barbs_named_engine import build,sha
from barbs_named_jobs import LROOT,execute,jdump
from barbs_named_join import raw_row
from barbs_run import snapshot,execute as pair
from barbs_specialist_fields import eligible
from library import TMP,HERE,write

def roster(file):
    return json.loads(Path(file).read_text('utf8'))

def participants(data,key):
    return {i for win in data['families'][key] for gear in win for ids,w in gear if w>0 for i in ids}

def signature(data,key):
    desc={}
    def term(i):
        if i not in desc:desc[i]=hashlib.sha256(json.dumps(data['profiles'][i],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        return desc[i]
    return [[[[[term(i) for i in ids],w] for ids,w in gear] for gear in win] for win in data['families'][key]]

def resolve(label,meta,group,region,lv,cells,eng,rev):
    src=Path(meta['inputs'][group]).resolve()
    mark=LROOT/'source-layers'/label/'resolved'/group/region/f'L{lv}.json.gz'
    if mark.exists():
        old=packed(mark)
        if old['revision']==rev and old['inputs']==sha(src/f'level-{lv}.json.gz'):return
    real=packed(src/f'level-{lv}.json.gz');parity=packed(TMP/'parity'/group.removeprefix('final-')/f'level-{lv}.json.gz')
    for k in ('Ref','Bard'):
        if signature(real,k)!=signature(parity,k):raise ValueError(('需指定新的比较席',label,k,group,lv))
    checks={}
    for key in cells:
        ids=participants(real,key)
        checks[key]={'profiles':len(ids),'withSCC':sum(eligible(real['profiles'][i]) for i in ids)}
    groupid='layer-'+label+'-'+group.removeprefix('final-')
    t=(lv>=5)+(lv>=11)+(lv>=17);days=range(5*t,5*t+5)
    delta={(rep,key,di,s):('original',True,'joint-'+label) for key,ks in cells.items() if 'day' in ks
           for rep in (0,1) for di in days for s in (0,1)}
    direct=meta.get('direct',{}).get(f'{group}|{region}|{lv}',{})
    source_scope={key for key,check in checks.items() if not check['withSCC'] and
                  not any(eligible(real['profiles'][i]) for i in participants(real,'Bard')) and
                  not any(any(rr.get('name')=='K.O.' for rr in (real['profiles'][i].get('publication') or {}).get('rules',[])) for i in participants(real,key))}
    direct_cells=set()
    if direct:
        for coord in tuple(delta):
            j,k,di,sh=coord
            if k in source_scope and (region!='standard' or di not in (14,18)):
                direct_cells.add(coord);delta.pop(coord)
    rawdays=[{},{}];field={};files={}
    anchor={'days':[{},{}],'fields':{},'weights':{},'subjects':sorted(cells),'anchor':'on','daySeeds':[870251,431887],
            'seeds':[1512201,8804107],'sample':512,'onEngine':eng.name}
    for rep in (0,1):
        if not any(x[0]==rep for x in direct_cells):continue
        path=Path(direct[f'day{rep}']);observed=packed(path);digest=sha(path)
        assert (observed['n'],observed['seed'])==(512,(870251,431887)[rep])
        files[str(path.relative_to(TMP))]=digest
        for row in observed['rows']:
            key,di,s=row['key'],row['day'],row['shell'];code=f'{key}|{di}|{s}'
            if (rep,key,di,s) not in direct_cells:continue
            v=raw_row(row,'original','joint-'+label,eng.name,digest);v['equivalence']='No SCC among these four cards; common condition and storage identical'
            v['observedSCC']=[0]*12;rawdays[rep][code]={'on':v};anchor['days'][rep][code]=[row['policy'],'original',row['means'][:6]]
    if delta:
        for j in (0,1):
            execute(groupid,region,lv,'source-'+label,eng,j,'on',delta,input_root=src)
            directory=LROOT/('source-'+label)/eng.name/groupid/region/f'L{lv}'/f'on-{j}'
            meta_on=roster(directory/'complete.json')
            f=directory/'original'/f'level-{lv}.json.gz';digest=sha(f)
            if digest!=meta_on['files']['original']:raise ValueError(f)
            files[f.relative_to(WORK).as_posix()]=digest
            for row in packed(f)['rows']:
                key,di,s=row['key'],row['day'],row['shell'];code=f'{key}|{di}|{s}'
                if (j,key,di,s) not in delta:continue
                rawdays[j][code]={'on':raw_row(row,'original','joint-'+label,eng.name,digest)}
                anchor['days'][j][code]=[row['policy'],'original',row['means'][:6]]
    keys=[k for k,v in cells.items() if 'field' in v]
    if keys:
        f=LROOT/('source-'+label)/eng.name/groupid/region/'fields'/f'level-{lv}.json.gz';f.parent.mkdir(parents=True,exist_ok=True)
        if direct.get('field0') and all(not checks[k]['withSCC'] for k in keys):f=Path(direct['field0'])
        if not f.is_file():
            cmd=['node',str(eng/'tier-adventure-days/field-trial/roll.mjs'),f'levels={lv}','n=512','screen=48',
                'keys='+'|'.join(keys),'folder='+os.path.relpath(f.parent,src)]
            if region!='standard':cmd.append('setting='+region)
            cp=subprocess.run(cmd,env={**os.environ,'DND5R_TRIAL_CACHE':str(src),'DND5R_BARBS':'on'},capture_output=True,encoding='utf8',errors='replace')
            if cp.returncode:raise ValueError((cmd,cp.stderr[:1600]))
        doc=packed(f);digest=sha(f);files[f.relative_to(TMP).as_posix()]=digest
        assert (doc['n'],doc['screen'],doc['seeds'])==(512,48,[1512201,8804107])
        for k,l,i,c,h,pol,a,b in doc['data']:
            if k not in keys:continue
            code=f'{k}|{i}|{c}|{h}';anchor['fields'][code]=[pol,a,b]
            field[code]={'on':[pol,a,b],'kind':'joint-'+label,'engine':eng.name,'source':digest}
    plan_file=WORK/'policies-on'/groupid/region/f'level-{lv}.json.gz';save(plan_file,anchor)
    pair(groupid,region,lv,512,rev,absolute=False,anchor='on',input_override=src)
    observed=WORK/'batches'/rev/groupid/region/f'level-{lv}-0-512.json.gz'
    data=packed(observed);files[observed.relative_to(WORK).as_posix()]=sha(observed)
    for row in data['days']:
        k,di,s,j,at,up,off=row[:7];code=f'{k}|{di}|{s}';on=rawdays[j][code]['on'];legacy=[v-x/512 for v,x in zip(on['means'][:6],up,strict=True)]
        if 'observedSCC' in on and on['observedSCC']!=row[9]:raise ValueError(('执行入口实投的银光支出不同',label,k,lv,di,s,j,on['observedSCC'],row[9]))
        on['observedSCC']=row[9];on['exposed']=at
        for mode,delta_ in [('off',off),('legacy',[0.]*6)]:
            rawdays[j][code][mode]={'means':[a+b/512 for a,b in zip(legacy,delta_,strict=True)],'policy':on['policy'],'nova':'original','kind':'joint-'+label}
    for row in data['fields']:
        k,i,c,h,j,at,up,off=row[:8];code=f'{k}|{i}|{c}|{h}';on=field[code]['on'];base=on[j+1]-up/512
        if not checks[k]['withSCC'] and (up or off or at):raise ValueError(('无来源的岗位出现银光差',lv,code))
        for mode,q in [('legacy',base),('off',base+off/512)]:
            field[code].setdefault(mode,[on[0],None,None])[j+1]=q
        field[code].setdefault('observedSCC',[None,None])[j]=row[10];field[code].setdefault('exposed',[0,0])[j]=at
    result={'group':group,'region':region,'level':lv,'revision':rev,'engine':eng.name,'inputs':sha(src/f'level-{lv}.json.gz'),
            'access':checks,'days':rawdays,'fields':field,'files':files}
    save(mark,result)

def run(label,file,workers):
    meta=roster(file);engine=Path(meta['engine']).resolve();h=sha(engine.parent/'engine.json')
    if h!=meta['source']:raise ValueError(('来源动作引擎不同',label,h))
    manifest=roster(engine.parent/'engine.json');declared=manifest.get('files',manifest)
    for f,digest in declared.items():
        p=(engine/f).resolve()
        if not p.is_relative_to(engine) or sha(p)!=digest:raise ValueError(('动作引擎签名不匹配',p))
    eng=build(engine);rev=snapshot(eng)
    sets=defaultdict(lambda:defaultdict(set))
    for g,r,l,key,kind in meta['rows']:
        for k in ('day','field') if kind=='both' else (kind,):sets[g,r,l][key].add(k)
    spec={'jobs':sorted([list(x) for x in sets]),'engine':eng.name,'source':h,'pair':rev,'label':label,'supersedes':meta.get('supersedes',[])}
    registration=LROOT/'source-layers'/label/'registration.json';jdump(registration,spec)
    def go(task):
        g,r,lv=task;resolve(label,meta,g,r,lv,sets[task],eng,rev)
        print(label,g,r,lv,flush=True)
    from concurrent.futures import wait,FIRST_COMPLETED
    todo=sorted(sets,key=lambda v:(v[2],v[1]!='standard',v[0]));busy={}
    with ThreadPoolExecutor(workers) as pool:
        while todo or busy:
            for coord in list(todo):
                if len(busy)>=workers:break
                g,r,l=coord;direct=meta.get('direct',{}).get(f'{g}|{r}|{l}',{})
                if direct and not all(Path(f).is_file() for f in direct.values()):continue
                todo.remove(coord);busy[pool.submit(go,coord)]=coord
            if busy:
                finished,_=wait(busy,timeout=30,return_when=FIRST_COMPLETED)
                for future in finished:busy.pop(future);future.result()
            elif todo:time.sleep(30)
    jdump(registration.parent/'complete.json',spec|{'registration':sha(registration)})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--label',required=True);p.add_argument('--plan',required=True,type=Path)
    p.add_argument('--workers',default=2,type=int);a=p.parse_args();run(a.label,a.plan,a.workers)
