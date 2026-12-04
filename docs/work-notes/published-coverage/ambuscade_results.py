"""Paired initial-turn measurement, unchanged comparator receipts and raw join."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import json,os,subprocess
from pathlib import Path
from ambuscade_turn import HERE,PARITY,TMP,WORK,CORE,KEY,KEYS,CONTROLS,ENGINE,ENTRY,TAGS,frozen,readzip,writezip,digest,write,read

def run(a):
    # Formal action sampling does not roll the start-of-combat initiative.
    # One set of harm results is enough; both parties see the same action.
    jobs=[(regime,lv,tag) for lv in range(1,6) for tag in TAGS for regime in (("off",) if tag.startswith("harm") else ("on","off"))]
    def worker(job):
        regime,lv,tag=job;ty,index=tag[:-1],int(tag[-1]);seeds=(870251,431887) if ty=="day" else (1639701,6757021)
        group=WORK/"measured"/regime/"standard"/tag;group.mkdir(exist_ok=True,parents=True)
        stem=f"level-{lv}";output=group/(stem+".json.gz");count=group/(stem+".opening.json");receipt=group/(stem+".receipt.json")
        out=group.relative_to(WORK).as_posix()
        n=1024 if ty=="harm" else 512;screen=48
        src=WORK/"engine" if regime=="on" else frozen()
        spec=dict(engine=digest(WORK/"engine.json") if regime=="on" else ENGINE,world=digest(WORK/"world.json.gz"),input=digest(WORK/(stem+".json.gz")),
                  keys=sorted((*CONTROLS,*KEYS)),n=n,screen=screen,seed=seeds[index],scc="on",regime=regime)
        if output.is_file() and receipt.is_file() and json.loads(receipt.read_text("utf8"))=={**spec,"output":digest(output)}:return
        cmd=["node",str(src/ENTRY[ty]),f"levels={lv}",f"n={n}",f"screen={screen}",f"seed={seeds[index]}",
             "keys="+"|".join(spec["keys"]),("run=" if ty=="day" else "folder=")+out]
        if ty=="day":
            cmd+=["days="+(",".join(map(str,range(5))) if lv<=4 else ",".join(map(str,range(5,10)))),f"train={(290117,913991)[index]}"]
        result=subprocess.run(cmd,env={**os.environ,"DND5R_TRIAL_CACHE":str(WORK),"DND5R_AMBUSCADE_EVIDENCE":str(count),"DND5R_BARBS":"on"},capture_output=True)
        if result.returncode:raise RuntimeError((job,result.stderr.decode("utf8",errors="replace")[-1800:]))
        metadata=readzip(output);data=metadata.get("rows",metadata.get("all",metadata.get("data")))
        assert {v["key"] if isinstance(v,dict) else v[0] for v in data}==set(spec["keys"])
        receipt.write_text(json.dumps({**spec,"output":digest(output)},sort_keys=True,ensure_ascii=False),"utf8")
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(worker,jobs))
    print(len(jobs),"actual on/off jobs",flush=True)

def output_row_index(r,tag):
    if tag.startswith("day"):return r["key"],r["day"],r["shell"]
    if tag.startswith("field"):return (r[0],r[2],r[3],r[4])
    return (r[0],r[1])
def join(a):
    receipts=[];controls=[];shifts=[];opening=[];joined=WORK/"joined";crews=[];adopt=[]
    for lv in range(1,6):
        f=f"level-{lv}.json.gz"
        # All fixed non-initiative control lines retain their exact source.
        choices=[TMP/"parity-joint-controls/production/legacy"/f,PARITY/"production/legacy"/f,TMP/"final-production/legacy"/f]
        source=next(s for s in choices if s.is_file() and set((*CONTROLS,*KEYS))<=set(readzip(s)))
        legacy=readzip(source);writezip(joined/"legacy"/f,{k:legacy[k] for k in (*CONTROLS,*KEYS)})
        for tag in TAGS:
            off=WORK/"measured/off/standard"/tag/f;on=WORK/"measured/on/standard"/tag/f
            if tag.startswith("harm"):on=off
            rb,ra=readzip(off),readzip(on);col="rows" if tag.startswith("day") else "data" if tag.startswith("field") else "all"
            before={output_row_index(r,tag):r for r in rb[col]};after={output_row_index(r,tag):r for r in ra[col]};assert set(before)==set(after)
            fixed=affected=changed=0
            for q,x in before.items():
                y=after[q]
                if q[0] in CONTROLS:assert y==x,(lv,tag,q,x,y);fixed+=1;continue
                assert q[0] in KEYS;affected+=1;changed+=int(x!=y)
                if tag.startswith("day"):
                    shifts.append((q[0],lv,tag,q[1],q[2],x["policy"],y["policy"],x["means"][0],y["means"][0],x["gain"],y["gain"]))
                    if q[0]==KEY:crews.append((lv,q[1],q[2],tag,x["gain"],y["gain"]))
                elif tag.startswith("field") and q[1] not in (7,8):
                    assert x==y,("no opening for this independent task",lv,q,x,y)
            controls.append((lv,tag,fixed,affected,changed))
            writezip(joined/"batches/full/standard"/tag/f,ra)
            if tag in ("day0","day1","field0"):
                for key in KEYS:
                    for group in (("production","shelves") if key==KEY else ("production",)):
                        adopt.append(dict(group=group,kind=tag,env="standard",lv=lv,key=key,
                                          file=(joined/"batches/full/standard"/tag/f).relative_to(TMP).as_posix()))
            receipts.append((lv,tag,str(off.relative_to(TMP)),digest(off),str(on.relative_to(TMP)),digest(on),digest(joined/"batches/full/standard"/tag/f)))
            log=on.with_name(f"level-{lv}.opening.json")
            if log.exists():
                for s,value in json.loads(log.read_text("utf8")).items():
                    phase,l,day,seat,kind=s.split("|");opening.append((lv,tag,phase,day,seat,kind,value))
    write("ambuscade-turn-receipts.csv",["等级","试验","关路径","关SHA256","开路径","开SHA256","合并SHA256"],receipts)
    write("ambuscade-turn-controls.csv",["等级","试验","逐行相同的14参照记录","四个UA身份记录","实际改变"],controls)
    write("ambuscade-turn-day-differences.csv",["身份","等级","确认","日程","阵容","关策略","开策略","关任务达成率","开任务达成率","关净增","开净增"],shifts)
    write("ambuscade-turn-opportunities.csv",["等级","试验","训练或确认","源日程号","真实行动席位","机会类型","发生次数或HP"],opening)
    write("ambuscade-turn-base-teams.csv",["等级","日程","阵容","确认","关席位净增","开席位净增"],crews)
    (WORK/"affected.json").write_text(json.dumps(dict(parentEngine=ENGINE,engineManifestSHA256=digest(WORK/"engine.json"),
        tasks=adopt,regionalWindows=[],formalDamage="official_damage 的完整先攻轮对照独立保留",controls=list(CONTROLS)),ensure_ascii=False,sort_keys=True),"utf8")
    print(sum(r[2] for r in controls),"unchanged comparator rows;",sum(r[-1] for r in controls),"changed measured rows",flush=True)
def check(a):
    p=subprocess.run(["node",str(HERE/"ambuscade_checks.mjs")],check=True)
    rows=json.loads((WORK/"controls.json").read_text("utf8"))
    write("ambuscade-turn-rules.csv",["控制","实际","预期","通过"],rows)
