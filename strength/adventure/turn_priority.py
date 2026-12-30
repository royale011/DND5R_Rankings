"""A bounded public-order tie check. Test the first funded choice with two fallen PCs."""

import sys
from pathlib import Path

from . import turn_capture as trial
from .ritual_trials import load


def patch(files):
    # Public *party* initiative only. The priority service receives no
    # monster, hidden death-save totals, later turns, or rescue outcome.
    trial.change(
        files,
        trial.COMBAT,
        [
            (
                "    let ordinal=0;\n    for(const [index] of order){",
                """    o.tellParty?.(order.map(x=>x[0]).filter(k=>k<4));
    let ordinal=0;
    for(const [index] of order){""",
            )
        ],
    )
    trial.change(
        files,
        trial.TURNS,
        [
            (
                "  const observed={turns:[],flight:[],capture:null,clear:null,allocation:[]};",
                """  const observed={turns:[],flight:[],capture:null,clear:null,allocation:[],triage:null};
  let partyOrder=[],observedRoom=null;
  function tellParty(list){partyOrder=list;}
  function nextPatient(original,candidates){
    if(!original||original==='guide'||observed.triage||candidates.length<2)return original;
    const healer=day.party[1];
    if(!healer.bonus||!healer.can('Healing Word',1,{adventureFamily:'slot'}))return original;
    need(candidates.includes(original)&&partyOrder.includes(1),'eligible priest and patient');
    const start=partyOrder.indexOf(1)+1;
    const following=partyOrder.slice(start).concat(partyOrder.slice(0,start-1)).map(i=>ids[i]);
    const choice=following.find(k=>candidates.includes(k));
    need(choice&&candidates.every(k=>following.includes(k)),'unobserved initiative');
    observed.triage={original,choice,candidates,following,at:frame.now,round:frame.boundary.round,
      ordinal:frame.boundary.ordinal,room:observedRoom};
    return choice;
  }""",
            ),
            (
                "    traceEntry(day,which);",
                "    observedRoom=which;traceEntry(day,which);",
            ),
            (
                "      const patient=patients.find(r=>r.id===target);",
                """      const picked=current==='h6'?nextPatient(target,patients.filter(r=>ids.includes(r.id)&&!r.t.dead&&r.t.hp===0&&distance(pc[i],r.xy)<=60).map(r=>r.id)):target;
      const patient=patients.find(r=>r.id===picked);""",
            ),
            (
                "        const victim=ids.findIndex((k,j)=>arrived.has(k)&&day.party[j].hp===0&&!day.party[j].dead&&range(pc[j],pc[i])<=60);",
                """        const needs=ids.filter((k,j)=>arrived.has(k)&&day.party[j].hp===0&&!day.party[j].dead&&range(pc[j],pc[i])<=60);
        const victim=ids.indexOf(nextPatient(needs[0],needs));""",
            ),
            (
                "        const target=best(fallen().filter(k=>dist(spot(id),spot(k))<=60&&see(id,spot(k))));",
                """        const needs=fallen().filter(k=>dist(spot(id),spot(k))<=60&&see(id,spot(k)));
        const target=nextPatient(best(needs),needs);""",
            ),
            (
                "        const patient=pick(fallen().filter(m=>shotDistance(pc[i],pc[ids.indexOf(m.id)])<=60));",
                """        const needs=fallen().filter(m=>shotDistance(pc[i],pc[ids.indexOf(m.id)])<=60);
        const chosen=nextPatient(pick(needs)?.id,needs.map(m=>m.id));
        const patient=needs.find(m=>m.id===chosen);""",
            ),
            (
                "      const patient=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&feet(pc[i],pc[j])<=60);",
                """      const needs=pcOrder.filter(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&feet(pc[i],pc[j])<=60);
      const patient=i===1&&needs.length?ids.indexOf(nextPatient(ids[needs[0]],needs.map(j=>ids[j]))):needs[0];""",
            ),
        ],
    )
    h = trial.TURNS
    old = b"dispatch:{deathRoll,sceneInitiative:true"
    if files[h].count(old) != 4:
        raise ValueError("missing encounter")
    files[h] = files[h].replace(
        old, b"dispatch:{tellParty,deathRoll,sceneInitiative:true"
    )
    trial.change(
        files,
        trial.LOG,
        [("  return {q,turnLedger:", "  return {q,triage:state.triage,turnLedger:")],
    )


def inputs(root):
    return [x["q"] for x in load(root / "run/two", trial.TAG)]


def bind(root):
    return trial.old.road.old.edition(root / "run/two", root / "priority", patch)


def run(root, n):
    codes = bind(root)
    folder = root / "priority"
    xs = trial.panel(folder, trial.TAG, codes[trial.TAG], inputs(root), n)
    for phase, questions in trial.old.road.faces(xs).items():
        if questions:
            trial.panel(folder, phase + "-main", codes[phase + "-main"], questions, n)
    print("priority done", flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
