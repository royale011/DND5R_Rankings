"""在所有已登记的成长卡上比较同一组守闸与协同任务。"""
import argparse
import hashlib
import json
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from shared import HERE,BASE,SUB,ROOT,SUBJECTS,SUBS,groups,tier,write
from alarm import initiative,saves,signature,passive_signature
from interventions import FIELDS,moves,return_gate
from actor import Subject,available_cards,investment_choices
from corpus import variants
from registry import MODES
from trial import career_weights
from cards import Card
from recon_cards import WINDOWS

SEED=831127
CACHE=ROOT/"tmp"/"overall-score-trial"


def career_cards(key,lv):
    if key not in SUBS:
        choices=variants(key,lv) if key!="Ref" else (("标准",1),)
        for variant,weight in choices:
            for w in WINDOWS:
                yield float(weight)/4,(Card(key,lv,w,variant=variant),)
        return
    s=SUBS[key];modes=MODES[key];charts=groups(s)
    for (var,part),w,branch,mode,(invest,chance) in product(
            career_weights(key,lv),WINDOWS,range(len(charts)),modes,investment_choices(key)):
        c=Subject(s.cls,lv,w,variant=var,key=key,branch=branch,mode=mode,invest=invest)
        yield float(part*chance)/(4*len(charts)*len(modes)),available_cards(c)


def inputs(identities=None,levels=None,career_deck=None):
    """Deduplicate physical profiles, without ever merging two exclusive advancement choices."""
    actions={};profiles={};alarms={};families=[]
    for key in (["Ref",*SUBJECTS] if identities is None else identities):
        for lv in (range(1,21) if levels is None else levels):
            numbers=Counter()
            for weight,alternatives in (career_deck or career_cards)(key,lv):
                if not weight:continue
                ps=[];aa=[]
                for card in alternatives:
                    interventions=moves(card)
                    options=tuple(sorted(actions.setdefault(a,len(actions)) for a in interventions))
                    con=card.save_mod("con")
                    if getattr(getattr(card,"spec",None),"short","")=="Hollow Warden" and lv>=7:
                        con+=max(1,card.stat("wis"))
                    p=(tier(lv)-1,card.ready,con,options,return_gate(card,interventions))
                    ps.append(profiles.setdefault(p,len(profiles)))
                    a=signature(card);aa.append(alarms.setdefault(a,len(alarms)))
                numbers[tuple(sorted(set(ps))),tuple(sorted(set(aa)))]+=weight
            if abs(sum(numbers.values())-1)>1e-10:raise ValueError(("成长权重",key,lv))
            families.append([key,lv,[[p,a,weight] for (p,a),weight in numbers.items()]])
    return dict(moves=[dict(zip(FIELDS,a)) for a in actions],profiles=[dict(t=t,ready=r,con=c,options=o,gate=g) for t,r,c,o,g in profiles],
                alarms=list(alarms),families=families)


def input_file():
    CACHE.mkdir(parents=True,exist_ok=True)
    h=hashlib.sha256()
    for path in (Path(__file__),HERE/"alarm.py",HERE/"interventions.py",SUB/"career-inputs.csv.gz",
                 SUB/"revision-index.csv",BASE/"career-cards.csv",BASE/"gear.py",SUB/"actor.py",SUB/"registry.py"):
        h.update(path.read_bytes())
    return CACHE/("actors-"+h.hexdigest()[:16]+".json")


def physics(job):
    path,t,seed,screen,confirm=job
    data=json.loads(path.read_bytes());ids=[i for i,p in enumerate(data["profiles"]) if p["t"]==t]
    req=dict(moves=data["moves"],profiles=[data["profiles"][i] for i in ids],seed=seed,screen=screen,confirm=confirm)
    buf=json.dumps(req,ensure_ascii=False,separators=(",",":")).encode()
    fingerprint=hashlib.sha256(buf+(HERE/"ward_rolls.mjs").read_bytes()).hexdigest()[:16]
    dest=CACHE/f"pressure-T{t+1}-{fingerprint}.json"
    if not dest.exists():
        process=subprocess.run(["node",str(HERE/"ward_rolls.mjs")],input=buf,stdout=subprocess.PIPE,check=True)
        tmp=dest.with_suffix(".tmp");tmp.write_bytes(process.stdout);tmp.replace(dest)
    output=json.loads(dest.read_bytes())
    if len(ids)!=len(output):raise ValueError("守点场景缺少结果")
    print(f"T{t+1} 已核对 {len(ids)} 套独立装备和能力组合",flush=True)
    return dict(zip(ids,output))


