"""Count actual Holy Nova payments on confirmation paths; remeasure matching controls."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import cache
from pathlib import Path
import gzip,hashlib,json,os,subprocess,time
from official_func_controls import HERE,ROOT,source,ward,export
from official_func_run import CACHE,snapshot
from official_func_nova_ablation import KEYS
from official_func_recovery import available_cards,Subject,WINDOWS,weights,PRIMARY,group_option,base_recovery,more,R,Z
from common import tier

def fixed_controls(dest,subjects=KEYS,ward_only=False):
    source.cache_properties_once()
    ward.SUBJECTS={k:source.SUBJECTS[k] for k in subjects if k!="Ref"}
    ctl=ROOT/"tmp/published-coverage/controls"
    while not (ctl/"run.json").is_file():time.sleep(10)
    main=json.loads((ctl/"run.json").read_text("utf8"))
    old=next(p for p in ctl.glob("inputs-*.json") if hashlib.sha256(p.read_bytes()).hexdigest()==main["inputs"])
    data=json.loads(old.read_bytes());data["families"]=[r for r in data["families"] if r[0] in subjects]
    wanted=sorted({p for _,_,options in data["families"] for pids,_,_ in options for p in pids})
    remap={p:i for i,p in enumerate(wanted)}
    data["profiles"]=[data["profiles"][p] for p in wanted]
    for _,_,options in data["families"]:
        for row in options:row[0]=[remap[p] for p in row[0]]
    for prof in data["profiles"]:
        prof["options"]=[i for i in prof["options"] if not data["moves"][i]["name"].startswith("Holy Nova／")]
    spec=dest/"unavailable-ward-inputs.json"
    spec.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),"utf-8")
    ward.CACHE=dest;ward.write=lambda file,headers,records:export(dest/file,headers,records)
    ward.publish_alarms=lambda *_:None
    with ThreadPoolExecutor(2) as workers:
        result={}
        for part in workers.map(ward.physics,[(spec,t,831127,128,2048) for t in range(4)]):result.update(part)
    ward.publish(data,result,False)
    if ward_only:return
    diff=[]
    for k in KEYS:
        for lv in range(1,21):
            d=0.
            if lv>=7 and k!="Ref":
                for w0,c in source.variants_of(k,lv):
                    for window in WINDOWS:
                        for stock,w in zip(PRIMARY,weights(tier(lv))):
                            if not w:continue
                            actual=replace(c,window=window,stock=stock)
                            cards=available_cards(actual) if isinstance(c,Subject) else (actual,)
                            a=[group_option(v) for v in cards];b=[group_option(v,("Holy Nova",)) for v in cards]
                            if max(a)==max(b):continue
                            original=[]
                            for card in cards:
                                point=base_recovery(card)
                                if isinstance(card,Subject):point=more(card,1,(R(Z,""),)*3+(point,))[3]
                                original.append(point.p)
                            d+=float(w0*w)*(max(max(a),max(original))-max(max(b),max(original)))/4
            diff.append([k,lv,float(d)])
    export(dest/"recovery.csv","身份 等级 单独删去新星的恢复比例差".split(),diff)

def run():
    primary=(CACHE/"revision.txt").read_text().strip()
    rev,snap=snapshot();folder="nova-usage/"+rev;dest=CACHE/folder;dest.mkdir(exist_ok=True,parents=True)
    meta=dict(primary=primary,revision=rev,folder=folder,keys=KEYS)
    (CACHE/"nova-usage.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
    env={**os.environ,"DND5R_TRIAL_CACHE":str(CACHE)}
    def one(l):
        for kind,name,args in (("trial","measured",[f"run={folder}/measured","train=290117","seed=870251","screen=160"]),
                    ("trial","repeat",[f"run={folder}/repeat","train=290117","seed=1208749","screen=160",f"policies={folder}/measured"]),
                    ("field-trial","field",[f"folder={folder}/field","screen=128"])):
            if not (dest/name/f"level-{l}.json.gz").exists():
                subprocess.run(["node",str(snap/"tier-adventure-days"/kind/"roll.mjs"),f"levels={l}","n=2048",
                                "usage=nova","keys="+"|".join(KEYS),*args],env=env,check=True)
    with ThreadPoolExecutor(3) as pool:
        ctl=pool.submit(fixed_controls,dest)
        list(pool.map(one,range(1,21)));ctl.result()
    (dest/"run.json").write_text(json.dumps(meta,indent=2)+"\n","utf8")
if __name__=="__main__":run()
