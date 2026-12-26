"""Follow the observed key holder after a call. Change the casualty rolls separately."""

import json
import sys
from pathlib import Path

from . import cloud_trial as trial
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "c6be32263acd347e79fc739d2e157e8f5ece7fab1efaba37c3a4589061035dab"
POLICY = "doomvault_approach_policy.mjs"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = trial.build(root)
    require(p.name == PARENT, "stale parent")
    f = opened(p)
    # Keep the ordinary caster-gate policy, but let a different living bearer do the work.
    policy = f[POLICY].decode()
    reader = policy[policy.index("export function survivor(") :]
    book = reader[reader.index("  const told=false,lastCourtHostile=false;") :]
    book = book[: book.index("  if(!march(p,['area31','g31-rim']")]
    supplement = (
        """
export function afterCall(p,options,leader){
  const view=()=>p.view(leader);
  const observed=g=>view().visible.assessed.find(([person])=>person===g)?.[1];
  if(!view().own.state.hp||where(p,leader)!=='stone32'||!view().visible.held.includes(key))return 'no witness at stone';
  if(observed('cleric')!=='dead')return 'unverified casualty';
  if(!walkTo(p,leader,'area32'))return 'cannot collect group';
  const crew=party.filter(i=>observed(i)!=='dead');
  if(!crew.every(i=>where(p,i)==='area32'&&p.view(i).own.state.hp))return 'unready group';
  if(view().visible.enemies.some(z=>!z.down))return 'not sheltered';
  options.check('depart survivors');
  if(!march(p,['area32','area31'],crew))return 'cannot reach witness';
  if(!view().visible.laboratoryCeasefire||view().visible.enemies.some(z=>!z.down))return 'unsafe witness';
  const awake=()=>view().visible.people.some(z=>z.id==='kelson'&&z.conscious);
  if(!awake()){
    if(!view().visible.people.some(e=>e.id==='kelson'&&!e.conscious))return 'absent witness';
    const result=p.lookout(leader,false);
    if(result!=='update')return result;
  }
  if(!awake())return 'witness down';
  options.check('speaker after call');
"""
        + book
        + """
  if(!march(p,['area31','g31-rim'],crew))return 'black gate approach';
  return null;
}
"""
    )
    f[POLICY] = (policy + supplement).encode()
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "return !cloudStarted&&area(id)==='32'",
                "return !opt.fireOnly&&!cloudStarted&&area(id)==='32'",
            ),
        ],
    )
    change(
        f,
        "doomvault.mjs",
        [
            (
                "a.deathSave(lane('save-at-zero',id));",
                """const local=proposal.fresh && clock()>=14436 && area(id)==='32';
        a.deathSave(local?lane('west-collapse',id,clock()-14436):lane('save-at-zero',id));
        if(local)notes('fog-death-save',{id,before,after:health(id)});""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = trial.driver().replace(
        "const {survivor,fallenWindow", "const {afterCall,survivor,fallenWindow"
    )
    s = s.replace(
        "proposal:{origin:q.origin",
        "proposal:{fireOnly:q.fireOnly,fresh:q.fresh,origin:q.origin",
    )
    s = s.replace(
        "if(!phase.stop&&kind!=='solo'){",
        "if(!phase.stop&&kind!=='solo'&&p.view(C).own.state.hp){",
    )
    s = s.replace(
        "if(watcher.visible.people.some(",
        "if(watcher.own.state.hp&&watcher.visible.people.some(",
    )
    s = s.replace(
        "if(current().own.state.hp<=worst&&p.view(C).visible.people.some(",
        "if(current().own.state.hp<=worst&&p.view(C).own.state.hp&&p.view(C).visible.people.some(",
    )
    s = s.replace(
        "if(id===A&&carries(p.view(A),key))",
        "if(id===A&&W!==A&&carries(p.view(A),key))",
    )
    s = s.replace("if(id===A){\n    if(kind===", "if(id===A&&W!==A){\n    if(kind===")
    pos = s.index(" if(stop==='requested' && p.view('rogue')")
    s = (
        s[:pos]
        + """
 const sender=['wizard','warlock','rogue'].find(i=>{
   const a=p.view(i);
   return a.own.state.hp&&a.visible.at==='stone32'&&a.visible.held.includes(key)&&
     a.visible.assessed.some(([g,s])=>g==='cleric'&&s==='dead');
 });
 if(stop==='requested'&&sender){
   check('call heard');
   stop=afterCall(p,{check,clockwise:q.seed%2===0},sender);
   if(!stop){
     check('gate after call');
     if(!gateWork(p,'g31',q.kind,phases,sender))stop='first rim';
     else if(!returnToOutpost(p,sender))stop='outpost';
     else if(!gateWork(p,'g33',q.kind,phases,sender))stop='second rim';
     else stop=deliverRoute(p,sender);
   }
 }else """
        + s[pos:]
    )
    require(
        "const {afterCall," in s and s.count("W!==A") == 2 and "fresh:q.fresh" in s,
        "lineage changed",
    )
    return s


def cases(root, inputs):
    """Repeat the same 14 contacts for both spells. No call or death required for inclusion."""
    for q in trial.cases(inputs):
        if q["feature"] != "plain" or q["origin"] != "middle":
            continue
        old = json.loads((root / "cloud" / (digest(q) + ".json")).read_bytes())
        if not any(e["kind"] == "fog-open" for e in old["fog"]):
            continue
        for fire in (False, True):
            for fresh in (False, True):
                yield q | {"fresh": fresh, "fireOnly": fire}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root,
        int(sys.argv[2]),
        p,
        driver(),
        "survive",
        list(cases(root, rejoin.frozen())),
    )
