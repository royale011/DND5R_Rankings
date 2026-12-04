"""Receipts for the two source-qualified specialist replay paths and identical fixed seats."""
import gzip,json,os,shutil,subprocess
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from specialist_actions import HERE,TMP,WORK,PARITY,SP,PA,NAMES,ENGINE,ENTRY,CONTROLS,registered,frozen,readzip,writezip,write,read,digest
from ambuscade_results import output_row_index

CORESET=set(CONTROLS)
SEEDS=(870251,431887)
FIELD_SEEDS=(1512201,8804107)

def dump(f,obj):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True),"utf8")

def ref(f):
    try:return f.relative_to(TMP).as_posix()
    except ValueError:return f.as_posix()

def allsettings():
    return {(int(r["等级"]),r["人物"]):r["环境"] for r in read(HERE/"setting-shares.csv.gz")
            if r["人物"] in NAMES and float(r["场景内采用率"])>0}

def prepare(args,version):
    from book_parents import register
    parent,_=register();regions=allsettings();enroll=registered();rows=[];recipe=[]
    for group in ("production","shelves"):
        base=WORK/group;base.mkdir(exist_ok=True)
        shutil.copyfile(PARITY/group/"world.json.gz",base/"world.json.gz")
        for lv,keys in enroll.items():
            f=f"level-{lv}.json.gz";source=PARITY/group/f;raw=readzip(source);index=raw["families"]
            selected=[k for k in keys if k in index]
            if group=="production":assert set(selected)==set(keys)
            else:
                assert not selected,(group,lv,selected,"unexpected duplicate must be tested")
                continue
            shutil.copyfile(source,base/f)
            for k in keys:
                ids={n for tag in index[k] for gear in tag for idx,w in gear for n in idx}
                modes=sorted({raw['profiles'][n]['mode'] for n in ids});grants={q:sum(q in raw['profiles'][n]['known'] for n in ids) for q in ("Infect","Pestilence","Blood Worm","Contagion")}
                rows.append((k,lv,group,parent.get(k),regions.get((lv,k),""),len(ids)," / ".join(modes),json.dumps(grants,sort_keys=True),digest(source)))
                if k==PA:assert all(v==len(ids) for v in grants.values())
                for env in ("standard",regions.get((lv,k))):
                    if not env:continue
                    for kind in ("day0","day1","field0"):
                        recipe.append(dict(group=group,kind=kind,env=env,lv=lv,key=k,file=f"{ref(WORK)}/joined/batches/full/{env}/{kind}/{f}"))
                if regions.get((lv,k)):
                    recipe.append(dict(group=group,kind="regionalWindows",env=regions[lv,k],lv=lv,key=k,file=f"{ref(WORK)}/setting-damage/samples/level-{lv}.json.gz"))
    write("specialist-action-inputs.csv",["身份","等级","组","实际同书本职","正份额环境","不同实付人物表","三条固定生涯","各具名常备表张数","等级卡SHA256"],rows)
    dump(WORK/"affected.json",dict(engine=version,parentEngine=ENGINE,controls=list(CONTROLS),tasks=recipe))
    prepare_region()
    print(len(rows),"paid key-levels;",len(recipe),"replacement entries",flush=True)

def prepare_region():
    base=PARITY/"setting-damage";site=WORK/"setting-damage";site.mkdir(exist_ok=True)
    original=base if (base/"panels.json").exists() else TMP/"setting-damage"
    groups=registered();regions=allsettings();roster=json.loads((original/"roster.json").read_text("utf8"));reduced={}
    for lv,keys in groups.items():
        for env in {regions[lv,k] for k in keys if (lv,k) in regions}:
            obj=roster[f"{lv}/{env}"];wanted={k for k in keys if regions.get((lv,k))==env}|CORESET
            assert wanted<=set(obj)
            reduced[f"{lv}/{env}"]={k:obj[k] for k in sorted(wanted)}
    dump(site/"roster.json",reduced)
    shutil.copyfile(original/"panels.json",site/"panels.json")
    runner=(HERE/"setting_damage.mjs").read_text("utf8")
    old="const tmp=path.resolve(here,'../../../tmp/published-coverage');"
    assert runner.count(old)==1
    runner=runner.replace(old,"const tmp=path.resolve(here,'..');")
    start=runner.index("     if(index<4&&state.directSunlight&&");end=runner.index("     }",start)+len("     }")
    runner=runner[:start]+runner[end:]
    # The project runner already tracks four real x positions. Show them to
    # friendly-fire checks and recategorise delayed damage at the exact HP write.
    insert="""day.specialistPositions=partyPosition;
 day.withSpecialistCredit=(i,body,fn)=>{const previous=active,last=forceBody;active=i;forceBody=body;
   try{return fn();}finally{active=previous;forceBody=last;}};"""
    assert runner.count("let active=-1,forceBody=false;")==1
    runner=runner.replace("let active=-1,forceBody=false;","let active=-1,forceBody=false;\n "+insert)
    (site/"runner.mjs").write_text(runner,"utf8")
    shutil.copytree(WORK/"engine",site/"runtime",dirs_exist_ok=True)
    shutil.copyfile(WORK/"engine.json",site/"runtime-manifest.json")
    (site/"samples").mkdir(exist_ok=True)
    from setting_damage import compact_cards
    for lv,keys in groups.items():
        wanted=set().union(*(set(v) for k,v in reduced.items() if k.startswith(f"{lv}/")))
        writezip(site/f"cards-{lv}.json.gz",{"production":compact_cards(WORK/"production"/f"level-{lv}.json.gz",wanted)})

