"""One real Arcane Order daily cast on the accepted Magus spell progression."""
import argparse,hashlib,json,os,shutil,subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from library import TMP,HERE,ROOT,CORE,write,read
from valda_selective import readobj,dump,digest

KEY="Magus/Arcane Order/Magus2024"
ENGINE="606d3e66ce2d357b54"
GROW=TMP/"spell-growth"
PROD=TMP/"production"
WORK=TMP/"arcane-order-surge"
ENTRY={"day":"tier-adventure-days/trial/roll.mjs","field":"tier-adventure-days/field-trial/roll.mjs","harm":"published-coverage/harm.mjs"}
TAGS=("day0","day1","field0","harm0","harm1")

def alter(file,old,new):
    s=file.read_text("utf8")
    if s.count(old)!=1:raise ValueError((file,old,s.count(old)))
    file.write_text(s.replace(old,new),"utf8")

def base_files(lv):
    selected=readobj(GROW/"selection.json")[str(lv)]
    if KEY in selected:return GROW,"growth"
    return PROD,"complete"

def source_world():
    return readobj(GROW/"world.json.gz")

def rule_names(p,lv,granted,record):
    from spell_growth_extras import special_grants
    cls=set(p["releasable"])|{n for gate,kind,n in granted if gate<=lv and kind in ("always","free")}|set(special_grants(KEY,lv))
    assert cls<=set(p["known"])
    header={}
    for n in sorted(cls):
        r=record.get(n)
        if not r or not r["level"]:continue
        c=r.get("components",{});m=c.get("m");tm=r["time"][0]
        header[n]={"level":r["level"],"unit":tm["unit"],"v":bool(c.get("v")),"s":bool(c.get("s")),
                   "m":bool(m),"needReal":bool(isinstance(m,dict) and (m.get("cost",0) or m.get("consume")))}
    return {"rank":max(i+1 for i,n in enumerate(p["slots"]) if n),"spells":header}

def prepare():
    from casting_book import grant_rows
    from character_spells import db
    from library import catalogue
    from spell_growth_extras import special_grants
    s=catalogue()[0][KEY];defs=db(KEY,False);granted=grant_rows(KEY)
    origin=next(f for _,f in s.features if f["name"]=="Lesser Spell Surge");assert origin["level"]==7
    WORK.mkdir(exist_ok=True)
    for f in ("targets.json","world.json.gz"):shutil.copyfile(GROW/f,WORK/f)
    saved=[];cost=[]
    for lv in range(1,21):
        base,label=base_files(lv)
        original=base/f"level-{lv}.json.gz";raw=readobj(original);family={};roster=[];idx={}
        def take(k,i):
            search=(k,i)
            if search in idx:return idx[search]
            p=deepcopy(raw["profiles"][i])
            if k==KEY and lv>=7:p["publication"]["magusSurge"]=rule_names(p,lv,granted,defs)
            ix=len(roster);idx[search]=ix;roster.append(p);return ix
        for k in ("Ref","Bard",KEY):
            family[k]=[[[[[take(k,i) for i in ids],w] for ids,w in draws] for draws in stock] for stock in raw["families"][k]]
        payment=next((p["publication"]["magusSurge"] for p in roster if p.get("publication",{}).get("magusSurge")),None)
        dump(WORK/f"level-{lv}.json.gz",{"lv":lv,"profiles":roster,"families":family,"gearWeights":raw["gearWeights"]})
        saved.append((lv,base.name,digest(original),digest(WORK/f"level-{lv}.json.gz"),payment["rank"] if payment else "",
                      " | ".join(sorted(special_grants(KEY,lv))) if lv>=7 else ""))
        if payment:
            for n,r in payment["spells"].items():cost.append((lv,n,r["level"],payment["rank"],r["unit"],r["v"],r["s"],r["m"],r["needReal"]))
    write("arcane-order-surge-inputs.csv",["等级","合法法表来源","原始人物输入SHA256","本次人物输入SHA256","涌动施放环位","此时的两项奥秘"],saved)
    write("arcane-order-surge-eligibility.csv",["等级","魔战士已准备法术","法术环位","涌动环位","施放时间类型","言语","姿势","材料","须有真实指定材料"],cost)
    write("arcane-order-surge-sources.csv",["对象","原文","SHA256","定位"],[(n,str(s.path.relative_to(ROOT)),digest(s.path),loc) for n,loc in (("魔战士","Magus / Spellcasting / Prepared Spells of Level 1+"),("奥术结社","Arcane Order / Lesser Spell Surge and Occult Savant, level 7"))])
    engine()

