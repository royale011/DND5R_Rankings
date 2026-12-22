"""Check the cross-encounter rule against the same matched observations at H2, H4 and H6."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import scout_cover as cover
from . import scout_report as previous
from . import scout_runs as road
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
ARMS = ("two", "protect", "press", "front")
TAG = "aid-main"


def patch(files):
    cover.patch(files)
    files["adventure/slot_policy.mjs"] = (HERE / "slot_policy.mjs").read_bytes()
    files[road.TURNS] = (
        b"import {response as assessSlots} from './slot_policy.mjs';\n"
        + files[road.TURNS]
    )
    road.change(
        files,
        road.TURNS,
        [
            (
                "  const observed={turns:[],flight:[],capture:null,clear:null};",
                """  const observed={turns:[],flight:[],capture:null,clear:null,allocation:[]};
  function timedShot(i,enemy,rd,range,section,contacts){
    const a=day.party[i];
    if(a.p.cls!=='Wizard'||range>120||!a.slots[0]||a.slotTurn)return false;
    const cantrip=range<=60&&!!a.can('Ray of Frost',0,{adventureFamily:'cantrip'});
    const n=deal.stockUse;
    const decision=assessSlots(n==='front'?'two':n,a.slots,cantrip,
        {bloodied:enemy.e.hp*2<=enemy.e.m.hp},contacts);
    // Separate stress: a visible animal directly blocks the forward scout.
    // It need not already have landed a bite; this permission is local.
    const front=section==='west'&&enemy===snake&&contacts.length>0;
    if(n==='front'&&front&&decision.reason==='conserve'){
      decision.reason='front';decision.spell='Magic Missile';
    }
    const before=a.slots[0];
    const missile=decision.spell==='Magic Missile'&&cast(i,'Magic Missile',1);
    need(missile===1||(!missile&&decision.spell==='Ray of Frost'),'missile refused');
    observed.allocation.push({at:frame.now,section,round:rd,range,target:enemy.id,front,
        ...decision,before,after:a.slots[0]});
    return missile;
  }""",
            ),
            (
                "      const missile=p.cls==='Wizard'&&d<=120&&cast(i,'Magic Missile',1);",
                """      const missile=p.cls==='Wizard'&&d<=120&&timedShot(i,r,rd,d,'post',
          squad().filter(w=>see(id,spot(w))&&dist(spot(w),pos(r))<=5)
            .map(w=>({down:!hero(w).hp,bloodied:2*hero(w).hp<=hero(w).p.hp})));""",
            ),
            (
                "      const missile=p.cls==='Wizard'&&range<=120&&cast(i,'Magic Missile',1);",
                """      const missile=p.cls==='Wizard'&&range<=120&&timedShot(i,r,rd,range,'west',
          ids.flatMap((w,j)=>{
            const ally=day.party[j];
            if(ally.dead||saved(w)||feet(pc[j],r.xy)>(r===snake?10:5))return [];
            return [{down:!ally.hp,bloodied:2*ally.hp<=ally.p.hp}];
          }));""",
            ),
        ],
    )
    road.change(
        files,
        road.LOG,
        [
            (
                "  return {q,survey:trip.survey,",
                "  return {q,allocation:state.allocation,survey:trip.survey,",
            )
        ],
    )


def read_prior(old):
    head = json.loads((previous.PUBLIC / "evidence.json").read_bytes())
    base = old / "whole" / "together"
    for key, h in load(base, "links").items():
        if key == TAG:
            require(
                h == head["blocks"]["standard/together/aid-main"][2], "foreign approach"
            )
        verify_bundle(base / "programs" / h, h)
    cases = load(old / "carry" / "together", TAG)
    require(
        digest(cases) == head["blocks"]["carry/together/aid-main"][1], "foreign return"
    )
    return cases


def inputs(items, arm):
    require(arm in ARMS, "unknown route")
    return [
        {k: v for k, v in x["q"].items() if k not in ("keepOne", "keepWest")}
        | {"stockUse": arm}
        for x in items
    ]


def changes(row, arm):
    if row["reason"] != "conserve":
        return False
    if arm == "front":
        return bool(row["front"])
    return bool(
        (row["fallen"] or row["wounded"]) and (row["bloodied"] or arm == "press")
    )


def select(records, arm):
    # If one conditional face could differ, rerun the complete opening.
    return {
        (x["q"]["grid"], x["q"]["seed"])
        for x in records
        if any(changes(a, arm) for a in x["allocation"])
    }


def plan(records, items, arm):
    touched = select(records, arm)
    return inputs(
        [x for x in items if (x["q"]["grid"], x["q"]["seed"]) in touched], arm
    )


def run(old, work, n, limit):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "scratch only")
    root = work / ("road-test" if limit else "road")
    whole = read_prior(old)
    items = whole[:limit] if limit else whole
    parent = old / "whole" / "together"
    codes = road.old.edition(parent, root, patch)
    initial = []
    for arm in ARMS:
        qs = inputs(items, arm) if arm == "two" else plan(initial, items, arm)
        print("replay", arm, len(qs), flush=True)
        if not qs:
            continue
        dest = root / arm
        rows = road.old.launch(dest, root, TAG, codes[TAG], qs, n)
        groups = [rows]
        for phase, requests in road.faces(rows).items():
            if requests:
                k = phase + "-main"
                groups.append(road.old.launch(dest, root, k, codes[k], requests, n))
        if arm == "two":
            initial = [r for g in groups for r in g]
    print("road complete", flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