def runargs(tag,lv,region,n=512,screen=48):
    kind=tag[:-1];i=int(tag[-1]);rank=1+(lv>=5)+(lv>=11)+(lv>=17)
    params=[f"levels={lv}",f"n={n}",f"screen={screen}",f"seed={SEEDS[i] if kind=='day' else FIELD_SEEDS[0]}"]
    if region!="standard":params.append("setting="+region)
    if kind=="day":params.extend(["days="+",".join(map(str,range(5*(rank-1),5*rank))),f"train={(290117,913991)[i]}"])
    return params

def getrows(obj,tag):
    which="rows" if tag.startswith("day") else "data"
    return which,{output_row_index(r,tag):r for r in obj[which]}

def original(lv,env,tag,keys):
    folder=PARITY/"production/batches/complete"/env/tag;f=folder/f"level-{lv}.json.gz";r=folder/f"level-{lv}.receipt.json"
    if not f.exists() or not r.exists():return None
    rec=json.loads(r.read_text("utf8"));j=rec["job"]
    if j["engine"]!=ENGINE or j.get('barbsMode')!='on' or not keys<=set(j['keys']) or j['n']!=512 or j['screen']!=48:return None
    if digest(f)!=rec["result"]:raise ValueError(("bad official batch receipt",f))
    return f

def selection(levels):
    chosen=registered();local=allsettings()
    for lv in levels:
        for env in ("standard",*sorted({local[lv,k] for k in chosen[lv] if (lv,k) in local})):
            keys=set(chosen[lv]) if env=='standard' else {k for k in chosen[lv] if local.get((lv,k))==env}
            for tag in ("day0","day1","field0"):
                yield lv,env,tag,keys

def measure(job):
    lv,env,tag,keys=job;target=CORESET|keys;sub=WORK/"production";f=f"level-{lv}.json.gz"
    for flag in ("on","off"):
        root=WORK/"engine" if flag=="on" else frozen();local=sub/"measured"/flag/env/tag;local.mkdir(exist_ok=True,parents=True)
        output=local/f;receipt=local/f"level-{lv}.receipt.json";evidence=local/f"level-{lv}.evidence.json"
        borrowed=original(lv,env,tag,target) if flag=="off" else None
        spec={"input":digest(sub/f),"world":digest(sub/"world.json.gz"),"engine":digest(WORK/"engine.json") if flag=="on" else ENGINE,
              "regime":flag,"keys":sorted(target),"lv":lv,"env":env,"tag":tag,"n":512,"screen":48,"barbs":"on","cmd":runargs(tag,lv,env)}
        if output.exists() and receipt.exists():
            old=json.loads(receipt.read_text("utf8"))
            if old["spec"]==spec and old["output"]==digest(output):continue
        if borrowed:
            o=readzip(borrowed);label,idx=getrows(o,tag);o[label]=[v for k,v in idx.items() if k[0] in target];writezip(output,o)
        else:
            opts=spec["cmd"]+["keys="+"|".join(sorted(target)),("run=" if tag.startswith("day") else "folder=")+local.relative_to(sub).as_posix()]
            cmd=["node",str(root/ENTRY[tag[:-1]]),*opts]
            result=subprocess.run(cmd,capture_output=True,env={**os.environ,"DND5R_TRIAL_CACHE":str(sub),"DND5R_BARBS":"on","DND5R_SPECIALIST_EVENTS":str(evidence)})
            if result.returncode:raise RuntimeError((lv,env,tag,flag,result.stderr.decode('utf8','replace')[-2400:]))
        o=readzip(output);_,ix=getrows(o,tag);assert {k[0] for k in ix}==target
        if tag=='field0':assert o['seeds']==list(FIELD_SEEDS)
        dump(receipt,{"spec":spec,"output":digest(output),"borrowed":ref(borrowed) if borrowed else None})

