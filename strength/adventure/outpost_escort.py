"""Second-stage option when the Warlock has two slots and three travellers."""

import json
from pathlib import Path

from . import outpost_entry as gate
from . import outpost_relief as relief
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import encode, verify_bundle

LAB = gate.LAB


def edition(parent):
    files = LAB.base.files(relief.edition(parent, "available"))
    install(
        files,
        "workshop.mjs",
        [
            (
                "  const afterCare=cast(",
                """  const lone='cleric'; // role occupied by Fighter or Barbarian
  let step=0;
  const screen=cast('walking-screen','Invisibility',o=>readyPost(o.actorId)&&o.actorId==='warlock'&&
      zone(lone)===port&&zone(o.actorId)===port&&able(lone)?[lone]:[],()=>({ok:true,apply:true}),
    ctx=>post.push([clock(),ctx.actionId,ctx.actorId,'escort',lone,ctx.attempt.rank]));
  const walk={...baseAdapter('rally-walk',null),propose(o){return o.actorId===lone&&readyPost(lone)&&active===lone&&
    zone(lone)===port&&step<110?[{from:step}]:[];},precheck(o,d){
      need(this.propose(o)[0]?.from===d.from,'lost walk');return {channel:'movement',duration:0,payment:null};},
    resolve(){const feet=Math.min(member(lone).actor.p.speed,110-step);
      return {ok:true,apply:true,payload:{feet},effects:step+feet===110?[{kind:'transfer',mode:'movement',
        edgeId:'route-to-11a',ids:[lone],from:port,to:north,capacity:1,loads:[{id:lone,units:1}]}]:[]};},
    apply(ctx,d){step+=d.payload.feet;}};
  const hideEscort={...baseAdapter('rally-hide','Hide'),propose:o=>o.actorId===lone&&readyPost(lone)&&
    zone(lone)===port&&openMain(lone)?[{}]:[],precheck(){need(openMain(lone),'occupied');
      return {channel:'main',duration:0,payment:null};},resolve:()=>({ok:true})};
  const afterCare=cast(""",
            ),
            (
                "    const casters=initial.filter(",
                """    need(helper.actor.slots[4]===2 && able(lone) && !able('wizard'),'different starting state');
    begin('warlock');need(pay('warlock',offer('warlock','walking-screen',lone)),'unpaid escort');end();
    const hidden=member(lone).actor.p;
    log.hide=[];log.walk=[];
    for(let trial=0;trial<100;trial++){
      begin(lone);
      const h=view(lone).attempts.find(o=>o.adapterId==='rally-hide');
      need(pay(lone,h),'no Hide');end();
      const before=hidden.mod.Stealth;
      const face=die(seed,20,'return-hide',trial);
      need(!hidden.adv.Stealth && !binding.stock[lone].armor?.startsWith('Plate') && (hidden.floor.Stealth??1)===1,'different check');
      log.hide.push([clock(),face,before]);
      if(face+before>=15)break;
      session.advanceTo(clock()+6);
    }
    need(log.hide.at(-1)[1]+hidden.mod.Stealth>=15,'no legal crossing');
    session.advanceTo(clock()+6);
    const casters=initial.filter(""",
            ),
            (
                "    log.after=where();",
                """    while(step<110){
      if(step>0)session.advanceTo(clock()+6);
      begin(lone);
      const move=view(lone).attempts.find(o=>o.adapterId==='rally-walk');
      const prior=step;
      need(pay(lone,move),'lost movement');end();
      log.walk.push([clock(),prior,step]);
    }
    need(clock()<post[0][0]+3600,'expired cover');
    log.after=where();""",
            ),
            (
                "adapters:[...member('warlock').magicalCunning.adapters,",
                "adapters:[hideEscort,walk,screen,...member('warlock').magicalCunning.adapters,",
            ),
            (
                "edges:additions.edges??[]",
                "edges:[...(additions.edges??[]),{id:'route-to-11a',from:port,to:north,feet:110,sourceRef:REF}]",
            ),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def run(root, out, workers):
    require(
        not root.is_relative_to(ROOT)
        and not out.exists()
        and not out.is_relative_to(ROOT),
        "external only",
    )
    out.mkdir()
    proof = json.loads((root / "entry/complete.json").read_bytes())
    from . import outpost_deadline

    late = json.loads((root / "after/complete.json").read_bytes())
    late_actors = {k: v for k, v, _ in late["records"]}
    registry = json.loads((root / "rescue/rescues.json").read_bytes())
    caller = LAB.base.seal(out, gate.driver()) / "driver.mjs"
    later = LAB.base.seal(out, outpost_deadline.driver()) / "driver.mjs"
    cases = []
    for label, name, history, _, group in registry["rows"]:
        req = [r["q"] for r in group if r["end"][2][7][-1] == 0]
        if label not in ("entry", "after") or history != "available" or not req:
            continue
        parent = (
            root
            / "all/bases/workshop_exit"
            / (late_actors if label == "after" else proof["actors"])[req[0]["who"]]
        )
        verify_bundle(parent, parent.name)
        v = edition(parent)
        data = gate.expedition.execute(
            later if label == "after" else caller, v, req, workers
        )
        cases.append([label, name, v.name, data])
    write(
        out / "escort.json",
        encode(
            {
                "rankEligible": False,
                "entry": caller.parent.name,
                "late": later.parent.name,
                "runs": cases,
            }
        ),
    )
    print(len(cases), sum(len(r) for _, _, _, r in cases))


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers)
