"""Reorder two causally independent meetings *within* the printed T3 allies day."""
from copy import deepcopy
import gzip
import hashlib
import json
from .core import ROOT,packed,tier
from .store import ReplayRequired

DAY=12
PLACES=("arcane_council","harbour")


def patch(files):
    path="tier-adventure-days/trial/scenes.mjs";text=files[path]
    first=text.index("function allies(d){");last=text.index("\nfunction breach(d)",first)
    original=text[first:last]
    if any(source not in original for source in ("const clue=document(d,all,16)","d.talk(first,17,Number(clue))",
           "identify(d,first,19)","d.overnight()","d.stealth(second,15)||d.talk(second,15)","d.talk(second,18,Number(clue))")):
        raise ValueError("the underlying printed allies day no longer has the same two negotiations")
    branch="""  if(d.w.vectorMeetings){
    const [first,second]=teams(d),clue=document(d,all,16),q=d.w.vectorMeetings;
    let route=false,ships=false,shipCredit=0;
    for(let j=0;j<q.encounters.length;j++){
      const at=q.encounters[j];
      if(at==='arcane_council'){
        const wizards=d.talk(first,17,Number(clue));
        route=wizards||identify(d,first,19);
      }else{
        const harbour=d.stealth(second,15)||d.talk(second,15);
        ships=harbour&&d.talk(second,18,Number(clue));
        shipCredit=Number(ships)*(d.long?.5:1);
      }
      d.w.vectorEvent?.({kind:'encounter',action:at,actor:'whole party',outcome:{clue,route,ships,shipCredit},after:d.party.map(a=>({hp:a.hp,slots:a.slots.slice(),bonus:a.bonus,concentration:a.con}))});
      if(j===0){
        if(q.rest_between==='long')d.overnight();else if(q.rest_between==='short')d.rest('safe');
        else if(q.rest_between==='printed'){if(!clue&&d.policy===3)d.overnight();else d.rest();}
      }
    }
    return out(0,.5*Number(route)+.5*shipCredit,route,ships);
  }
"""
    files[path]=text[:first]+original.replace("function allies(d){","function allies(d){\n"+branch,1)+text[last:]
    return files


def authority(store,key,lv,region,sh,co,opt):
    from .replay import execute,packet
    from .rules import BANNERS
    from .kernel import materialize
    from strength.storage import atomic_bytes
    effective=deepcopy(opt)
    if store.names[key]["class_name"]=="Warlord" and "/KT-CLL" in key:
        effective["before_flags"]=set(BANNERS);effective["flags"]=set(BANNERS)
    rows=store._data(co,key,lv,region,2 if store.current else 0)[0]
    values=[]
    for j in (0,1):
        old=rows[DAY,sh,j];measured={}
        for side in ("before","after"):
            label,q=packet(store,key,lv,region,("mixed","bard")[sh],effective,task="day.12",variant=side,
                           samples=old["n"],screen=48,rep=j,trace_samples=0,cohort=co)
            q["seats"]=["candidate","reference"];q["seed"]=old["seed"]
            signed=hashlib.sha256(packed([materialize(store,label).name,q]).encode()).hexdigest()
            path=ROOT/"tmp/strength-vectors/function-ordered-days"/(signed+".json.gz")
            if path.is_file():
                out=json.loads(gzip.decompress(path.read_bytes()))
                if out["input"]!=signed:raise ValueError(("ordered receipt identity",signed))
                out=out["outcome"]
            else:
                out=execute(store,(label,q))
                path.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(path,gzip.compress(packed({"input":signed,"outcome":out}).encode(),mtime=0))
            x=out["seats"]["candidate"];b=out["seats"]["reference"];gain=100*(x["mean"][0]-b["mean"][0])
            measured[side]={"candidate":x["mean"],"ordinary":b["mean"],"net":gain,"seed":old["seed"],"n":old["n"],"input":signed,"policy":[x["policy"],b["policy"]]}
        if abs(measured["before"]["net"]-old["margin"])>2e-8:
            raise ReplayRequired({"identity":key,"cohort":co,"level":lv,"scene":DAY,"missing":"the exact funded physical subject/replacement partitions of this original sample",
                                  "published":old["margin"],"replay":measured["before"]["net"]})
        values.append(measured)
    return sum(x["after"]["net"] for x in values)/2,values


def scores(store,identity,level,environment,team,opt):
    t=tier(level);mode={"edition":"current"} if store.current else None
    records=store.score_terms(identity,level,environment,team,rules=mode,day_weights=opt["weights"])
    if t!=3:return records,[]
    slot=next(x for x in records if x["term_id"]=="day.12");value=0.;certs=[]
    for term in slot["evidence"]:
        if not term["coefficient"]:continue
        env=term["environment"];who=term["actor"];co=term["cohort"]
        if env!="standard":
            old=store._raw(co,who,level,env,0 if team=="mixed" else 1,2 if store.current else 0)
            value+=term["coefficient"]*old["day.12"]["raw_seat_pp"];continue
        gain,proof=authority(store,who,level,env,0 if team=="mixed" else 1,co,opt)
        term["same_day_ordered_executions"]=[x["after"]["input"] for x in proof]
        certs.append({"actor":who,"cohort":co,"coefficient":term["coefficient"],"confirmations":proof})
        value+=term["coefficient"]*gain
    slot["raw_seat_pp"]=value;slot["contribution_pp"]=slot["default_weight"]*value
    return records,certs
