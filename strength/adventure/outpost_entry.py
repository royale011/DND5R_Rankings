"""Is the delay safer outside a closed door? All branches pay the same five-round clock."""

import argparse
import json
from pathlib import Path

from . import outpost_trials as expedition
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = expedition.LAB
STARTS = (48319001, 49133001)
PLANS = ("now", "inside", "one", "two")
SUBJECTS = ("Cleric", "Ref", "Paladin", "Wizard", "Fighter", "Barbarian")


def actor(parent):
    files = LAB.base.files(parent)
    address = files["session.mjs"].decode().split("../")[1].split("/")[0]
    require(address.isalnum() and len(address) == 64, "session pointer")
    verify_bundle(parent.parent / address, address)
    files["session.mjs"] = (parent.parent / address / "session.mjs").read_bytes()
    install(
        files,
        "session.mjs",
        [("['13','11c'].includes(e.to)", "['vestibule','11c'].includes(e.to)")],
    )
    install(
        files,
        "workshop.mjs",
        [
            ("openWorkshop({route11,seed=1,", "openWorkshop({hold,route11,seed=1,"),
            (
                "roster.every(id=>['13','11c'].includes(positions[id]))",
                "roster.every(id=>positions[id]===(id==='rogue'?'11c':'vestibule'))",
            ),
            ("exit=extend?.({route11,", "exit=extend?.({hold,route11,"),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "  let aid=null,",
                """  const entry={id:'open13',from:'vestibule',to:'13',feet:10,sourceRef:project};
  edges.push(entry);
  let opened=false;
  let aid=null,""",
            ),
            (
                "    const targets=visible(id),out=[];",
                """    if(!opened)return [{move:'wait'}];
    const targets=visible(id),out=[];""",
            ),
            (
                "    const fast=simple(",
                """    const ingress=simple('cross-door','movement','movement',o=>
      live() && o.actorId===c.active && at(c.active)==='vestibule' && round===c.hold &&
      able(c.active) && left>=entry.feet ? [{to:'13'}] : [],
    ctx=>{
      const id=ctx.actorId;
      need(opened||id==='wizard','expected first entrant');
      logAt('threshold',{id,action:ctx.actionId,opened:!opened,prior:left,used:entry.feet});
      opened=true;left-=entry.feet;
      leg={id,edge:entry};
    });
    const fast=simple(""",
            ),
            (
                "zones:[...passages,SAFE,'11a'],edges,adapters:[fast,",
                "zones:[...passages,SAFE,'11a','vestibule'],edges,adapters:[ingress,fast,",
            ),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    files = expedition.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "  const positions = { wizard: '13', cleric: q.layout === 'near' ? '13' : '11c', warlock: '13', rogue: '11c' };",
                "  const positions = {wizard:'vestibule',cleric:'vestibule',warlock:'vestibule',rogue:'11c'};",
            ),
            ("    route11:q.route11,", "    hold:q.hold,route11:q.route11,"),
            (
                "prefix.doors.push([now(),'13-west','open']);",
                "prefix.doors.push([now(),'13-west','shut']);",
            ),
            (
                "    const choice =\n      q.plan",
                """    if(h.player.view(id).observation.visible.room==='vestibule'){
      if(t.round<q.hold){
        assert.ok(spend(find('life-dodge')));h.end();return;
      }
      assert.ok(spend(find('cross-door')));
      assert.equal(h.player.view(id).observation.visible.room,'13');
    }
    const choice =
      q.plan""",
            ),
            ("['cunning-dash','pc-turn',", "['threshold','cunning-dash','pc-turn',"),
        ],
    )
    return files


def sample(who, plan, mode, n=expedition.N):
    hold = {"now": 0, "inside": 0, "one": 1, "two": 2}[plan]
    base = expedition.queries(
        who, mode, "late", "normal", 1, "clock" if plan == "inside" else "direct"
    )[0]
    return [
        {**base, "gate": plan, "hold": hold, "seed": k + i}
        for k in STARTS
        for i in range(n)
    ]


def run(root, out, workers, pilot=False):
    require(
        not out.exists()
        and not root.is_relative_to(ROOT)
        and not out.is_relative_to(ROOT),
        "new external folder",
    )
    out.mkdir()
    setup = json.loads((root / "design.json").read_bytes())
    entry = LAB.base.seal(out, driver()) / "driver.mjs"
    entries = []
    actors = {}
    for who in SUBJECTS[:1] if pilot else SUBJECTS:
        parent = root / "bases/workshop_exit" / setup["versions"][who]
        verify_bundle(parent, parent.name)
        folder = actor(parent)
        actors[who] = folder.name
        for plan in PLANS:
            requests = [
                q
                for mode in expedition.grid_policy.MODES
                for q in sample(who, plan, mode, 2 if pilot else expedition.N)
            ]
            rows = expedition.execute(entry, folder, requests, workers)
            name = who + "-" + plan
            entries.append([name, digest(rows)])
            write(out / (name + ".jsonl"), LAB.stone_days.lines(rows))
            print(name, len(rows), flush=True)
        verify_bundle(folder, folder.name)
    write(
        out / "complete.json",
        encode(
            {
                "pilot": pilot,
                "rankEligible": False,
                "actors": actors,
                "driver": entry.parent.name,
                "rows": entries,
            }
        ),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--workers", type=int, default=1)
    cli.add_argument("--pilot", action="store_true")
    args = cli.parse_args()
    run(args.root.resolve(), args.out.resolve(), args.workers, args.pilot)
