"""Reconfirm named rolls with the same fixed cards, training seeds and 13 original day metrics."""
from pathlib import Path
import argparse, csv, gzip, json, os, subprocess, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from barbs_named_engine import BASIC,build,sha
from barbs_inputs import WORK,packed,save
from library import TMP,write_bytes

SPEC={'Tamer/Splicer/HelianasGuidetoMonsterHunting':7,'Apothecary/Pathogenist/GuideDrakkenheim':15}
AMB={'base:Ranger (Ambuscade)/UARanger',*['Ranger (Ambuscade)/'+x+'/UARanger' for x in ('Guardian','Seeker','Stalker')]}
NAMED=("Light 'Em Up",'Ride the Rails','Technovirus','Grave Strike','Psychic Feedback','Tactical Insight','K.O.')
LROOT=WORK/'named-runs'

def jdump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    write_bytes(path,json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())

def folder(g):return WORK/'inputs-annotated/official' if g=='official' else TMP/'parity'/g.removeprefix('final-')

def marks(p):
    pub=p.get('publication') or {};ch=pub.get('chassis') or {};pr=pub.get('parity') or {};rules=pub.get('rules') or []
    names={r.get('name') for r in rules}
    flags=set(names.intersection(NAMED))
    if pub.get('form')=='Oath of Hexes' and 'Channel Divinity' in names:flags.add('Oath of Hexes')
    if (pr.get('hound') or ch.get('pet') or any(r.get('name')=="Companion's Bond" and r.get('actor')=='independentInitiativeCompanion' for r in rules)):flags.add('companion')
    if 'Psychic Assault' in (ch.get('disciplines') or []) and ch.get('psiLimit',0)>=6:flags.add('Psychic Assault')
    if pr.get('family')=='kindred':flags.add('Kindred')
    if (p.get('short') in ('Lycan','Order of the Lycan') or pub.get('form')=='Order of the Lycan'):flags.add('Lycan')
    return flags

def digest_cards(g,lv):
    f=folder(g)/f'level-{lv}.json.gz';d=packed(f);sigs=[marks(p) for p in d['profiles']]
    def holds(p):
        pub=p.get('publication') or {};gear=pub.get('equipment') or {};ch=pub.get('chassis') or {}
        return (any('Silvery Barbs' in (p.get(k) or []) for k in ('known','free','mastery','arcanum','shortBook','longBook','flex','ritual')) or
                'sccEnspelledStaff' in (p.get('gear') or []) or 'Silvery Barbs' in (gear.get('spell') or []) or
                any(v['name']=='Silvery Barbs' for v in ch.get('originalSpells') or []))
    armed=[holds(p) for p in d['profiles']];scc=set();clock=set()
    timed=[p.get('cls')=='Magus' or any('Foresight' in (p.get(n) or []) for n in ('known','free','arcanum','mastery','shortBook','longBook','flex')) for p in d['profiles']]
    flags={}
    for k,family in d['families'].items():
        selected={j for win in family for gear in win for ids,w in gear if w>0 for j in ids}
        got=set().union(*(sigs[i] for i in selected))
        if got:flags[k]=sorted(got)
        if any(armed[i] for i in selected):scc.add(k)
        if any(timed[i] for i in selected):clock.add(k)
    return {'src':sha(f),'flags':flags,'keys':list(d['families']),'sccKeys':sorted(scc),'clockKeys':sorted(clock)}

def get_cards(g,lv):
    f=LROOT/'cards'/g/f'level-{lv}.json'
    if f.is_file():
        data=json.loads(f.read_text('utf8'))
        if 'clockKeys' in data:return data
    d=digest_cards(g,lv);jdump(f,d);return d

