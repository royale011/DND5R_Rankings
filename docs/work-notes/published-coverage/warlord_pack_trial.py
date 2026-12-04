"""Prepare and replay source 316 cards against the frozen common trial; export only changed identities."""
import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from library import CORE,HERE,TMP,catalogue,stable,write,write_bytes
from prepare import readzip,writezip,raw_profile,sourcespell_to_engine,PRIMARY,WINDOWS
from setting_damage import compact_cards
from parity_inputs import WORK as MAIN,annotate_profile
from barbs_profiles import normalize_profile
from run_trial import digest
from warlord_pack import BOOK,assets
from warlord_pack_cards import choices,weapons

BASE_ENGINE="f756531312ea179d91"
WORK=TMP/"warlord-pack-316-current"
LINKED=" [关联出版物]"


def targets(raw):
    ss=catalogue()[0]
    return sorted(k for k in raw["families"] if (s:=ss.get(k.removesuffix(LINKED))) and s.book==BOOK and s.cls=="Warlord")


def prepare(levels):
    WORK.mkdir(parents=True,exist_ok=True)
    sourcespell_to_engine()
    world=readzip(MAIN/"production/world.json.gz")
    for n,rule in assets("spell").items():
        row={"level":rule["level"],"conc":any(v.get("concentration",False) for v in rule.get("duration",[])),
             "ritual":bool(rule.get("meta",{}).get("ritual")),"time":rule["time"][0],
             "source":BOOK,"material":rule.get("components",{}).get("m")}
        previous=world["spells"].get(n,{**row,"officialBase":False})
        world["spells"][n]={**previous,"permissionBooks":{**previous.get("permissionBooks",{}),BOOK:row}}
    writezip(WORK/"world.json.gz",world)
    write_bytes(WORK/"targets.json",(MAIN/"production/targets.json").read_bytes())
    evidence=[]
    for lv in levels:
        source=MAIN/"production"/f"level-{lv}.json.gz";raw=readzip(source)
        keys=targets(raw);small=compact_cards(source,["Ref",*CORE])
        index={stable(v):i for i,v in enumerate(small["profiles"])}
        for key in keys:
            who=key.removesuffix(LINKED);linked=key!=who;blocks=[]
            for win,window in enumerate(WINDOWS):
                supplies=[]
                for stock in PRIMARY:
                    dist=Counter()
                    for weight,initial in choices(who,lv,linked):
                        c=replace(initial,window=window,stock=stock)
                        value=raw_profile(c)
                        value["publication"]["warlordPack"]=c.pack_data
                        value["publication"]["weapon"]=weapons(c)
                        value=normalize_profile(annotate_profile(value,win),"on")
                        coords=stable(value)
                        if coords not in index:
                            index[coords]=len(small["profiles"]);small["profiles"].append(value)
                        dist[index[coords]]+=weight
                        if not win and stock==PRIMARY[0]:
                            evidence.append((key,lv,c.presence,c.source_feat or "保留ASI",c.kit,weight,*value["stat"],value["ac"],value["dc"]))
                    if abs(sum(dist.values())-1)>1e-8:raise ValueError(("paid Warlord weights",key,lv))
                    supplies.append([[[ix],p] for ix,p in dist.items()])
                blocks.append(supplies)
            small["families"][key]=blocks
        writezip(WORK/f"level-{lv}.json.gz",small)
        print(lv,len(keys),len(small["profiles"]),flush=True)
    write((WORK/"paid-cards.csv").resolve(),["身份","等级","Presence","四级选择","持械","份额","STR调整","DEX调整","CON调整","INT调整","WIS调整","CHA调整","无外配AC","DC"],evidence)


def alter(path,before,after):
    text=path.read_text("utf8")
    if text.count(before)!=1:raise ValueError(("unexpected source patch site",path.name,before[:90]))
    write_bytes(path,text.replace(before,after).encode("utf8"))


