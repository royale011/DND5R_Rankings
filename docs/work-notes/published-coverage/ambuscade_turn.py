"""A scoped replay of the 2015 UA Ranger's eligible initial turn; the global runtime remains sealed."""
import argparse,hashlib,json,os,shutil,subprocess
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from library import ROOT,HERE,TMP,CORE,read,write
from prepare import readzip,writezip
from run_trial import digest

KEY="base:Ranger (Ambuscade)/UARanger"
KEYS=(KEY,*(f"Ranger (Ambuscade)/{n}/UARanger" for n in ("Guardian","Seeker","Stalker")))
CONTROLS=("Ref",*CORE)
ENGINE="f756531312ea179d91"
WORK=TMP/"ambuscade-turn"
PARITY=TMP/"parity"
TAGS=("day0","day1","field0","harm0","harm1")
ENTRY={"day":"tier-adventure-days/trial/roll.mjs","field":"tier-adventure-days/field-trial/roll.mjs","harm":"published-coverage/harm.mjs"}

def patch(f,old,new):
    s=f.read_text("utf8")
    if s.count(old)!=1:raise ValueError((f,old,s.count(old)))
    f.write_text(s.replace(old,new),"utf8")

def frozen():
    for p in (PARITY/"engines"/ENGINE,TMP/"parity-event-confirm/engines"/ENGINE,TMP/"engines"/ENGINE):
        if p.exists():return p
    raise ValueError("Missing signed parity engine")