def study(jobs,g,region,lv,branch):
    card=get_cards(g,lv);plans=packed(WORK/'policies'/g/region/f'level-{lv}.json.gz')
    flags=card['flags']; keys=set(plans['subjects'])
    spec={k for k,minlv in SPEC.items() if k in keys and lv>=minlv}
    if branch=='specialist':hot=spec
    else:hot={k for k in keys if k in flags}-spec
    if hot&AMB:raise ValueError(('ambuscade needs combined engine',hot&AMB))
    delta={};broad=region=='standard' and lv>=11
    which=(14,) if lv<=16 else (15,18)
    for rep in (0,1):
        for code,record in plans['days'][rep].items():
            k,di,shell=code.rsplit('|',2);di=int(di);shell=int(shell)
            if k not in keys:continue
            if branch=='specialist':
                if k not in hot:continue
            elif not(k in hot or broad and di in which and k not in spec):continue
            fixed='K.O.' in flags.get(k,[]) or broad and (di==18 or di==14 and (k in card['clockKeys'] or 'Bard' in card['clockKeys'])) or branch=='specialist'
            if branch=='common' and g!='official' and not fixed and k not in card['sccKeys'] and 'Bard' not in card['sccKeys']:continue
            reason='joint-specialist' if branch=='specialist' else 'full-day' if broad and di in which else 'class-only'
            delta[rep,k,di,shell]=(record[1] if g=='official' else 'original',fixed,reason)
    if not delta:return []
    return delta

def write_atomic(p,obj):jdump(p,obj)

def baseline_field(g,region,lv):
    return TMP/'parity'/g.removeprefix('final-')/'batches/complete'/region

def execute(g,region,lv,branch,engine,rep,mode,delta,*,input_root=None):
    stamp=LROOT/branch/engine.name/g/region/f'L{lv}'/f'{mode}-{rep}'
    finished=stamp/'complete.json'
    if finished.is_file():return
    baseline=baseline_field(g,region,lv);base_stage=baseline/f'day{rep}'/f'level-{lv}.json.gz'
    n=2048 if g=='official' else 512;screen=160 if g=='official' else 48
    seed=870251 if rep==0 else 1208749 if g=='official' else 431887
    train=290117 if g=='official' or rep==0 else 913991
    included=defaultdict(list)
    on_stage=None;baserows={}
    if mode!='on' and g!='official':
        on_stage=json.loads((stamp.parent/f'on-{rep}/complete.json').read_text('utf8'))
        while not base_stage.is_file():time.sleep(30)
        baserows={(r['key'],r['day'],r['shell']):r for r in packed(base_stage)['rows']}
    for (r,k,di,sh),(nova,physical,kind) in delta.items():
        if r!=rep:continue
        if mode!='on' and not physical:
            if g=='official':continue
            onpol=next((o['policy'] for o in on_stage['index'] if (o['key'],o['day'],o['shell'])==(k,di,sh)),None)
            if onpol==baserows[k,di,sh]['policy']:continue
        included[nova].append((k,di,sh))
    catalog=[]
    for nova,cells in included.items():
        if nova not in ('original','reserve','off'):raise ValueError(nova)
        lane=stamp/nova;keys=sorted({k for k,d,s in cells});days=sorted({d for k,d,s in cells})
        lane.mkdir(parents=True,exist_ok=True); coordset={f'{k}|{d}|{s}' for k,d,s in cells}
        jf=lane/'keys.json';cf=lane/'coords.json';jdump(jf,keys);jdump(cf,sorted(coordset))
        args=['node',str(engine/'tier-adventure-days/trial/roll.mjs'),f'levels={lv}',f'n={n}',f'screen={screen}',
              f'seed={seed}',f'train={train}','days='+','.join(map(str,days)),'keysfile='+str(jf),'coords='+str(cf),'run='+str(lane)]
        if region!='standard':args.append('setting='+region)
        if mode!='on' and g!='official':
            rows=packed(stamp.parent/f'on-{rep}'/nova/f'level-{lv}.json.gz')['rows']
            save(lane/'policies'/f'level-{lv}.json.gz',{'rows':rows})
            args.append('policies='+str(lane/'policies'))
        env={**os.environ,'DND5R_TRIAL_CACHE':str(input_root or folder(g)),'DND5R_BARBS':mode,'DND5R_NAMED_NOVA':nova}
        res=subprocess.run(args,env=env,capture_output=True,text=True,encoding='utf8',errors='replace')
        if res.returncode:
            (lane/'failure.txt').write_text(res.stderr,encoding='utf8');raise RuntimeError((args,res.stderr[:1400]))
        out=lane/f'level-{lv}.json.gz';doc=packed(out)
        assert (doc['n'],doc['seed'],doc['screen'])==(n,seed,screen)
        seen=set()
        for row in doc['rows']:
            k,di,s=row['key'],row['day'],row['shell'];coord=f'{k}|{di}|{s}'
            if coord not in coordset:continue
            if len(row['means'])!=13 or len(row['blocks'])!=8:raise ValueError((coord,lv))
            seen.add(coord);catalog.append({'key':k,'day':di,'shell':s,'policy':row['policy'],'nova':nova,'kind':delta[rep,k,di,s][2]})
        if seen!=coordset:raise ValueError(('row gap',coordset-seen))
    jdump(finished,dict(group=g,region=region,lv=lv,branch=branch,engine=engine.name,mode=mode,rep=rep,n=n,screen=screen,
         seed=seed,train=train,index=catalog,files={v:sha(stamp/v/f'level-{lv}.json.gz') for v in included}))

