"""Re-evaluate only the official cards and actual local tasks used by expansion qualification."""
import argparse,hashlib,json,os,shutil,subprocess
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from library import HERE,TMP,CORE,read,write
from prepare import readzip,writezip
from run_trial import digest
from parity_residual_results import dump,runargs,getrows
from parity_peer_inputs import WORK,WHO,FIELD_JOBS,allowed_days,add_stats
from barbs_fixed_service import ORIGINAL
from barbs_named_engine import BASIC,build
from setting_damage import compact_cards
from ambuscade_turn import patch

PAID='@paid-drops'
def tier(lv):return 1+sum(lv>=v for v in (5,11,17))
def qualified(lv):
    lo=5*(tier(lv)-1)
    return [n for n in range(lo,lo+5) if n in allowed_days()]

def prepare():
    WORK.mkdir(exist_ok=True)
    core=build(BASIC);rt=WORK/'engine';shutil.copytree(core,rt,dirs_exist_ok=True)
    f=rt/'tier-adventure-days/field-trial/roll.mjs'
    # Restrict only the scored job types and action lock. Frame indices and
    # dice are deterministic functions of objective ID and candidate, not order.
    patch(f,'const win=windowFor(t,id,c);','if(![0,1,2,3,4,5,7,8,12,13,14,15,16].includes(id))continue;const win=windowFor(t,id,c);')
    patch(f,'for(const locked of (lockFields.has(id)?[false,true]:[false])){','for(const locked of (lockFields.has(id)?[false,true]:[false])){\n     if(Boolean(locked)!==(id<=5))continue;')
    h={q.relative_to(rt).as_posix():digest(q) for q in rt.rglob('*') if q.is_file()};dump(WORK/'engine.json',h)
    source=TMP/'parity/production';w=readzip(source/'world.json.gz');official=readzip(ORIGINAL/'world.json.gz')
    # These actors carry official rules only. Keep the actual local locations,
    # monsters and field metadata. Merge in the authoritative official spell
    # vocabulary on possible collisions, from the exact same provider as the rear.
    w['spells']={**w['spells'],**official['spells']};w['tables']=official['tables'];w['clericList']=official['clericList']
    folder=WORK/'actors';folder.mkdir(exist_ok=True);writezip(folder/'world.json.gz',w)
    active=defaultdict(set);identical=defaultdict(set)
    for r in read(HERE/'barbs-fixed-roster-levels.csv'):
        k=r['座位或共享主体'];lv=int(r['等级'])
        if r['输入来源']!='production' or not (k.startswith('primary:') or k=='Bard'):continue
        k=k.removeprefix('primary:')
        if float(r['同一选卡位置实值差异'])>1e-12:active[lv].add(k)
        else:identical[lv].add(k)
    root,shares=add_stats()
    roster=json.loads((TMP/'parity/setting-damage/roster.json').read_text('utf8'));jobs={};sheets=[]
    for lv in range(1,21):
        f=f'level-{lv}.json.gz';old=readzip(ORIGINAL/f)
        enrolled={'Ref','Bard'}|active[lv]
        options=set(k+PAID for k in CORE if shares.get(k,0)>0 and k+PAID in old['families'])
        little=compact_cards(ORIGINAL/f,enrolled|options)
        pool=[];by={}
        for k,win in little['families'].items():
            for stock in win:
                for draws in stock:
                    for ids,weight in draws:
                        for j,i in enumerate(ids):
                            p=little['profiles'][i];sha=hashlib.sha256(json.dumps(p,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                            if sha not in by:by[sha]=len(pool);pool.append(p)
                            ids[j]=by[sha]
        little['profiles']=pool
        # A compound Feat prior can share an ordinary native card only when
        # every gear/preparation weight and all ingress fields are identical.
        identity={k:('Bard@fixed' if k=='Bard' else k) for k in enrolled}
        for k in options:
            sourcekey=k.removesuffix(PAID)
            if sourcekey in little['families'] and little['families'][k]==little['families'][sourcekey]:identity[k]=sourcekey
            else:identity[k]=k
        writezip(folder/f,little)
        for env in [z.split('/',1)[1] for z in roster if z.startswith(str(lv)+'/')]:
            jobs[lv,env]=dict(native=sorted(enrolled),paid=sorted(options),aliases=identity,days=qualified(lv),fields=FIELD_JOBS)
        for k in CORE:sheets.append((lv,k,k in enrolled,k+PAID in options,shares.get(k,0),digest(ORIGINAL/f),digest(folder/f)))
    dump(WORK/'plan.json',{str(lv)+'/'+env:v for (lv,env),v in jobs.items()})
    write('parity-peer-card-scope.csv',['等级','主职','原选卡不同需重跑或固定诗人','正式付费支线','在既定资源样本中的份额','正式全级人物SHA256','地方筛选输入SHA256'],sheets)
    print(core.name,len(jobs),len(sheets),flush=True)

def run(a):
    root=WORK/'actors';rt=WORK/'engine';plan=json.loads((WORK/'plan.json').read_text('utf8'));tasks=[]
    for k,s in plan.items():
        lv,env=k.split('/');lv=int(lv)
        if lv in a.levels:
            for t in a.kinds:tasks.append((lv,env,t,s))
    def work(spec):
        lv,env,tag,s=spec;folder=WORK/'measured'/env/tag;folder.mkdir(exist_ok=True,parents=True)
        f=f'level-{lv}.json.gz';file=folder/f;cert=file.with_name(f'level-{lv}.receipt.json')
        allkeys=set(s['native'])|set(s['paid'])
        cmd=runargs(tag,lv,env)
        if tag.startswith('day'):cmd=[q for q in cmd if not q.startswith('days=')]+['days='+','.join(map(str,s['days']))]
        prov=[digest(WORK/'engine.json'),digest(root/f),digest(root/'world.json.gz'),sorted(allkeys),cmd]
        if file.exists() and cert.exists():
            data=json.loads(cert.read_text('utf8'))
            if data['measurement']==prov and data['result']==digest(file):return
            if tag.startswith('day') and (WORK/'corrected-field-filter.json').exists():
                correction=json.loads((WORK/'corrected-field-filter.json').read_text('utf8'))
                if data['measurement']==[correction['previous'],*prov[1:]] and data['result']==digest(file):
                    dump(cert,{**data,'measurement':prov,'unchangedDayEngine':correction});return
        name='tier-adventure-days/'+('trial' if tag.startswith('day') else 'field-trial')+'/roll.mjs'
        r=subprocess.run(['node',str(rt/name),*cmd,'keys='+'|'.join(sorted(allkeys)),
              ('run=' if tag.startswith('day') else 'folder=')+os.path.relpath(folder,root)],capture_output=True,
              env={**os.environ,'DND5R_TRIAL_CACHE':str(root),'DND5R_BARBS':'on'})
        if r.returncode:raise RuntimeError((lv,env,tag,r.stderr.decode('utf8','replace')[-1500:]))
        raw=readzip(file);_,ix=getrows(raw,tag);assert {q[0] for q in ix}==allkeys
        if tag.startswith('field'):assert {q[1:] for q in ix}==set(FIELD_JOBS)
        else:assert {q[1] for q in ix}==set(s['days'])
        dump(cert,dict(measurement=prov,result=digest(file)))
    with ThreadPoolExecutor(a.jobs) as pool:
        fs={pool.submit(work,j):j for j in tasks}
        for i,f in enumerate(as_completed(fs),1):
            f.result()
            if i==1 or i%25==0 or i==len(fs):print(i,len(fs),fs[f][:3],flush=True)

def fix_filter():
    file=WORK/'engine.json';old=digest(file);manifest=json.loads(file.read_text('utf8'))
    rel='tier-adventure-days/field-trial/roll.mjs';f=WORK/'engine'/rel
    condition='if(![0,1,2,3,4,5,7,8,12,13,14,15,16].includes(id)||Boolean(locked)!==(id<=5))continue;'
    if condition not in f.read_text('utf8'):return
    patch(f,condition,'if(![0,1,2,3,4,5,7,8,12,13,14,15,16].includes(id))continue;')
    patch(f,'for(const locked of (lockFields.has(id)?[false,true]:[false])){','for(const locked of (lockFields.has(id)?[false,true]:[false])){\n     if(Boolean(locked)!==(id<=5))continue;')
    manifest[rel]=digest(f);dump(file,manifest)
    dump(WORK/'corrected-field-filter.json',{'previous':old,'corrected':digest(file),'onlyChanged':rel})
    print('field filter in the actual lock branch; unchanged day lens',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('step',choices=('prepare','filter','run','confirmation','stage','publish','verify','seal','localcheck','refresh_harm'));p.add_argument('--jobs',type=int,default=7)
    p.add_argument('--levels',type=int,nargs='+',default=list(range(1,21)));p.add_argument('--kinds',nargs='+',default=['day0','day1','field0'])
    a=p.parse_args()
    if a.step=='prepare':prepare()
    elif a.step=='filter':fix_filter()
    elif a.step=='run':run(a)
    else:
        import parity_peer_results as res
        getattr(res,a.step)(a)
