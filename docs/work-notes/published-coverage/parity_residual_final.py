"""Precisely gated party movement and Dexterity-half effects common to the signed scorecard."""
import argparse,hashlib,json,shutil,os,subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed,ProcessPoolExecutor
from parity_residual_run import WORK,PARITY,HERE,TMP,CONTROLS,ENTRY,digest,readzip,writezip,write,read,patch
from parity_residual_results import origin,runargs,dump,getrows,control
from setting_damage import compact_cards
from parity_residual_choices import fix_raw

FINAL=WORK/'final';WARPER='Psion/Psi Warper/XUA2025PsionUpdate';EX='base:Expert Sidekick/TCE'
CORE=frozenset(CONTROLS)
def evasion(k,lv):return lv>=7 and (k==EX or k.startswith('Gunslinger/') or k.startswith('base:Gunslinger/'))
def mobility(k,lv):
    return ((k==EX and lv>=2) or lv>=8 and ('Ranger (Revised)/' in k) or
            lv>=2 and (k.startswith('Gunslinger/') or k.startswith('base:Gunslinger/')) or
            k in (WARPER,'Psion/Metamorph/XUA2025PsionUpdate') and lv>=(3 if k==WARPER else 10))
def prepare(a):
    parent=WORK/'engine';rt=FINAL/'engine'
    shutil.copytree(parent,rt,dirs_exist_ok=True)
    shutil.copyfile(HERE/'residual_mobility.mjs',rt/'published-coverage/residual_mobility.mjs')
    combat=rt/'tier-adventure-days/trial/combat.mjs';field=rt/'tier-adventure-days/field-trial/jobs.mjs'
    label="import * as moveRules from '../../published-coverage/residual_mobility.mjs';\n"
    for f in (combat,field):patch(f,"import * as remain from ",label+"import * as remain from ")
    actions=rt/'tier-adventure-days/trial/actions.mjs'
    patch(actions,"import * as remain from ",label+"import * as remain from ")
    patch(actions,"if(remain.enabled(a)&&remain.travel(this,i,dist,n,{ground:true}))","if(moveRules.paidDodgeRoll(a,dist,n)||remain.enabled(a)&&remain.travel(this,i,dist,n,{ground:true}))")
    patch(combat,"const evasion=(b.p.cls==='Rogue'||b.p.cls==='Monk')&&b.p.level>=7;",
          "const evasion=(b.p.cls==='Rogue'||b.p.cls==='Monk')&&b.p.level>=7||moveRules.qualified(b);")
    patch(combat,"for(const id of living.slice(0,2))reaction(day,id,partySave(day,id,d,dc,day.party[id].p.save[1]+localAura(day,id,ids),1,{enemy:e,spell:true})?Math.floor(total/2):total,m,false);",
          "for(const id of living.slice(0,2))reaction(day,id,moveRules.dexHalf(day.party[id],partySave(day,id,d,dc,day.party[id].p.save[1]+localAura(day,id,ids),1,{enemy:e,spell:true}),total,'dex'),m,false);")
    patch(field,"let harm=d.r.sum(q.saveDice[0],q.saveDice[1]);if(barbsTest(d.sccPacketTarget,d.r,q.dc,mod))harm=Math.floor(harm/2);return harm;",
         """const harm=d.r.sum(q.saveDice[0],q.saveDice[1]),passed=barbsTest(d.sccPacketTarget,d.r,q.dc,mod);
  return moveRules.dexHalf(d.sccPacketTarget,passed,harm,q.attr);""")
    patch(field,"return p.speed>=40?.67:reachable(a,dist)?.33:0;","""const ordinary=p.speed>=40?.67:reachable(a,dist)?.33:0;
    return group===3?moveRules.field(a,t,dist,ordinary,{passedAccess:true}):ordinary;""")
    files={p.relative_to(rt).as_posix():digest(p) for p in rt.rglob('*') if p.is_file()}
    version=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:18]
    dump(FINAL/'engine.json',files)
    m=json.loads((WORK/'affected.json').read_text('utf8'));rows=m['tasks']
    gglobal={'production':{},'shelves':{},'selective':{}};plans=defaultdict(lambda:defaultdict(set))
    receipt=[];folder=FINAL/'inputs'
    books={g:readzip(PARITY/g/'world.json.gz')['publishedTables'] for g in gglobal}
    from parity_residual_results import sha
    for n in range(2,21):
        rec=defaultdict(list);sources={}
        for g in gglobal:
            original=PARITY/g;dest=folder/g
            dest.mkdir(exist_ok=True,parents=True)
            if not (dest/'world.json.gz').exists():shutil.copyfile(original/'world.json.gz',dest/'world.json.gz')
            f=f'level-{n}.json.gz';raw=readzip(original/f);keys={k for k in raw['families'] if evasion(k,n) or mobility(k,n)}
            if not keys:continue
            shed=compact_cards(original/f,keys|control)
            for i,base in enumerate(shed['profiles']):
                if base.get('publication') and base['cls']=='Gunslinger' and n>=7:
                    base={**base,'publication':{**base['publication'],'residual':True,'residualEvasion':True}}
                shed['profiles'][i]=fix_raw(base)
            writezip(dest/f,shed)
            profile_hash=[sha(p) for p in shed['profiles']]
            for k in keys:
                sig=next((v for v in rows if v['group']==g and v['key']==k and v['lv']==n and v['kind']=='day0' and v['env']=='standard'),None)
                src_group=sig['file'].split('/')[2] if sig else g
                # Gunslinger below 18 may have a same-book base shared by
                # production/shelves. Confirm the actual paid books and profiles.
                checked=sha([[[[([profile_hash[i] for i in ids],wt) for ids,wt in gear] for gear in win] for win in shed['families'][k]],books[g].get(k)])
                if (k,src_group) in sources:
                    if sources[k,src_group]!=checked:src_group=g
                elif not sig and (k,'production') in sources and sources[k,'production']==checked:src_group='production'
                sources[k,src_group]=checked
                gglobal[g][n]=keys;rec[k].append((g,src_group))
                for kind in (('day0','day1','field0') if evasion(k,n) else ('field0',) if k==WARPER and n<=10 else ()):
                    plans[n][src_group,kind].add(k)
                if n<7 and (k.startswith('Gunslinger/') or k.startswith('base:Gunslinger/')):
                    for kind in ('day0','day1','field0'):plans[n][src_group,kind].add(k)
                receipt.append((g,n,k,src_group,digest(original/f),digest(dest/f)))
        for k,jobs in rec.items():
            for g,s in jobs:
                changed=set()
                if evasion(k,n):changed|={'day0','day1','field0'}
                if n<7 and (k.startswith('Gunslinger/') or k.startswith('base:Gunslinger/')):changed|={'day0','day1','field0'}
                if k==WARPER and n<=10:changed.add('field0')
                changed.add('controlled')
                for task in sorted(changed):
                    file=(f'parity-residual/final/joined/{s}/legacy/level-{n}.json.gz' if task=='controlled' else
                          f'parity-residual/final/joined/{s}/batches/full/standard/{task}/level-{n}.json.gz')
                    filtered=[r for r in rows if not(r['group']==g and r['key']==k and r['lv']==n and r['kind']==task and r['env']=='standard')]
                    filtered.append(dict(group=g,key=k,lv=n,kind=task,env='standard',file=file));rows=filtered
    write('parity-residual-final-inputs.csv',['组','等级','身份','实际采用的同权书架组','原卡SHA256','最终同场输入SHA256'],receipt)
    dump(FINAL/'plan.json',{n:[dict(group=g,kind=kind,keys=sorted(keys)) for (g,kind),keys in pairs.items()] for n,pairs in plans.items()})
    dump(FINAL/'affected.json',dict(parent=m['engine'],engine=version,controls=list(CONTROLS),tasks=rows))
    print(version,len(rows),flush=True)

