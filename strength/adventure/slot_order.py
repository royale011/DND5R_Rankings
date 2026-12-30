"""Optional public turn sequence. Publish only actors already confronting the snake."""

import sys
from pathlib import Path

from . import slot_intervene as once
from . import slot_road as baseline
from .chain_catalog import require


def patch(files):
    once.patch(files)
    change = baseline.road.change
    change(
        files,
        "runtime/standard/tier-adventure-days/trial/combat.mjs",
        [
            (
                "    let ordinal=0;\n    for(const [index] of order){",
                """    if(o.publicSlope)o.publicSlope(order.map(pair=>pair[0]).filter(i=>i<4||i===16));
    let ordinal=0;
    for(const [index] of order){""",
            )
        ],
    )
    change(
        files,
        baseline.road.TURNS,
        [
            (
                "  function timedShot(i,enemy,rd,range,section,contacts){",
                """  let answerWindow=null;
  function timedShot(i,enemy,rd,range,section,contacts){""",
            ),
            (
                "    if(front&&decision.wounded>0&&decision.reason==='conserve'&&",
                """    const forecast=front&&decision.wounded>0&&decision.reason==='conserve'&&
      !observed.allocation.some(x=>x.reason==='front')?answerWindow():null;
    if(forecast&&!forecast.ready.length&&""",
            ),
            ("target:enemy.id,front,", "target:enemy.id,front,forecast,"),
            (
                "    function hazard(i,n,why){",
                """    let lineup=null;
    answerWindow=()=>{
      need(lineup?.length===5&&lineup.includes(0)&&lineup.includes(16),'no announced order');
      const queue=lineup.concat(lineup).slice(lineup.indexOf(0)+1);
      const before=queue.slice(0,queue.indexOf(16));
      const canRespond=before.map(j=>{
        const t=day.party[j],range=feet(pc[j],snake.xy);
        const free=able(t)&&!saved(ids[j])&&pc[j][1]<12;
        const heal=ids.some((id,k)=>!saved(id)&&!day.party[k].hp&&!day.party[k].dead&&feet(pc[j],pc[k])<=60);
        const name=['','Sacred Flame','Eldritch Blast','Shortbow'][j];
        const cost=j===3?held('Shortbow')===ids[j]&&held('Arrows (20)')===ids[j]&&stock.arrows>0:
           !!t.can(name,0,{adventureFamily:'cantrip'});
        const limit=[0,60,120,80][j];
        return {seat:j,free,heal,cost,name,range,limit};
      });
      return {lineup:lineup.slice(),canRespond,ready:canRespond.filter(t=>t.free&&!t.heal&&t.cost&&t.range<=t.limit).map(t=>t.seat)};
    };
    function hazard(i,n,why){""",
            ),
            (
                "        denInit(kind,i){\n          need(!quietRoad,",
                """        publicSlope(order){lineup=order;},
        denInit(kind,i){
          need(!quietRoad,""",
            ),
        ],
    )


def run(old, root, n):
    where = root / "ordered"
    codes = baseline.road.old.edition(old / "whole/together", where, patch)
    qs = inputs(root, old)
    xs = baseline.road.old.launch(
        where, where, baseline.TAG, codes[baseline.TAG], qs, n
    )
    for phase, requests in baseline.road.faces(xs).items():
        if requests:
            tag = phase + "-main"
            baseline.road.old.launch(where, where, tag, codes[tag], requests, n)


def inputs(root, old):
    return [dict(x, stockUse="ordered") for x in once.enrolled(root, old)]


def check(t):
    f = t["forecast"]
    order = f["lineup"]
    require(sorted(order) == [0, 1, 2, 3, 16], "not the announced combatants")
    steps = (order + order)[order.index(0) + 1 :]
    require(
        steps[: steps.index(16)] == [z["seat"] for z in f["canRespond"]],
        "later than the bite",
    )
    ready = []
    for z in f["canRespond"]:
        require(
            (z["name"], z["limit"])
            == {
                1: ("Sacred Flame", 60),
                2: ("Eldritch Blast", 120),
                3: ("Shortbow", 80),
            }[z["seat"]],
            "invalid option",
        )
        if z["cost"] and z["free"] and not z["heal"] and z["range"] <= z["limit"]:
            ready.append(z["seat"])
    require(f["ready"] == ready, "unavailable relief")
    return not ready


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