def run(args):
    jobs=list(selection(args.levels))
    with ThreadPoolExecutor(args.jobs) as pool:
        from concurrent.futures import as_completed
        futures={pool.submit(measure,j):j for j in jobs}
        for ix,f in enumerate(as_completed(futures),1):
            f.result()
            if ix==1 or ix%10==0 or ix==len(jobs):print(ix,len(jobs),futures[f][:3],flush=True)

def region(args):
    from setting_damage import SEEDS as DRAWS
    site=WORK/"setting-damage"
    def one(lv):
        file=site/"samples"/f"level-{lv}.json.gz";receipt=file.with_name(f"level-{lv}.receipt.json")
        signature=[digest(site/f) for f in ('runner.mjs','runtime-manifest.json','roster.json','panels.json',f'cards-{lv}.json.gz')]
        if file.exists() and receipt.exists() and json.loads(receipt.read_text('utf8'))==[signature,digest(file)]:return
        env={**os.environ,"DND5R_BARBS":"on"};cmd=["node",str(site/"runner.mjs"),str(lv),"128",*map(str,DRAWS)]
        result=subprocess.run(cmd,capture_output=True,env=env)
        if result.returncode:raise RuntimeError((lv,result.stderr.decode('utf8','replace')[-2000:]))
        dump(receipt,[signature,digest(file)])
    with ThreadPoolExecutor(args.jobs) as pool:list(pool.map(one,args.levels))
    print(len(args.levels),"local+generic windows of eight measurements per shell",flush=True)

def join(args):
    counts=[]; events=[]; paths=[];raw=[]
    for lv,env,tag,keys in selection(args.levels):
        f=f"level-{lv}.json.gz";src=WORK/"production/measured";old=src/"off"/env/tag/f;new=src/"on"/env/tag/f
        ob,oa=readzip(old),readzip(new);_,base=getrows(ob,tag);label,seen=getrows(oa,tag)
        assert set(base)==set(seen)
        good=changed=affected=0
        for k,x in base.items():
            if k[0] in CORESET:
                assert x==seen[k],(lv,env,tag,k,"unchanged seat differs");good+=1
            else:
                assert k[0] in keys;affected+=1;changed+=x!=seen[k]
                if tag.startswith("field") and k[1] not in (7,8):assert x==seen[k],(k,x,seen[k])
        dest=WORK/"joined/batches/full"/env/tag/f;writezip(dest,oa)
        counts.append((lv,env,tag,good,affected,changed))
        paths.append((lv,env,tag,ref(old),digest(old),ref(new),digest(new),ref(dest),digest(dest)))
        evidence=new.with_name(f"level-{lv}.evidence.json")
        for key,val in json.loads(evidence.read_text("utf8")).items():
            phase,level,day,which,seat,what=key.split('|');events.append((lv,env,tag,phase,day,which,seat,what,val))
    write("specialist-action-controls.csv",["等级","环境","批次","相同参照行","受影响身份参测行","实测改变行"],counts)
    write("specialist-action-events.csv.gz",["等级","环境","批次","训练或确认","岗位或日程","身份","行动席","事件","次数"],events)
    write("specialist-action-receipts.csv",["等级","环境","批次","关路径","关SHA256","开路径","开SHA256","汇总路径","汇总SHA256"],paths)
    for lv in args.levels:
        f=f"level-{lv}.json.gz"
        original=PARITY/'setting-damage/samples'/f;new=readzip(WORK/'setting-damage/samples'/f)
        if not original.exists():raise ValueError(("waiting for parent region",lv))
        baseline=readzip(original)
        assert (baseline["n"],baseline["seeds"])==(new["n"],new["seeds"])
        for env,keys in new["regions"].items():
            for k,windows in keys.items():
                previous=baseline["regions"][env][k]
                if k in CORESET:assert windows==previous,(lv,env,k,"regional comparator")
                assert all(len(windows)==8 and len(reps)==2 and len(modes)==2 and len(shells)==2 and len(values)==8
                    for reps in windows for modes in reps for shells in modes for values in shells)
                raw.append((lv,env,k,k in CORESET,sum(x!=y for x,y in zip(previous,windows)),digest(original),digest(WORK/'setting-damage/samples'/f)))
    write("specialist-action-regional-controls.csv",["等级","环境","身份","固定参照","八窗改变数","f756原始SHA256","新局部试算SHA256"],raw)
    print("fixed",sum(r[3] for r in counts),"changed",sum(r[5] for r in counts),"regional",len(raw),flush=True)

def check(args):
    subprocess.run(["node",str(HERE/"specialist_checks.mjs")],check=True)
