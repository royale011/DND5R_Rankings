"""The fixed Bard is a tested solo comparator in field gates; the other solo actors have no fourth seat."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import argparse,hashlib,json,os,subprocess
from barbs_fixed_service import FIXROOT,ORIGINAL
from barbs_named_engine import BASIC,build,sha
from barbs_named_jobs import jdump
from barbs_inputs import WORK,packed,save
from barbs_run import snapshot,execute
from library import TMP

def profile_input(source,lv):
    f=source/f'level-{lv}.json.gz'
    if f.exists():return
    whole=packed(ORIGINAL/f.name);keep={};p={'profiles':[],'families':{},'gearWeights':whole['gearWeights']}
    for k in ('Bard','Ref'):
        def member(i):
            if i not in keep:keep[i]=len(p['profiles']);p['profiles'].append(whole['profiles'][i])
            return keep[i]
        p['families'][k]=[[[[[member(i) for i in ids],w] for ids,w in gear] for gear in win] for win in whole['families'][k]]
    save(f,p)

def run(workers):
    engine=build(BASIC);rev=snapshot(engine)
    plan=json.loads((WORK/'published-confirmation-plan.json').read_text('utf8'))
    groups={(g,r,lv) for g,r,lv,_ in plan['jobs']}|{('final-selective','standard',l) for l in range(1,21)}
    worlds={}
    for g,r,l in groups:
        f=TMP/'parity'/g.removeprefix('final-')/'world.json.gz';h=sha(f);worlds[g]=(h,f)
    jobs={}
    for g,r,l in groups:
        h,f=worlds[g];jobs[h,r,l]=f
    sources={}
    for h,world in worlds.values():
        if h in sources:continue
        base=FIXROOT/'field-inputs'/h[:14];base.mkdir(parents=True,exist_ok=True);(base/'world.json.gz').write_bytes(world.read_bytes())
        for lv in range(1,21):profile_input(base,lv)
        sources[h]=base
    jdump(FIXROOT/'field-plan.json',{'worlds':{g:w[0] for g,w in worlds.items()},'scopes':[list(x) for x in sorted(jobs)],'pair':rev,'engine':engine.name})
    def go(task):
        h,region,lv=task;src=sources[h];tag='fixedfield-'+h[:10];path=FIXROOT/'fields'/h/region/f'L{lv}.json.gz'
        if path.is_file():return
        stage=src/'outputs'/region;stage.mkdir(parents=True,exist_ok=True);f=stage/f'level-{lv}.json.gz'
        args=['node',str(engine/'tier-adventure-days/field-trial/roll.mjs'),f'levels={lv}','n=512','screen=48','keys=Bard|Ref','folder='+os.path.relpath(stage,src)]
        if region!='standard':args.append('setting='+region)
        if not f.exists():subprocess.run(args,env={**os.environ,'DND5R_TRIAL_CACHE':str(src),'DND5R_BARBS':'on'},check=True,capture_output=True)
        d=packed(f);assert (d['n'],d['seeds'],d['screen'])==(512,[1512201,8804107],48)
        fields={};policy={}
        for k,l,i,c,lock,pol,a,b in d['data']:
            if k!='Bard':continue
            code=f'Bard|{i}|{c}|{lock}';key=f'Bard@fixed|{i}|{c}|{lock}';policy[code]=[pol,a,b]
            fields[key]={'on':[pol,a,b],'engine':engine.name,'source':sha(f),'kind':'fixed-comparator'}
        plans={'fields':policy,'days':[{},{}],'subjects':['Bard'],'anchor':'on','seeds':d['seeds'],'daySeeds':[870251,431887],'weights':{},'sample':512}
        save(WORK/'policies-on'/tag/region/f'level-{lv}.json.gz',plans)
        execute(tag,region,lv,512,rev,absolute=False,anchor='on',input_override=src)
        obs=WORK/'batches'/rev/tag/region/f'level-{lv}-0-512.json.gz'
        for row in packed(obs)['fields']:
            k,i,c,lock,j,at,up,off=row[:8];key=f'Bard@fixed|{i}|{c}|{lock}';v=fields[key];pol,a,b=v['on']
            base=(a,b)[j]-up/512
            for mode,x in [('legacy',base),('off',base+off/512)]:v.setdefault(mode,[pol,None,None])[j+1]=x
            v.setdefault('exposed',[0,0])[j]=at;v.setdefault('observedSCC',[None,None])[j]=row[10]
        save(path,{'fields':fields,'source':sha(f),'paired':sha(obs),'input':sha(src/f.name),'world':h})
    with ThreadPoolExecutor(workers) as workers_:list(workers_.map(go,sorted(jobs,key=lambda q:(q[1]!='standard',q[2],q[1]))))
    jdump(FIXROOT/'field-complete.json',{'jobs':len(jobs),'worlds':len(sources),'plan':sha(FIXROOT/'field-plan.json')})
    print('固定第四席独立任务',len(jobs))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=2);run(p.parse_args().workers)
