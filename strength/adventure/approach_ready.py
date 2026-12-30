"""A readied touch cure is paid now, even when the trigger never arrives."""

import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_response as step
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

I = step.I
HERE = Path(__file__).parent
SOURCES = {
    "Ready": ("actions.json", "/action/35"),
    "Cure Wounds": ("spells/spells-xphb.json", "/spell/86"),
    "Concentration": ("conditionsdiseases.json", "/status/2"),
}


def build(work, parent):
    work.mkdir(exist_ok=True, parents=True)
    files = opened(parent)
    step.post.main.ed.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            ("const aid=deal.response==='aid';", "const aid=['aid','ready'].includes(deal.response);"),
            (
                "    function respond(_,i){",
                (HERE / "approach_ready.js.inc").read_text() + "    function respond(_,i){",
            ),
            (
                "      const patient=aid&&pick(fallen()",
                "      if(deal.response==='ready'&&i===1&&prepare(a))return true;\n      const patient=aid&&pick(fallen()",
            ),
            (
                "      return true;\n    }\n    return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),\n          canSeeAttacker:()=>true,certify:()=>true},",
                """      afterShot(id,observedPost.shots.at(-1).amount,r.id);
      return true;
    }
    return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),
          canSeeAttacker:()=>true,certify:()=>true},""",
            ),
        ],
    )
    return seal(work, files)


def programs(source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    codes = {
        k: build(out / "programs", source / "programs" / v).name for k, v in load(source, "links").items()
    }
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "changed treatment")
    else:
        record(out, "links", codes)
    return codes


def run(source, out, n):
    require(1 <= n <= 16, "physical cores")
    codes = programs(source, out)
    for arm, side in product(("wade", "scout"), I.SIDES):
        qs = [dict(q, response="ready") for q in step.post.queries(side, arm)]
        name = arm + "-" + side
        if not (out / (name + ".gz")).exists():
            batch = I.j.stage.ed.ed.grid.play(out, codes, qs, side, n)
            record(out, name, batch)
        batch = load(out, name)
        require([r["q"] for r in batch] == qs, "incorrect activation")
        print(
            name, len(batch), Counter(x["contact"].get("ready", {}).get("outcome") for x in batch), flush=True
        )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
