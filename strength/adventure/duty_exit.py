"""Follow the same three exposed PCs until their last step out of sight."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import fork_courier as courier
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

f = courier.f
EDGES = (19, 24, 42)
SCENES = tuple((x, s, True) for x, s in product(EDGES, ("post", "reach", "press", "relief"))) + (
    (24, "reach", False),
    (24, "relief", False),
)


def patch(files):
    scene = "adventure/ambush.mjs"
    act = "adventure/ambush_turns.mjs"
    f.change(
        files,
        "adventure/picket_board.mjs",
        [
            (
                "let active=false;",
                """let openLane=false;
export const exitLane=on=>{openLane=on;};
for(let y=19;y<=43;y++)for(let x=5;x<=8;x++)put('egress',x,y);
let active=false;""",
            ),
            (
                "export const reset=()=>{active=false;};",
                "export const reset=()=>{active=false;openLane=false;};",
            ),
            (
                "      if(!active&&roads.approach(n)",
                "      if(!openLane&&inside(n)==='egress'||!active&&roads.approach(n)",
            ),
        ],
    )
    f.change(
        files,
        act,
        [
            (
                "    const squad=()=>crew.filter(id=>!hero(id).dead);",
                "    const squad=()=>crew.filter(id=>!out.has(id)&&!hero(id).dead);",
            ),
            (
                "    const up=()=>crew.filter(id=>able(hero(id)));",
                "    const up=()=>crew.filter(id=>!out.has(id)&&able(hero(id)));",
            ),
            (
                "    function second(i,rd){",
                (f.HERE / "duty_exit.js.inc").read_text()
                + "    function second(i,rd){\n      if(fleeing)return getAway(i,rd);",
            ),
            ("      if(!rd||note.stop)return;", "      if(!rd||note.stop||exitState())return;"),
            ("endNow('back');return;", "passageBack();return;"),
            (
                "        if(plan.paid){\n          own(idx,r.id,'Disengage',ref('Goblin Boss')",
                """        if(fleeing&&deal.pursuit==='relief'){
          // A sentry may leave the post for a visible, immediate strike
          // when somebody can keep watching. No pursuit past the map.
          const post=sentries.filter(t=>t!==r&&t.e.hp>0&&board.atPost(pos(t))&&
            dist(here(),pos(t))<=60&&board.line(here(),pos(t),true,true)).map(t=>t.id);
          const inTime=plan.need!==null&&plan.need<=speed;
          const inside=plan.path.every(step=>step.point[1]<=18);
          const leave=post.length>0&&inTime&&inside;
          log('leave-post',{id:r.id,post,inTime,inside,leave,need:plan.need,speed});
          if(!leave)return true;
        }
        if(fleeing&&(deal.pursuit==='post'||deal.pursuit==='reach'&&
             (plan.need===null||plan.need>speed)))return true;
        if(plan.paid){
          own(idx,r.id,'Disengage',ref('Goblin Boss')""",
            ),
            ("reach>(bow?80:30)||!!r.relay&&up()", "reach>(bow?80:30)||(fleeing||!!r.relay)&&up()"),
            (
                "      const melee=reach<=5;\n      if(!melee&&boss",
                "      const melee=reach<=5;\n      if(fleeing&&reach>(boss?120:320))return true;\n      if(!melee&&boss",
            ),
            (
                "      if(!r&&!['withdraw','break-line'].includes(why)){",
                "      if(!r&&!['withdraw','break-line','west-exit'].includes(why)){",
            ),
        ],
    )
    f.change(
        files,
        scene,
        [
            (
                "    if(!['controlled','tend'].includes(state.stop))return 'stop';",
                """    if(state.stop==='out-of-sight'){
      trip.withdrawal=state.breakAway;
      trip.verdict.decision='meet';
      return 'retreat';
    }
    if(!['controlled','tend'].includes(state.stop))return 'stop';""",
            ),
            (
                "  function meet(){",
                """  function waitAtBend(){
    need(trip.withdrawal&&!s.nativeActive,'still in danger');
    if(!mobile().length||!mobile().some(i=>able(actor(i))))return false;
    if(!foot()){
      need(mobile().every(i=>able(actor(i))||actor(i).stable),'unresolved at cover');
      mark('wounded');
      const start=s.now;
      while(!foot()&&s.now<start+4*H+60)wait(s.now+60);
      if(!foot())return false;
      mark('awake');
    }
    return true;
  }
  function meet(){""",
            ),
            ("  function overnight(place){", "  function overnight(place,independent=false){"),
            (
                "    if(rotations.length===5)wait(s.now+2*H);",
                "    if(rotations.length===5&&!independent)wait(s.now+2*H);",
            ),
            (
                "    overnight('junction');\n    const finish=h.party.rests.finish(who);",
                "    overnight('junction',true);\n    const finish=h.party.rests.finish(who);",
            ),
            (
                "    need(d,'return not available');const span=start(who,d);wait(s.now+span);",
                """    need(d,'return not available');const span=start(who,d),leaving=s.now;
    const campEnd=campAt+trip.rests.at(-1).rotations.length*2*H;
    if(campEnd>leaving){
      need(campEnd<leaving+span&&at('bearer2')==='junction','missing night watch');
      wait(campEnd);
      need(at('bearer2')==='junction'&&at(who)==='village','overlapping duty');
    }
    wait(leaving+span);
    trip.meeting.campEnd=campEnd;""",
            ),
            ("    const who=driver,crew=atWork(),campAt=", "    const who=driver,crew=mobile(),campAt="),
            (
                "trip.meeting?.at===s.now&&ids.every(i=>here(i,'junction'))",
                "trip.meeting?.at===s.now&&ids.every(i=>actor(i).dead||here(i,'junction'))",
            ),
            (
                "(permissions.freed||atFoot)?mobile():atWork()",
                "(permissions.freed||atFoot||trip.withdrawal)?mobile():atWork()",
                3,
            ),
            (
                "const seconds=to==='village'||from==='village'?4*H:",
                "const seconds=trip.withdrawal&&from==='threshold'&&to==='junction'?Math.ceil((feet-5*(deal.edge-18))/4.4):to==='village'||from==='village'?4*H:",
            ),
            (
                "    marchTime+=delta;",
                "    if(trip.withdrawal&&from==='threshold'&&to==='junction')delta=6000;\n    marchTime+=delta;",
            ),
            (
                "    if(status==='stop')return stop('response');",
                """    if(status==='stop')return stop('response');
    if(status==='retreat'){
      if(!p.waitAtBend())return stop('aid-at-bend');
      if(!go('junction'))return stop('open-retreat');
      p.meet();return stop('regrouped');
    }""",
            ),
            (
                "mark,waitAtFork,keepAppointment,order:",
                "mark,waitAtFork,keepAppointment,waitAtBend,order:",
            ),
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "const rendezvous=t.player.keepAppointment();",
                "const rendezvous=trip.meeting?null:t.player.keepAppointment();",
            )
        ],
    )


def binding(home, dest):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "external")
    root = dest / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(home / "return", "links").items():
        if not k.startswith("aid-"):
            continue
        loc = home / "return" / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        patch(files)
        codes[k] = seal(root, files).name
    if not (dest / "links.gz").exists():
        record(dest, "links", codes)
    require(load(dest, "links") == codes, "different withdrawal")
    return codes


def groups(home):
    for side, l in product(f.SIDES, (1, 2)):
        key = "aid-" + ("main" if side == "full" else str(l))
        rows = [
            x
            for c in f.APPROACH
            for x in load(home / "return", f"split-{c}-{side}-{l}-aid")
            if x["exit"]["stop"] == "back"
        ]
        yield side, l, key, rows


def run(home, dest, n, limit):
    require(1 <= n <= 16, "workers")
    codes = binding(home, dest)
    for side, l, key, rows in groups(home):
        selected = rows[:limit] if limit else rows
        qs = [
            dict(x["q"], edge=edge, pursuit=policy, assist=assist)
            for edge, policy, assist in SCENES
            for x in selected
        ]
        tag = f"{side}-{l}"
        data = courier.c.launch(dest, tag, codes[key], qs, n)
        print(tag, len(data), sum(bool(y["meeting"]) for y in data), digest(data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