def prepare():
    from book_parents import register
    from casting_book import base_subject
    from library import catalogue
    match,_=register();ss=catalogue()[0];assert all(ss[k].limit==5 for k in KEYS)
    assert all(match[k]==KEY for k in KEYS if k!=KEY)
    local=[r for r in read(HERE/"setting-shares.csv.gz") if r["人物"] in KEYS and float(r["场景内采用率"])>0]
    assert not local
    WORK.mkdir(exist_ok=True)
    root=PARITY/"production";source=frozen();rt=WORK/"engine";shutil.copytree(source,rt,dirs_exist_ok=True)
    manifest={p.relative_to(source).as_posix():digest(p) for p in source.rglob("*") if p.is_file()}
    assert hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]==ENGINE
    for f in ("world.json.gz","targets.json"):shutil.copyfile(root/f,WORK/f)
    inputrows=[]
    for lv in range(1,6):
        f=f"level-{lv}.json.gz";shutil.copyfile(root/f,WORK/f)
        raw=readzip(root/f);parent=readzip(PARITY/"shelves"/f)
        for k in KEYS:
            assert k in raw["families"]
            same=k in parent["families"]
            if same:
                def normal(d):return [[[[[d["profiles"][i] for i in ids],w] for ids,w in draw] for draw in stocks] for stocks in d["families"][k]]
                assert normal(raw)==normal(parent),(lv,k,"shared parent unexpectedly has a different paid sheet")
            inputrows.append((lv,k,"production | shelves" if same else "production",digest(root/f),digest(PARITY/"shelves"/f) if same else "",0))
    write("ambuscade-turn-inputs.csv",["等级","身份","真实卡来源","production等级SHA256","同键本职shelves等级SHA256","设定份额"],inputrows)
    dst=rt/"published-coverage/ambuscade_actions.mjs";shutil.copyfile(HERE/dst.name,dst)
    combat=rt/"tier-adventure-days/trial/combat.mjs";scenes=rt/"tier-adventure-days/trial/scenes.mjs";jobs=rt/"tier-adventure-days/field-trial/jobs.mjs"
    helper="../../published-coverage/ambuscade_actions.mjs"
    patch(combat,"import {clip} from './actors.mjs';",f"import {{clip}} from './actors.mjs';\nimport * as ambuscade from '{helper}';")
    patch(combat,"order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);","""order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);
    if(first)ambuscade.opening(day,o,foes,order,{attack:physical,end:endTurn});""")
    patch(combat,"const attackEdge=edge+aidEdge+","const attackEdge=edge+aidEdge+ambuscade.hiddenEdge(a)+")
    patch(combat,"const warlordDisadvantage=parity.psi.hasForesight(a,day)","const warlordDisadvantage=!!a.special.ambuscadeHidden||parity.psi.hasForesight(a,day)")
    patch(scenes,"const first=hold(d,front,[sentry],2);","const first=hold(d,front,[sentry],2,{ambuscadeScene:'triboar-thickets'});")
    patch(scenes,"const second=first||hold(d,scout,[sentry],2);","const second=first||hold(d,scout,[sentry],2,{ambuscadeContinuation:true});")
    patch(scenes,"hold(d,front,['Fire Giant'],2,{plants:true})","hold(d,front,['Fire Giant'],2,{plants:true,ambuscadeContinuation:true})")
    patch(jobs,"import {mobileControl} from '../../published-coverage/field_control.mjs';",
          f"import {{mobileControl}} from '../../published-coverage/field_control.mjs';\nimport * as ambuscade from '{helper}';")
    patch(jobs,"let resists=hasLR?1:0,approach=dist;","""let resists=hasLR?1:0,approach=dist;
    if(ambuscade.applicable(a)){
      if(!stationary){
        const str=scales(t,[1,3,5,7]),dex=scales(t,[1,3,5,7]),dc=8+p.pb+Math.max(p.stat[0],p.stat[1]);
        const w=p.publication.weapon[0];
        // The paid bow already reaches the exit. A short primary can legally move.
        if(approach>(w.longRange??w.range))approach=Math.max(5,approach-p.speed);
        const stopped=mobileControl(d,{...q,str,dex,dc,dexFail:clip((dc-dex-1)/20)},approach,barbsFace,barbsFieldSave);
        globalThis.observeAmbuscade?.(d.lv,d.id,0,'field7 initial Attack',1);
        if(stopped)return 1;
      }else{
        const early=ambuscade.fieldAttack(d,q,approach,barbsFace);
        if(early.loss>=q.hp)return 1;
      }
    }""")
    patch(jobs,"const acc=p.pb+Math.max(p.stat[0],p.stat[1],p.prime);let fail=false;",
       """const acc=p.pb+Math.max(p.stat[0],p.stat[1],p.prime);let fail=false;
    if(ambuscade.applicable(a)){
      const extra=ambuscade.fieldAttack(d,q,dist,barbsFace);
      if(extra.loss>=q.hp)return 1;
      const mod=scales(t,[2,4,6,8]);
      for(const damage of extra.shots||[])if(!barbsFieldSave(d,mod,Math.min(30,Math.max(10,Math.floor(damage/2))),{urgent:true}))return 1;
    }""")
    # No opportunity is added to an ongoing hazard, aid, civilian task or to
    # another creature's initiative. A normal one-PC DPR action does not roll initiative.
    for name in (ENTRY["field"],ENTRY["day"]):
        r=rt/name
        prefix="""import fs from 'node:fs';
const earlyEvents=new Map();
globalThis.observeAmbuscade=(level,day,seat,kind,value=1)=>{
  const key=[globalThis.ambPhase||'confirm',level,day,seat,kind].join('|');
  earlyEvents.set(key,(earlyEvents.get(key)||0)+value);
};
process.on('exit',code=>{if(!code&&process.env.DND5R_AMBUSCADE_EVIDENCE)fs.writeFileSync(process.env.DND5R_AMBUSCADE_EVIDENCE,JSON.stringify(Object.fromEntries(earlyEvents)));});"""
        patch(r,"import fs from 'node:fs';",prefix)
    roll=rt/ENTRY["day"];field=rt/ENTRY['field']
    patch(roll,"let s=0;for(const f of pilots)","globalThis.ambPhase='screen';let s=0;for(const f of pilots)")
    patch(roll,"const f=confirm[j];const vals=sample","globalThis.ambPhase='confirm';const f=confirm[j];const vals=sample")
    patch(field,"let sum=0,first,identical=true;","globalThis.ambPhase=arr===paths[0]?'screen':arr===paths[1]?'confirm-A':'confirm-B';let sum=0,first,identical=true;")
    hashes={p.relative_to(rt).as_posix():digest(p) for p in rt.rglob("*") if p.is_file()}
    (WORK/"engine.json").write_text(json.dumps(hashes,sort_keys=True),"utf8")
    print(digest(WORK/"engine.json"),"five raw inputs; parent and regional scope verified",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("step",choices=["prepare","run","join","check"]);p.add_argument("--jobs",type=int,default=5);a=p.parse_args()
    if a.step=="prepare":prepare()
    else:
        import ambuscade_results as results
        getattr(results,a.step)(a)