def run(args):
    engine=build(Path(args.engine) if args.engine else BASIC)
    jobs=[(g,r,lv) for fn in ('official','published') for g,r,lv,n in json.loads((WORK/(fn+'-confirmation-plan.json')).read_text('utf8'))['jobs']
          if (args.group=='all' or g==args.group) and (not args.levels or lv in args.levels) and (args.regions=='all' or (r=='standard')==(args.regions=='standard'))]
    # Start the common high-tier scenes first; independent jobs can be resumed per confirmation and mode.
    jobs.sort(key=lambda v:(v[1]!='standard',0 if v[2]==17 else 1 if v[2]==11 else 2,v[2],v[0]))
    def run_one(job,mode):
        g,r,lv=job;delta=study(jobs,g,r,lv,args.branch)
        if delta:
            for rep in (0,1):execute(g,r,lv,args.branch,engine,rep,mode,delta)
        else:
            for rep in (0,1):
                path=LROOT/args.branch/engine.name/g/r/f'L{lv}'/f'{mode}-{rep}'/'complete.json'
                if not path.exists():
                    jdump(path,dict(group=g,region=r,lv=lv,branch=args.branch,engine=engine.name,mode=mode,rep=rep,
                        index=[],files={},proof='No legal affected rows on these fixed positive-weight cards'))
        marker=LROOT/args.branch/engine.name/g/r/f'L{lv}'/('done-'+mode+'.json')
        jdump(marker,{'count':len(delta),'mode':mode,'level':lv})
        if delta:print(g,r,lv,mode,len(delta),flush=True)
    for mode in args.modes:
        # Waiting for an old high-level comparison never blocks new on runs at lower levels.
        order=jobs if mode=='on' else sorted(jobs,key=lambda job:(
            job[0]!='official' and not (baseline_field(*job) / 'day1' / f'level-{job[2]}.json.gz').is_file(),job[2],job[0],job[1]))
        with ThreadPoolExecutor(args.workers) as pool:list(pool.map(lambda j:run_one(j,mode),order))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--group',default='all');p.add_argument('--regions',choices=['all','standard','setting'],default='all')
    p.add_argument('--levels',nargs='+',type=int);p.add_argument('--modes',nargs='+',default=['on','off','legacy'])
    p.add_argument('--branch',default='common');p.add_argument('--engine',type=Path);p.add_argument('--workers',type=int,default=1)
    run(p.parse_args())
