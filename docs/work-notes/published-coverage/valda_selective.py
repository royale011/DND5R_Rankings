"""Legal level-by-level Spellslinger counterfactuals. No ranked roster mutation."""
import argparse, gzip, hashlib, json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from library import HERE,ROOT,TMP,CORE,read,write,write_bytes

KEY="Gunslinger/Spellslinger/ValdaGunslinger"
FULL=KEY+" [关联出版物]"
SELECT=KEY+" [关联出版物·仅换燃烧之手]"
NAMES={"same":KEY,"full":FULL,"selective":SELECT}
NEW="Flawed Reconstruction"
DROP="Burning Hands"
SAFE=("Counterspell","Web","Misty Step")
ENGINE="606d3e66ce2d357b54"
WORK=TMP/"valda-selective"
ORIG=TMP/"production"
STAGES=("day0","day1","field0","harm0","harm1")

def readobj(p):return json.loads(gzip.decompress(p.read_bytes()) if p.suffix==".gz" else p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):
    p.parent.mkdir(exist_ok=True,parents=True)
    b=json.dumps(v,ensure_ascii=False,separators=(",",":")).encode()
    write_bytes(p,gzip.compress(b,mtime=0,compresslevel=4) if p.suffix==".gz" else b)

def route(previous,target):
    """Make at most one exchange per level. Fill new capacity first in fixed
    role order, then replace the least-prioritized obsolete owned spell."""
    if not previous:return list(target)
    added=len(target)-len(previous);assert added in (0,1)
    ranked=sorted(target,key=lambda n:(SAFE.index(n) if n in SAFE else len(SAFE),target.index(n)))
    acquire=[n for n in ranked if n not in previous]
    obsolete=[n for n in reversed(previous) if n not in target]
    count=min(len(obsolete),1)
    selected=(set(previous)-set(obsolete[:count]))|set(acquire[:added+count])
    assert len(selected)==len(target)
    return [n for n in target if n in selected]+[n for n in previous if n in selected and n not in target]