def publish_alarms(data):
    scores={};signals=[]
    tests=("先攻","豁免","指定一人豁免")
    for i,raw in enumerate(data["alarms"]):
        person=tuple(tuple(x) if isinstance(x,list) else x for x in raw)
        options=(person,person,passive_signature(person),passive_signature(person,False))
        scores[i]=[initiative(options[mode],wide,bool(mode)) if task=="先攻" else
                   saves(options[mode],wide,bool(mode),task=="指定一人豁免")
                   for task in tests for wide in (False,True) for mode in range(4)]
    for key,lv,options in data["families"]:
        for i in range(24):
            p=sum(weight*max(scores[a][i] for a in aa) for _,aa,weight in options)
            signals.append([key,lv,tier(lv),tests[i//8],"分散" if i//4%2 else "集中",i%4,p])
    write("alarm-levels.csv.gz","身份 等级 Tier 任务 站位 保留主动作和专注 指定目标全部达成".split(),signals)


def publish(data,guard,repeat):
    wards=[]
    for key,lv,options in data["families"]:
        for scene in range(16):
            parts=[0.]*8;defense=[0.]*4;active=Counter();front=Counter()
            for ps,aa,weight in options:
                candidates=[guard[i][scene] for i in ps]
                result=max(candidates,key=lambda x:x["screen"])
                alone=max(candidates,key=lambda x:x["defenseScreen"])
                for j,v in enumerate(result["values"]):parts[j]+=weight*v
                for j,v in enumerate(alone["defense"]):defense[j]+=weight*v
                plan="＋".join(data["moves"][i]["name"] for i in result["policy"] if i>=0) or "守位"
                best_defense="＋".join(data["moves"][i]["name"] for i in alone["defensePolicy"] if i>=0) or "守位"
                active[plan]+=weight
                front[best_defense]+=weight
            exposed=scene//2
            wards.append([key,lv,tier(lv),"箭阵" if exposed<4 else "光耀","分散" if exposed//2%2 else "集中",
                          "集火" if exposed%2 else "齐射",scene%2,*parts,
                          " / ".join(f"{k} {v:.3f}" for k,v in active.most_common(3)),*defense,
                          " / ".join(f"{k} {v:.3f}" for k,v in front.most_common(3))])
    dest="ward-repeat.csv.gz" if repeat else "ward-levels.csv.gz"
    write(dest,"身份 等级 Tier 危险 站位 火力 保留主动作和专注 全员连续留岗 终场全员可行动 各人终场 主动作交付 临时生命与逐击拦截HP 后续解封达成 常规位未动用 综合任务达成 已选干预 独立护持交付 护持全程四人 护持终场四人 护持主动作交付 护持专用干预".split(),wards)
    if not repeat:publish_alarms(data)


def main(seed=SEED,screen=128,confirm=2048,workers=4,prepare=False,repeat=False,alarm_only=False):
    path=input_file()
    if not path.exists():
        doc=inputs()
        path.write_text(json.dumps(doc,ensure_ascii=False,separators=(",",":")),"utf-8")
    else:doc=json.loads(path.read_bytes())
    print("干预／守点组合／协同组合",len(doc["moves"]),len(doc["profiles"]),len(doc["alarms"]),flush=True)
    if prepare:return
    if alarm_only:
        publish_alarms(doc)
        return
    jobs=[(path,t,seed,screen,confirm) for t in range(4)]
    with ProcessPoolExecutor(workers) as pool:
        result={}
        for group in pool.map(physics,jobs):result.update(group)
    publish(doc,result,repeat)
    output=HERE/("ward-repeat.csv.gz" if repeat else "ward-levels.csv.gz")
    receipt={"人物输入":hashlib.sha256(path.read_bytes()).hexdigest(),"物理模型":hashlib.sha256((HERE/"ward_rolls.mjs").read_bytes()).hexdigest(),
             "种子":seed,"选择样本":screen,"验证样本":confirm,"不同守点卡":len(doc["profiles"]),"产物":hashlib.sha256(output.read_bytes()).hexdigest()}
    (HERE/("field-run-repeat.json" if repeat else "field-run-main.json")).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n","utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--workers",type=int,default=4);p.add_argument("--prepare",action="store_true")
    p.add_argument("--repeat",action="store_true",help="换种子并增加至 256 次筛选、4,096 次复投")
    p.add_argument("--alarm-only",action="store_true",help="只复算军令与指定豁免的精确概率")
    a=p.parse_args()
    main(seed=SEED+9173 if a.repeat else SEED,screen=256 if a.repeat else 128,
         confirm=4096 if a.repeat else 2048,workers=a.workers,prepare=a.prepare,repeat=a.repeat,alarm_only=a.alarm_only)