def engine():
    original=TMP/"engines"/ENGINE;rt=WORK/"engine";shutil.copytree(original,rt,dirs_exist_ok=True)
    manifest=readobj(PROD/"batches/companion-book/engine.json")
    assert hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]==ENGINE
    assert all(digest(original/k)==sha for k,sha in manifest.items())
    helper="arcane_order_surge.mjs";shutil.copyfile(HERE/helper,rt/"published-coverage"/helper)
    actor=rt/"tier-adventure-days/trial/actors.mjs"
    alter(actor,'export class Actor {',"import * as spellSurge from '../../published-coverage/arcane_order_surge.mjs';\nexport class Actor {")
    alter(actor,"if(isWarlord(this)){const gift=offerWarlord",
          "if(options.surgeOnly)return spellSurge.payment(this,n,min,options);\n    if(isWarlord(this)){const gift=offerWarlord")
    alter(actor,"if(!missingCompanion&&this.prepared.has(n)&&!p.arcanum.has(n)&&materialOk",
          "if(p.publication?.magusSurge){const gift=spellSurge.select(this,n,min,options);if(gift)return gift;}\n    if(!missingCompanion&&this.prepared.has(n)&&!p.arcanum.has(n)&&materialOk")
    alter(actor,"if(!payment)return false;", "if(!payment)return false;\n    if(payment[0]===spellSurge.token&&!spellSurge.pay(this,n,payment))return false;")
    actions=rt/"tier-adventure-days/trial/actions.mjs"
    alter(actions,"pay[0]==='intervention'?8:pay[0]==='slot'?pay[1]+.1",
          "pay[0]==='intervention'?8:pay[0]==='lesserSpellSurge'?pay[1]+.05:pay[0]==='slot'?pay[1]+.1")
    combat=rt/"tier-adventure-days/trial/combat.mjs"
    alter(combat,"const pay=a.can(n);if(!pay)continue;\n    if(['wish','wishArcanum','grand'].includes(pay[0])",
        """const ordinary=a.can(n);if(!ordinary)continue;
    const surge=p.publication?.magusSurge&&up>0&&(desperate||a.policy===1)?a.can(n,0,{surgeOnly:true}):null;
    const payments=surge&&ordinary[0]!==surge[0]&&surge[1]>ordinary[1]?[ordinary,surge]:[ordinary];
    for(const pay of payments){
    if(['wish','wishArcanum','grand'].includes(pay[0])""")
    alter(combat,"if(v-price>value){best=[n,rule,pay];value=v-price;}","if(v-price>value){best=[n,rule,pay];value=v-price;}\n    }")
    field=rt/"tier-adventure-days/field-trial/jobs.mjs"
    alter(field,"if(group===3&&fly&&fly[0]==='slot')","if(group===3&&fly&&['slot','lesserSpellSurge'].includes(fly[0]))")
    harm=rt/ENTRY["harm"]
    alter(harm,"if(actor.di&&((key>>>3)&1)===0)actor.di=false;",
          "if(actor.di&&((key>>>3)&1)===0)actor.di=false;\n    if(p.publication?.magusSurge&&((key>>>3)&1)===0)actor.used.add('long/Lesser Spell Surge');")
    day=rt/ENTRY["day"];fieldroll=rt/ENTRY["field"]
    alter(day,"let s=0;for(const f of pilots)","globalThis.arcanePhase='screen';let s=0;for(const f of pilots)")
    alter(day,"const f=confirm[j];const vals=sample","globalThis.arcanePhase='confirm';const f=confirm[j];const vals=sample")
    alter(fieldroll,"let sum=0,first,identical=true;","globalThis.arcanePhase=arr===paths[0]?'screen':arr===paths[1]?'confirm-A':'confirm-B';let sum=0,first,identical=true;")
    for f in (day,fieldroll,harm):
        alter(f,"import fs from 'node:fs';","""import fs from 'node:fs';
const surgeCounts=new Map();
globalThis.magusSurgeObserved=(spell,rank,unit)=>{
 const k=[globalThis.arcanePhase||'confirm',spell,rank,unit].join('|');
 surgeCounts.set(k,(surgeCounts.get(k)||0)+1);
};
process.on('exit',code=>{if(!code&&process.env.ARCANE_SURGE_RECEIPT)fs.writeFileSync(process.env.ARCANE_SURGE_RECEIPT,JSON.stringify(Object.fromEntries(surgeCounts)));});""")
    changed=[str(f.relative_to(rt)).replace("\\","/") for f in (actor,actions,combat,field,harm,day,fieldroll,rt/"published-coverage"/helper)]
    dump(WORK/"engine-hashes.json",{k:digest(rt/k) for k in changed})
    write("arcane-order-surge-execution.csv",["相对路径","原606d3e引擎SHA256","独立复测引擎SHA256"],
          [(k,digest(original/k) if (original/k).is_file() else "",digest(rt/k)) for k in changed])