def build_engine():
    original=MAIN/"engines"/BASE_ENGINE
    base=json.loads((MAIN/"manifests"/(BASE_ENGINE+".json")).read_text("utf8"))
    runtime=WORK/"engine"
    for name,h in base.items():
        path=runtime/name;path.parent.mkdir(parents=True,exist_ok=True)
        if digest(original/name)!=h:raise ValueError(("parent event source",name))
        write_bytes(path,(original/name).read_bytes())
    target=runtime/"published-coverage"
    write_bytes(target/"warlord_pack_actions.mjs",(HERE/"warlord_pack_actions.mjs").read_bytes())
    war=target/"warlord_runtime.mjs"
    alter(war,"export function beforeAction(day,i,foes,near,opt={}){",
          "import * as pack316 from './warlord_pack_actions.mjs';\nexport function beforeAction(day,i,foes,near,opt={}){")
    alter(war,"  if(wishToGrant){",
          "  if(pack316.attackHelp(day,i,e,near,{members:ids,preview,ctx:opt}))return (p.atts??1)<=1;\n  if(wishToGrant){")
    alter(war,"  const g=a.special.ktGrant;", "  if(a.special.packReplace&&!ctx.extra){r.extraAttacks--;a.special.packReplace=false;}\n  const g=a.special.ktGrant;")
    alter(war,"  const a=day.party[i],g=a.special.ktCall;","  const a=day.party[i],g=a.special.ktCall,packEdge=pack316.firstRoll(a,e);")
    alter(war,"  return 0;\n}\nfunction bestHealPatient","  return packEdge;\n}\nfunction bestHealPatient")
    actions=runtime/"tier-adventure-days/trial/actions.mjs"
    alter(actions,"export class Day {","import * as pack316 from '../../published-coverage/warlord_pack_actions.mjs';\nexport class Day {")
    alter(actions,"if(dash>=dist&&n===1){",
          """if(n===1&&dash<dist&&dash+5>=dist&&typeof this.geometry?.distance==='function'){
        for(const j of living)if(j!==i&&pack316.leavingReach(this.party[j],a,{distance:this.geometry.distance(i,j),needs:dist,walk:dash})){
          this.assigned(j,job);return true;
        }
      }
      if(dash>=dist&&n===1){""")
    fields=runtime/"tier-adventure-days/field-trial/jobs.mjs"
    alter(fields,"const solo=[0],attr=",
          "import * as pack316 from '../../published-coverage/warlord_pack_actions.mjs';\nconst solo=[0],attr=")
    alter(fields,"const arrived=granted.filter(r=>30+r.feet>=dist).length/3;",
          "const arrived=pack316.arrival(a,legs,granted,dist);")
    # The four DEX field hazards are areas. Proximity to the Warlord alone
    # reveals neither a safe adjacent tile nor a separate targeted DEX effect.
    # Other encounter cards may supply either field explicitly.
    alter(fields,"const inspiration=!dry&&a.inspire>0&&j<(prep?2:1);",
          """const cover=pack316.getDown(a,{member:j},{ability:q.attr,distance:dist,targeted:q.targeted===true,edgeDistance:q.edgeDistance?.[j]??Infinity});
    if(cover==='outside'){good++;continue;}
    if(cover==='interpose'){
      const success=save(d,1,q.dc,a),damage=dice.sum(...q.saveDice);
      a.hit(success?Math.floor(damage/2):damage,dice);warEdges[j]=true;
    }
    const inspiration=!dry&&a.inspire>0&&j<(prep?2:1);""")
    physical=runtime/"tier-adventure-days/trial/combat.mjs"
    # The shield bearer can throw their prepared dagger within its long range.
    # The mixed crew retains its normal enchantment/attack setup for every other class.
    alter(physical,"if(printed?.packTactics&&ally&&near)edge++;",
          """if(p.publication?.warlordPack?.kit==='shield'&&!near&&printed?.thrown){
      const gap=day.combatReach??60;if(gap>printed.longRange)return;if(gap>printed.range)edge--;
    }
    if(printed?.packTactics&&ally&&near)edge++;""")
    alter(physical,"    if(used){if(wl.isWarlord(a))",
          """    if(!used&&a.special.packReplace){
      physical(day,i,foes[0],near,opt);
      wl.endAction(day,i,foes,near,{attack:attackRoll,damage:reduceHP},opt);day.assigned(i,'combat');return;
    }
    if(used){if(wl.isWarlord(a))""")
    # The single-target spell and the Fear cone draw on one leadership pool.
    # A frightened target still acts and repeats its save after its turn.
    alter(war,"has(a,'Supernatural Dread')&&spell==='Cause Fear'",
          "has(a,'Supernatural Dread')&&(spell==='Cause Fear'||spell==='Frighten'&&a.p.publication?.warlordPack)")
    alter(physical,"  if(wl.isWarlord(a)&&(day.combatReach??30)<=30&&relevant.length>=2){",
          """  if(a.p.publication?.warlordPack&&wl.isWarlord(a)&&!a.con&&
     (relevant.length===1||(day.combatReach??30)>30||!a.can('Fear'))&&(day.combatReach??30)<=60){
    const legal=relevant.filter(x=>x.sight!==false&&x.m.type!=='object'&&!x.m.condition.includes('frightened')&&!x.fearFrom);
    let cost=null;
    for(let rank=legal.length;rank>=1&&!cost;rank--)cost=a.can('Frighten',rank);
    if(cost){
      a.pay('Frighten',cost);a.con='Frighten';
      for(const opponent of legal.slice(0,cost[1])){
        wl.markTarget(a,opponent,day.combatReach??30);
        let passed=monsterSave(day,opponent,p.dc,4,true,i,'Frighten');
        if(!passed&&opponent.lr){opponent.lr--;usedLegendary(day,opponent);passed=true;}
        if(passed)wl.failedFearFollowup(a,opponent,{passed:true,wis:true,requiresFear:true,fearImmune:false});
        else{opponent.fearFrom=a;opponent.fearSpell='Frighten';opponent.fearUntil=(a.special.ownerTurns??0)+10;
          wl.fearTransition(a,opponent,wl.turnContext(day,i),{mode:'paralyze'});}
      }
      return true;
    }
  }
  if(wl.isWarlord(a)&&(day.combatReach??30)<=30&&relevant.length>=2){""")
    alter(physical,"        if(day.warlordActive)wl.endEnemyTurn(e,o.reach);",
          """        if(e.hp>0&&e.fearSpell==='Frighten'&&holds(e.fearFrom,'Frighten')){
          const owner=day.party.indexOf(e.fearFrom);
          if(owner>=0&&monsterSave(day,e,e.fearFrom.p.dc,4,true,owner,'Frighten')){
            wl.failedFearFollowup(e.fearFrom,e,{passed:true,wis:true,requiresFear:true,fearImmune:false});
            e.fearFrom=null;e.fearSpell='';
          }
        }
        if(day.warlordActive)wl.endEnemyTurn(e,o.reach);""")
    alter(physical,"const warlordDisadvantage=parity.psi.hasForesight(a,day)",
          "const flinched=day.warlordActive&&wl.endFearOrFlinchEdge(e)<0;\n    const warlordDisadvantage=flinched||parity.psi.hasForesight(a,day)")
    files={p.relative_to(runtime).as_posix():digest(p) for p in sorted(runtime.rglob("*")) if p.is_file()}
    stamp=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()[:18]
    write_bytes(WORK/"engine.json",json.dumps({"parent":BASE_ENGINE,"engine":stamp,"files":files},sort_keys=True).encode())
    return stamp