def run(a):
    plan=json.loads((FINAL/'plan.json').read_text('utf8'));jobs=[(lv,z) for lv in a.levels for z in plan.get(str(lv),())]
    def single(arg):
        lv,z=arg;g=z['group'];kind=z['kind'];f=f'level-{lv}.json.gz';keys=set(z['keys'])
        src=FINAL/'inputs'/g;out=FINAL/'joined'/g/'batches/full/standard'/kind
        out.mkdir(exist_ok=True,parents=True);file=out/f;proof=file.with_name(f'level-{lv}.receipt.json')
        spec=[digest(src/f),digest(src/'world.json.gz'),digest(FINAL/'engine.json'),sorted(keys),runargs(kind,lv,'standard')]
        if file.exists() and proof.exists():
            v=json.loads(proof.read_text('utf8'))
            if v['spec']==spec and v['result']==digest(file):return
        cmd=['node',str(FINAL/'engine'/ENTRY[kind[:-1]]),*runargs(kind,lv,'standard'),'keys='+'|'.join(sorted(keys|control)),
             ('run=' if kind.startswith('day') else 'folder=')+os.path.relpath(out,src)]
        p=subprocess.run(cmd,capture_output=True,env={**os.environ,'DND5R_TRIAL_CACHE':str(src),'DND5R_BARBS':'on'})
        if p.returncode:raise RuntimeError((lv,g,kind,p.stderr.decode('utf8','replace')[-1600:]))
        _,ix=getrows(readzip(file),kind);assert {x[0] for x in ix}==keys|control
        dump(proof,dict(spec=spec,result=digest(file),engine=spec[2],sheet=spec[0],world=spec[1]))
    with ThreadPoolExecutor(a.jobs) as pool:
        futures={pool.submit(single,j):j for j in jobs}
        for idx,f in enumerate(as_completed(futures),1):
            f.result()
            if idx==1 or idx%10==0 or idx==len(jobs):print(idx,len(jobs),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=('prepare','run','legacy','check','join','legacy_diff'));p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--levels',nargs='+',type=int,default=list(range(2,21)));a=p.parse_args()
    if a.cmd in ('prepare','run'):globals()[a.cmd](a)
    else:
        import parity_residual_final_checks as checks
        getattr(checks,a.cmd)(a)
