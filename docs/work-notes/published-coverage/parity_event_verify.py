"""Replay actual published base and branch cards on all three ordinary event entrances."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import Counter
import json,subprocess,os,shutil
from library import HERE,TMP,CORE,catalogue,write,write_bytes
from prepare import readzip,writezip
from setting_damage import compact_cards
from run_trial import snapshot,digest

def run():
    scope={s.key for s in catalogue()[0].values() if s.cls not in CORE and s.group not in ("旧中文档案对照","同书本职配对对照")}
    out=TMP/"parity-event-confirm";out.mkdir(exist_ok=True)
    root=TMP/"parity/production";levels=(3,7,13,20)
    if not all((root/f"level-{lv}.json.gz").is_file() for lv in levels):
        raise ValueError("Current dated parity character cards are required for the normal-entry smoke test.")
    for f in ("targets.json","world.json.gz"):
        src=root/f
        if not src.exists():src=TMP/"production"/f
        shutil.copyfile(src,out/f)
    keys={}
    for l in levels:
        f=root/f"level-{l}.json.gz";d=readzip(f)
        yes=set(d["families"])&scope;assert yes
        keys[l]=sorted(yes|{"Ref","Bard"})
        writezip(out/f"level-{l}.json.gz",compact_cards(f,keys[l]))
    engine,rt,manifest=snapshot(out)
    entry={"day":"tier-adventure-days/trial/roll.mjs","field":"tier-adventure-days/field-trial/roll.mjs","harm":"published-coverage/harm.mjs"}
    def one(job):
        lv,k=job;tag=k+str(lv);start=0 if lv<=4 else 5 if lv<=10 else 10 if lv<=16 else 15
        args=[f"levels={lv}","n=16","screen=8","keys="+"|".join(keys[lv]),("run=" if k=="day" else "folder=")+tag]
        if k=="day":args.append("days="+",".join(map(str,range(start,start+5))))
        p=subprocess.run(["node",str(rt/entry[k]),*args],env={**os.environ,"DND5R_TRIAL_CACHE":str(out)},capture_output=True)
        if p.returncode:raise RuntimeError((lv,k,p.stderr.decode("utf8",errors="replace")[-2200:]))
        f=out/tag/f"level-{lv}.json.gz";r=readzip(f);rows=r.get("rows",r.get("data",r.get("all")))
        names={z["key"] if isinstance(z,dict) else z[0] for z in rows}
        assert names==set(keys[lv]),(lv,k,names^set(keys[lv]))
        return (lv,k,engine,len(names),len(rows),digest(f))
    with ThreadPoolExecutor(max_workers=4) as pool:rs=list(pool.map(one,[(l,k) for l in levels for k in entry]))
    write("parity-event-entrances.csv",["等级","正常入口","当前共同引擎","真实人物与替补数","输出行数","结果SHA256"],rs)
    subprocess.run(["node",str(HERE/"parity_checks.mjs")],check=True)
    tests=json.loads((TMP/"parity-controls/checks.json").read_text("utf8"));assert all(r[-1] for r in tests)
    write("parity-event-controls.csv",["对象","正反例","实际","应为","通过"],tests)
    print(engine,len(rs),"entry/level smoke jobs,",sum(r[4] for r in rs),"output cells,",len(tests),"targeted controls",flush=True)

if __name__=="__main__":run()