def measure(levels,tasks,workers):
    from run_trial import run
    manifest=json.loads((WORK/"engine.json").read_text("utf8"))
    engine=manifest["engine"];base=TMP/"engines"/engine
    for name,checksum in manifest["files"].items():
        raw=(WORK/"engine"/name)
        if digest(raw)!=checksum:raise ValueError(("Warlord source drift",name))
        dest=base/name;dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.is_file():write_bytes(dest,raw.read_bytes())
        if digest(dest)!=checksum:raise ValueError(("Warlord executable signature",name))
    (TMP/"manifests").mkdir(exist_ok=True)
    write_bytes(TMP/"manifests"/(engine+".json"),json.dumps(manifest["files"],sort_keys=True).encode())
    sample=SimpleNamespace(input=WORK,engine=engine,engine_from="full",label="full",levels=levels,
                           tasks=tasks,regions=["standard"],selection=None,keys=None,parent_study=False,jobs_file=None,
                           controls_only=False,full_harm=False,full_settings=False,workers=workers,n=512,harm=1024,
                           screen=48,barbs_mode="on")
    run(sample)


def controls(lv):
    import legacy_checks as legacy
    from parity_controls import ward_engine,enable_surge_relay
    from parity_probe_cards import install
    install();enable_surge_relay()
    prepared=readzip(WORK/f"level-{lv}.json.gz")
    cohort=sorted({k.removesuffix(LINKED) for k in targets(prepared)})
    source=legacy.counterfactual
    def fixed(key,level,linked):
        return iter(choices(key,level,linked)) if key in cohort else source(key,level,linked)
    old_sig=legacy.signature_panel
    legacy.counterfactual=fixed
    legacy.signature_panel=lambda c:(old_sig(c),getattr(c,"source_feat",""),getattr(c,"kit",""))
    directory=WORK/"controlled";legacy.LEG=ward_engine(directory)
    task=lv,cohort,directory
    legacy.runlevel(task);legacy.guardlevel(task)
    f=directory/"legacy"/f"level-{lv}.json.gz";req=directory/"legacy-in"/f.name
    if not set(prepared["families"])<=set(readzip(f)):raise ValueError(("missing Warlord independent duties",lv))
    write_bytes(f.with_name(f"level-{lv}.receipt.json"),json.dumps({"lv":lv,"parent":BASE_ENGINE,
                "data":digest(WORK/f"level-{lv}.json.gz"),"rules":digest(HERE/"warlord_pack_cards.py"),
                "ward":digest(legacy.LEG/"ward_rolls.mjs"),"input":digest(req),"result":digest(f)},sort_keys=True).encode())