def make():
    from books import book_spells,optional_shelves
    from library import catalogue
    s=catalogue()[0][KEY];book2="ValdaPlayerPack2"
    assert NEW not in book_spells(s.book,"Wizard") and NEW in book_spells(book2,"Wizard") and book2 in optional_shelves(s,True)
    from character_spells import db
    ranked=db(KEY,True)
    legal={};public=[];changes={};previous={name:[] for name in NAMES}
    dated=ROOT/"5etools-homebrew/class/Mage Hand Press; Gunslinger.json"
    bundle=ROOT/"5etools-homebrew/collection/Mage Hand Press; Valda's Spire of Secrets - Player Pack 2.json"
    spell=book_spells(book2,"Wizard")[NEW]
    assert spell["level"]==1 and spell["school"]=="T" and spell["range"]["distance"]["type"]=="touch"
    for lv in range(1,21):
        raw=readobj(ORIG/f"level-{lv}.json.gz"); pool=[];families={};intern={};changed=[]
        def add(p):
            sig=json.dumps(p,sort_keys=True,separators=(",",":"))
            if sig not in intern:intern[sig]=len(pool);pool.append(p)
            return intern[sig]
        def rebuild(k,edit):
            return [[[[[add(edit(raw["profiles"][i])) for i in ids],w] for ids,w in draws] for draws in stocks] for stocks in raw["families"][k]]
        for k in ("Ref","Bard"):families[k]=rebuild(k,lambda p:p)
        for mode,newname in NAMES.items():
            owner=FULL if mode=="full" else KEY
            ids={i for stocks in raw["families"][owner] for draws in stocks for ii,wt in draws for i in ii}
            choices={tuple(raw["profiles"][i]["releasable"]) for i in ids}
            assert len(choices)==1,(lv,mode,choices)
            signed=list(choices.pop());next_wanted=[NEW if x==DROP and mode=="selective" else x for x in signed]
            if mode=="selective" and lv>=3:assert NEW in next_wanted and DROP not in next_wanted
            prior=previous[mode];actual=route(prior,next_wanted)
            p=raw["profiles"][min(ids)];m=p["prepCapacity"];highest=max((i+1 for i,n in enumerate(p["slots"]) if n),default=0)
            assert len(actual)==m and all(1<=ranked[n]["level"]<=highest for n in actual)
            added=set(actual)-set(prior);removed=set(prior)-set(actual)
            assert lv<=3 or len(removed)<=1 and len(added)-len(removed)==m-len(prior)
            cantrips=sorted(set(p["known"])-set(signed))
            if lv>=3 and lv!=3:
                last_cans=set(legal[str(lv-1)][mode]["fixed"])
                assert len(last_cans-set(cantrips))<=1 and len(set(cantrips)-last_cans)<=1
            if mode=="selective" and lv>=3:assert set(actual)==(set(legal[str(lv)]["same"]["actual"])-{DROP})|{NEW}
            changed_here=set(actual)!=set(signed)
            if changed_here:changed.append(mode)
            def change(p):
                r=deepcopy(p)
                if not changed_here:return r
                r["known"]=sorted(set(r["known"])-set(signed)|set(actual));r["releasable"]=list(actual)
                pub=r["publication"];pub["innateKnown"]=sorted(set(pub["innateKnown"])-set(signed)|set(actual))
                # Preserve the native attack implementation, including retained
                # spells acquired earlier, for exactly this paid spell list.
                current={v["name"]:v for v in pub["rays"]}
                pub["rays"]=[v for n,v in current.items() if n not in signed or n in actual]
                for n in actual:
                    if n in current:continue
                    ray=world["defaultRays"].get(n)
                    if ray:pub["rays"].append(ray)
                return r
            families[newname]=rebuild(owner,change)
            rec=dict(signed=signed,desired=next_wanted,actual=actual,fixed=cantrips,slots=p["slots"],owner=owner)
            legal.setdefault(str(lv),{})[mode]=rec;previous[mode]=actual
            public.append((mode,newname,lv,m,highest," | ".join(cantrips)," | ".join(signed)," | ".join(next_wanted)," | ".join(actual),
                          " | ".join(sorted(added))," | ".join(sorted(removed))," | ".join(n for n in next_wanted if n not in actual),str(changed_here)))
        if lv>=3:
            for stocks0,stocks1 in zip(raw["families"][KEY],raw["families"][FULL],strict=True):
                for d0,d1 in zip(stocks0,stocks1,strict=True):
                    for (i0,w0),(i1,w1) in zip(d0,d1,strict=True):
                        assert w0==w1
                        for u,v in zip(i0,i1,strict=True):
                            a,b=[raw["profiles"][j] for j in (u,v)]
                            assert all(a[q]==b[q] for q in a if q not in ("known","releasable","publication"))
                            assert all(a["publication"][q]==b["publication"][q] for q in a["publication"] if q not in ("innateKnown","rays"))
        dump(WORK/f"level-{lv}.json.gz",dict(lv=lv,gearWeights=raw["gearWeights"],profiles=pool,families=families))
        changes[str(lv)]=changed
    dump(WORK/"schedules.json",legal);dump(WORK/"changes.json",changes)
    guns=readobj(dated)
    sub=next(q for q in guns["subclass"] if q["name"]=="Spellslinger" and q["source"]=="ValdaGunslinger")
    features=[q for q in guns["subclassFeature"] if q.get("subclassShortName")=="Spellslinger" and q["source"]=="ValdaGunslinger"]
    whole=next(q for q in readobj(bundle)["spell"] if q["name"]==NEW)
    dump(WORK/"source-records.json.gz",dict(subclass=sub,features=features,spell=whole))
    write("valda-selective-loadouts.csv",["配置","身份","等级","可准备环法数","最高环位","戏法与固有授予","既有完整环法表","本级理想环法表","本级实际环法表","当级新增或换入","当级换出","因替换次数延后","相对原卡有差异"],public)
    write("valda-selective-sources.csv",["规则","本地完整原件","SHA256","定位"],[
        ("现行秘法枪手",dated.relative_to(ROOT),digest(dated),"subclassFeature/Spellslinger/Spellcasting；Prepared Spells of Level 1+、Changing your Prepared Spells"),
        ("同系列重构术",bundle.relative_to(ROOT),digest(bundle),"spell/Flawed Reconstruction；1环变化，接触；同书法师法表"),
    ])
    from book_trials import roll_reconstruction
    checks=[]
    for rank in range(1,5):
        for hp in (0,18,29):
            checks.append((rank,5,hp,30,3+2*(rank-1),rank,float(roll_reconstruction(rank,30-hp,30)),3.5*rank,1,1))
    write("valda-selective-healing-checks.csv",["实际支付环位","距离尺","目标现有HP","原HP上限","治疗d6","减上限d6","期望实际HP改变量","期望上限减值","用位数","主动作数"],checks)

