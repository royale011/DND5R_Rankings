"""1A. Pay for forethought on the trail, never at a retroactive timestamp."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import picket_shade as earlier
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

p = earlier.p
HERE = Path(__file__).parent
PLANS = ("ordinary", "initial", "guide", "habit", "delayed", "steps")


def programmes(prior, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    target = out / "programs"
    target.mkdir(parents=True, exist_ok=True)

    def build(v):
        files = opened(prior / "programs" / v)
        files["adventure/advance_window.mjs"] = (HERE / "advance_window.mjs").read_bytes()
        chapter = "adventure/ambush.mjs"
        combat = "adventure/ambush_turns.mjs"
        change = p.I.trial.ed.change
        script = files[chapter].decode()
        # The physical departure and first hour use the same real clock as
        # the guard post. Splitting a road segment is not another rest.
        left = script.index("  function checkMouth(){")
        right = script.index("    const look=trip.look;", left)
        files[chapter] = (
            "import {trailPlan} from './advance_window.mjs';\n"
            + script[:left]
            + (HERE / "advance_trail.js.inc").read_text()
            + script[right:]
        ).encode()
        change(
            files,
            chapter,
            [
                ("['pit','threshold']", "['pit','trail-break'],['trail-break','threshold']"),
                (
                    "['pit','threshold',21120]",
                    "['pit','trail-break',10560],['trail-break','threshold',10560]",
                ),
                ("feet===21120?4800:", "feet===10560?2400:"),
                (
                    "to==='threshold'&&from==='pit'",
                    "to==='trail-break'||to==='threshold'&&from==='trail-break'",
                ),
                (
                    "here(id,'threshold')&&held(striker)===id&&held(id+'-tinderbox')===id&&!trip.look",
                    "['junction','trail-break'].includes(at(id))&&here(id,at(id))&&held(striker)===id&&held(id+'-tinderbox')===id&&!trip.look",
                ),
                ("ctx=>{trip.caveLamp.covered=ctx.now;});", "ctx=>{preparations.at(-1).closed=ctx.now;});"),
                ("depart,checkMouth,meet,", "depart,prepareTrail,checkMouth,meet,"),
                (
                    "    if(!p.processCaptive('depart'))return stop('no-tool');",
                    "    if(!p.processCaptive('depart'))return stop('no-tool');\n    p.prepareTrail('junction');",
                ),
                (
                    "    if(!go('threshold')||!p.processCaptive('threshold'))return stop('approach-open');",
                    """    if(!go('trail-break'))return stop('trail-break');
    p.prepareTrail('trail-break');
    if(!go('threshold')||!p.processCaptive('threshold'))return stop('approach-open');""",
                ),
            ],
        )
        change(
            files,
            combat,
            [
                (
                    "    need(lightUntil()>now+6*limit,'light will not last');",
                    "    need(deal.shaded==='covered','unexpected lamp');",
                ),
                (
                    "      if(i!==1||lamp)return;",
                    """      if(i!==1||lamp||lightUntil()<=frame.now)return;
      if(deal.forethought==='delayed'&&![...known.keys()].some(k=>k.startsWith('cleric/')))return;""",
                ),
                (
                    "return lamp&&dist(spot(lamp),p)<=40;",
                    "return lamp&&frame.now<litTo&&dist(spot(lamp),p)<=40;",
                ),
                (
                    "let lamp=deal.shaded==='alarm'?'cleric':null,continuing=false,recall=false;",
                    "let lamp=null,litTo=lightUntil(),continuing=false,recall=false;",
                ),
                (
                    "lamp=id;own(i,id,'Light',ref('Light'),()=>{log('lit',{id,point:spot(id)});",
                    "lamp=id;litTo=frame.now+3600;own(i,id,'Light',ref('Light'),()=>{log('lit',{id,point:spot(id)});",
                ),
            ],
        )
        return seal(target, files).name

    codes = {k: build(v) for k, v in load(prior, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "program change")
    return codes


def batches():
    return product(PLANS, earlier.early.LOCATIONS, p.I.SIDES)


def queries(plan, case, team):
    require((plan, case, team) in batches(), "bad grouping")
    return [
        dict(q, forethought=plan, entry="stairs" if plan == "steps" else "answer")
        for q in earlier.select("covered", case, team)
    ]


def run(prior, out, n, arms):
    require(1 <= n <= 16, "physical")
    codes = programmes(prior, out)
    for plan, case, team in batches():
        if arms and plan not in arms:
            continue
        key = f"{plan}-{case}-{team}"
        qs = queries(plan, case, team)
        if not (out / (key + ".gz")).exists():
            data = p.I.j.stage.ed.ed.grid.play(out, codes, qs, team, n)
            record(out, key, data)
        rows = load(out, key)
        require([x["q"] for x in rows] == qs, "wrong inputs")
        print(
            key, len(rows), sum(x["look"]["light"] > x["look"]["at"] for x in rows), digest(rows), flush=True
        )
    for k in codes.values():
        verify_bundle(out / "programs" / k, k)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