def scope(levels,kinds):
    from library import read
    tasks=[];share={r["人物"] for r in read(HERE/"setting-shares.csv.gz") if float(r["场景内采用率"])>0}
    for lv in levels:
        allkeys=set(targets(readzip(WORK/f"level-{lv}.json.gz")))
        if any(k.removesuffix(LINKED) in share for k in allkeys):raise ValueError("Warlord has a funded local environment")
        for group in ("production","shelves"):
            keys=allkeys & readzip(MAIN/group/f"level-{lv}.json.gz")["families"].keys()
            for kind in kinds:
                file=WORK/"batches/full/standard"/kind/f"level-{lv}.json.gz"
                signed=json.loads(file.with_name(f"level-{lv}.receipt.json").read_text("utf8"))
                if digest(file)!=signed["result"]:raise ValueError(("unsigned Warlord trial",file))
                tasks.extend(dict(env="standard",file=file.relative_to(TMP).as_posix(),group=group,key=k,
                                  kind=kind,lv=lv) for k in sorted(keys))
    engine=json.loads((WORK/"engine.json").read_text("utf8"))
    write_bytes(WORK/"affected.json",json.dumps({"parentEngine":BASE_ENGINE,"engine":engine["engine"],
                "controls":["Ref",*CORE],"tasks":tasks},ensure_ascii=False,sort_keys=True).encode("utf8"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("step",choices=("prepare","engine","measure","controls","scope"))
    p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    p.add_argument("--tasks",nargs="+",choices=("day","field","harm"),default=["harm"])
    p.add_argument("--workers",type=int,default=1)
    a=p.parse_args()
    if a.step=="prepare":prepare(a.levels)
    elif a.step=="engine":print(build_engine())
    elif a.step=="measure":measure(a.levels,a.tasks,a.workers)
    elif a.step=="controls":
        if len(a.levels)==1:controls(a.levels[0])
        else:
            for lv in a.levels:
                subprocess.run([sys.executable,"-X","utf8",__file__,"controls","--levels",str(lv)],check=True)
    else:scope(a.levels,[task+str(j) for task in a.tasks for j in (range(1) if task=="field" else range(2))])