def prepare():
    global world
    WORK.mkdir(exist_ok=True)
    world=readobj(ORIG/"world.json.gz")
    world["publishedTables"][SELECT]=deepcopy(world["publishedTables"][FULL])
    dump(WORK/"world.json.gz",world);shutil.copyfile(ORIG/"targets.json",WORK/"targets.json");make()

def run_events(args):
    changes=readobj(WORK/"changes.json")
    base=TMP/"engines"/ENGINE; manifest=readobj(ORIG/"batches/companion-book/engine.json")
    assert hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]==ENGINE
    assert all(digest(base/name)==value for name,value in manifest.items())
    entry={"day":"tier-adventure-days/trial/roll.mjs","field":"tier-adventure-days/field-trial/roll.mjs","harm":"published-coverage/harm.mjs"}
    jobs=[(lv,tag) for lv in args.levels for tag in STAGES if changes[str(lv)]]
    def worker(job):
        lv,tag=job; ty,rep=tag[:-1],int(tag[-1])
        keys=["Ref",*(NAMES[x] for x in changes[str(lv)])]
        seed=((870251,431887) if ty=="day" else (1639701,6757021))[rep];root=WORK/"batches/full/standard"/tag
        dest=root/f"level-{lv}.json.gz";stamp=root/f"level-{lv}.receipt.json"
        record={"engine":ENGINE,"world":digest(WORK/"world.json.gz"),"input":digest(WORK/f"level-{lv}.json.gz"),"keys":keys,"n":1024 if ty=="harm" else 512,"screen":48,"seed":seed}
        if stamp.exists() and dest.exists() and readobj(stamp)=={"job":record,"output":digest(dest)}:return
        cmd=["node",str(base/entry[ty]),f"levels={lv}",f"n={record['n']}","screen=48",f"seed={seed}","keys="+"|".join(keys),("run" if ty=="day" else "folder")+"=batches/full/standard/"+tag]
        if ty=="day":
            t=1+sum(lv>=i for i in (5,11,17))
            cmd+=["days="+",".join(str(i) for i in range((t-1)*5,t*5)),f"train={(290117,913991)[rep]}"]
        r=subprocess.run(cmd,env={**os.environ,"DND5R_TRIAL_CACHE":str(WORK)},capture_output=True)
        if r.returncode:raise RuntimeError((job,r.stderr.decode("utf8",errors="replace")[-1800:]))
        stamp.parent.mkdir(exist_ok=True,parents=True);dump(stamp,{"job":record,"output":digest(dest)})
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:list(pool.map(worker,jobs))
    print(len(jobs),"source/shell day, field and harm batches",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=("prepare","events","legacy","score","check"));p.add_argument("--jobs",type=int,default=7);p.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)));a=p.parse_args()
    if a.step=="prepare":prepare()
    elif a.step=="events":run_events(a)
    else:
        import valda_selective_scores as vs
        getattr(vs,a.step)(a)
