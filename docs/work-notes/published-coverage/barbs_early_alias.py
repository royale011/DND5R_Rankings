"""Use one actual, paid, legally inherited official first seat for each independently verified early subclass alias."""
from collections import defaultdict
import argparse,json,math,os,subprocess,time
from pathlib import Path
from barbs_inputs import WORK,packed,save
from barbs_named_jobs import jdump
from barbs_named_engine import BASIC,build,sha
from barbs_guard_engine import guarded
from barbs_run import execute,snapshot
from library import TMP
ROOT=WORK/'early-inheritance'
ORIGINAL=WORK/'inputs-annotated/official'

def physical(group,region,lv,classes):
    model=guarded(build(BASIC));rev=snapshot(model);world=TMP/'parity'/group.removeprefix('final-')/'world.json.gz'
    wid=sha(world);base=ROOT/'inputs'/wid;output=ROOT/'outputs'/wid/region/f'L{lv}'
    full=packed(ORIGINAL/f'level-{lv}.json.gz');rates=packed(WORK/'policies/official/standard'/f'level-{lv}.json.gz')['weights']
    include=sorted(set(classes)|{'Ref','Bard'}|{c+'@paid-drops' for c in classes if rates.get(c)})
    keycode=__import__('hashlib').sha256('|'.join(include).encode()).hexdigest()[:12]
    base=base/keycode;output=output/model.name/keycode;raw={'families':{},'profiles':[],'gearWeights':full['gearWeights']};ids={}
    def index(i):
        if i not in ids:ids[i]=len(raw['profiles']);raw['profiles'].append(full['profiles'][i])
        return ids[i]
    for k in include:raw['families'][k]=[[[[[index(i) for i in choices],w] for choices,w in gear] for gear in win] for win in full['families'][k]]
    save(base/f'level-{lv}.json.gz',raw);f=base/'world.json.gz'
    if not f.exists():f.write_bytes(world.read_bytes())
    plans={'subjects':include,'weights':{},'anchor':'on','days':[{},{}],'fields':{},'daySeeds':[870251,431887],'seeds':[1512201,8804107],'sample':512}
    days=[{},{}];fields={};sources={};tag='early-inherit-'+wid[:8]+'-'+keycode
    for kind in ('day0','day1','field'):
        dest=output/kind/f'level-{lv}.json.gz';dest.parent.mkdir(parents=True,exist_ok=True)
        cmd=['node',str(model/('tier-adventure-days/field-trial/roll.mjs' if kind=='field' else 'tier-adventure-days/trial/roll.mjs')),
             f'levels={lv}','keys='+'|'.join(include),'n=512','screen=48']
        if kind=='field':cmd.append('folder='+os.path.relpath(dest.parent,base))
        else:
            j=int(kind[-1]);cmd+=['days=0,1,2,3,4',f'seed={(870251,431887)[j]}',f'train={(290117,913991)[j]}','run='+str(dest.parent)]
        if region!='standard':cmd.append('setting='+region)
        if not dest.is_file():
            result=subprocess.run(cmd,env={**os.environ,'DND5R_TRIAL_CACHE':str(base),'DND5R_BARBS':'on'},capture_output=True,encoding='utf8',errors='replace')
            if result.returncode:raise ValueError((kind,region,lv,result.stderr[:1400]))
        rows=packed(dest);sig=sha(dest);sources[kind]=sig
        if kind=='field':
            for k,_,i,c,h,pol,x,y in rows['data']:
                code=f'{k}|{i}|{c}|{h}';plans['fields'][code]=[pol,x,y];fields[code]={'on':[pol,x,y],'kind':'identical-early-base','source':sig,'engine':model.name}
        else:
            for q in rows['rows']:
                k=q['key'];code=f"{k}|{q['day']}|{q['shell']}";plans['days'][j][code]=[q['policy'],'original',q['means'][:6]]
                days[j][code]={'on':{name:q[name] for name in ('policy','means','gain','se','blocks','draws','observedSCC')}|{'kind':'identical-early-base','source':sig,'engine':model.name,'nova':'original'}}
    save(WORK/'policies-on'/tag/region/f'level-{lv}.json.gz',plans)
    execute(tag,region,lv,512,rev,absolute=False,anchor='on',input_override=base)
    f=WORK/'batches'/rev/tag/region/f'level-{lv}-0-512.json.gz';obs=packed(f);sources['pair']=sha(f)
    for row in obs['days']:
        k,di,s,j,ex,up,off=row[:7];code=f'{k}|{di}|{s}';on=days[j][code]['on'];on['exposed']=ex
        if on['observedSCC']!=row[9]:raise ValueError(('首席正常入口与配对消耗不一致',k,lv,di,s,j))
        a=[x-y/512 for x,y in zip(on['means'][:6],up,strict=True)]
        for mode,delta in [('legacy',[0.]*6),('off',off)]:
            days[j][code][mode]={'means':[x+y/512 for x,y in zip(a,delta,strict=True)],'policy':on['policy'],'kind':'identical-early-base','nova':'original'}
    for row in obs['fields']:
        k,i,c,h,j,ex,up,off=row[:8];code=f'{k}|{i}|{c}|{h}';v=fields[code];on=v['on'];ptr=on[j+1]-up/512
        for mode,x in [('legacy',ptr),('off',ptr+off/512)]:v.setdefault(mode,[on[0],None,None])[j+1]=x
        v.setdefault('exposed',[0,0])[j]=ex;v.setdefault('observedSCC',[None,None])[j]=row[10]
    for cls in classes:
        weight=rates.get(cls,0);end=ROOT/'final'/wid/region/f'L{lv}'/(cls+'.json.gz');d=[{},{}];field={}
        def blend(a,b):return [(1-weight)*x+weight*y for x,y in zip(a,b,strict=True)]
        for j,period in enumerate(days):
            for key,v in period.items():
                who,di,s=key.rsplit('|',2)
                if who!=cls:continue
                out={m:dict(x) for m,x in v.items()}
                if weight:
                    alt=period[f'{cls}@paid-drops|{di}|{s}']
                    for m,old in out.items():
                        old['means']=blend(old['means'],alt[m]['means']);old['paidPolicy']=alt[m]['policy'];old['paidShare']=weight
                    on=out['on'];on['draws']=blend(on['draws'],alt['on']['draws']);on['observedSCC']=blend(on['observedSCC'],alt['on']['observedSCC']);on['exposed']=(1-weight)*on['exposed']+weight*alt['on']['exposed']
                    ref=period[f'Ref|{di}|{s}']['on'];g=[a-b for a,b in zip(on['draws'],ref['draws'],strict=True)];gm=on['means'][0]-ref['means'][0]
                    on['gain']=gm;on['se']=math.sqrt(max(0,sum(v*v for v in g)/512-gm*gm)/511);on['blocks']=[sum(g[i::8])/64 for i in range(8)]
                d[j][f'{di}|{s}']=out
        for key,v in fields.items():
            who,i,c,h=key.rsplit('|',3)
            if who!=cls:continue
            out=dict(v)
            if weight:
                alt=fields[f'{cls}@paid-drops|{i}|{c}|{h}']
                for m in ('on','off','legacy'):out[m]=[v[m][0],*blend(v[m][1:],alt[m][1:])]
                out['observedSCC']=[blend(x,y) for x,y in zip(v['observedSCC'],alt['observedSCC'],strict=True)];out['exposed']=blend(v['exposed'],alt['exposed'])
                out['paidShare']=weight
            field[f'{i}|{c}|{h}']=out
        save(end,{'group':group,'source':cls,'lv':lv,'region':region,'world':wid,'engine':model.name,'inputs':sha(ORIGINAL/f'level-{lv}.json.gz'),
                  'paidShare':weight,'fixedBard':'official normal, including paid scout spell selection; no Drops alternative','sources':sources,'days':d,'fields':field})
    return wid