def run(levels,jobs):
    def one(job):
        lv,tag=job;typ,rep=tag[:-1],int(tag[-1]);seeds=(870251,431887) if typ=="day" else (1639701,6757021)
        n=1024 if typ=="harm" else 512;t=1+sum(lv>=x for x in (5,11,17))
        loc=WORK/"measured"/"standard"/tag;loc.mkdir(exist_ok=True,parents=True)
        raw=loc/f"level-{lv}.json.gz";proof=loc/f"level-{lv}.receipt.json";counts=loc/f"level-{lv}.casts.json"
        spec={"engine":digest(WORK/"engine-hashes.json"),"input":digest(WORK/f"level-{lv}.json.gz"),"world":digest(WORK/"world.json.gz"),"seed":seeds[rep],"screen":48,"n":n}
        if raw.exists() and counts.exists() and proof.exists() and readobj(proof)=={**spec,"output":digest(raw),"payments":digest(counts)}:return
        cmd=["node",str(WORK/"engine"/ENTRY[typ]),f"levels={lv}",f"n={n}","screen=48",f"seed={seeds[rep]}","keys=Ref|"+KEY,("run" if typ=="day" else "folder")+"=measured/standard/"+tag]
        if typ=="day":cmd += ["days="+",".join(map(str,range(5*(t-1),5*t))),f"train={(290117,913991)[rep]}"]
        p=subprocess.run(cmd,env={**os.environ,"DND5R_TRIAL_CACHE":str(WORK),"ARCANE_SURGE_RECEIPT":str(counts)},capture_output=True)
        if p.returncode:raise RuntimeError((lv,tag,p.stderr.decode("utf8",errors="replace")[-1900:]))
        dump(proof,{**spec,"output":digest(raw),"payments":digest(counts)})
    with ThreadPoolExecutor(max_workers=jobs) as ex:list(ex.map(one,[(l,t) for l in levels if l>=7 for t in TAGS]))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=["prepare","run","legacy","merge","check"]);p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)));p.add_argument("--jobs",type=int,default=7);a=p.parse_args()
    if a.step=="prepare":prepare()
    elif a.step=="run":run(a.levels,a.jobs)
    else:
        import arcane_order_surge_scores as score
        getattr(score,a.step)(a)