def run(manifest=None):
    if manifest is None:
        todo={('final-production','standard',1):{'Sorcerer'},('final-production','standard',2):{'Sorcerer','Wizard'}}
    else:
        m=json.loads(Path(manifest).read_text('utf8'));todo=defaultdict(set)
        for g,region,lv,alias,cls in m['rows']:todo[g,region,lv].add(cls)
    resolved={}
    for (g,r,l),cls in sorted(todo.items(),key=lambda t:(t[0][1]!='standard',t[0][2])):
        w=sha(TMP/'parity'/g.removeprefix('final-')/'world.json.gz')
        missing={c for c in cls if not (ROOT/'final'/w/r/f'L{l}'/(c+'.json.gz')).is_file() or packed(ROOT/'final'/w/r/f'L{l}'/(c+'.json.gz'))['engine']!=guarded(build(BASIC)).name}
        if missing:physical(g,r,l,missing)
        resolved[f'{g}|{r}|{l}']=w;print(g,r,l,sorted(cls),flush=True)
    if manifest:
        jdump(ROOT/'mapping.json',{'rows':m['rows'],'worlds':resolved,'source':sha(Path(manifest)),'evidence':m.get('evidence'),'engine':guarded(build(BASIC)).name})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path);a=p.parse_args();run(a.manifest)
