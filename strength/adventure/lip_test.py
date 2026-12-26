"""H8 landing sensitivity. No preference depends on seat ID, future target, or score."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_runs, shaft_edition, shaft_order, shaft_revision, shaft_runs
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent


def parent(work, side, level):
    return (
        work / "trigger" / load(work, "react")["offshoot"]
        if side == "full"
        else work / "offshoot" / load(work, "order")[str(level)]
    )


def edition(folder, source):
    files = opened(source)
    install(
        files,
        shaft_edition.ARENA,
        [
            (
                "deployment(area,deal.grid,summit,pc[i],blocked()",
                "deployment(area,deal.grid,summit,[19,deal.landing],blocked()",
            )
        ],
    )
    folder.mkdir(exist_ok=True)
    return seal(folder, files)


def stepped(folder, base):
    files = opened(base)
    files["adventure/lip_draw.mjs"] = (HERE / "lip_draw.mjs").read_bytes()
    files[shaft_edition.ARENA] = b"import {pickExit} from './lip_draw.mjs';\n" + files[shaft_edition.ARENA]
    install(
        files,
        "adventure/crag_terms.mjs",
        [
            (
                "  const choose=plans=>plans.sort",
                "  const choose=plans=>typeof preferred==='function'?preferred(plans):plans.sort",
            )
        ],
    )
    install(
        files,
        shaft_edition.ARENA,
        [
            (
                "const step=deployment(area,deal.grid,summit,pc[i],blocked()",
                """const decide=plans=>pickExit(plans,deal.landing,deal.seed,id,rd,
          deal.landing==='blind'?[]:activeEnemies().map(t=>t.xy),closeEnough);
        const step=deployment(area,deal.grid,summit,decide,blocked()""",
            ),
            (
                "path:step.path,feet,speed:p.speed,prior,dashed,debt,rise",
                "path:step.path,feet,speed:p.speed,prior,dashed,debt,rise,selection:step.selection",
            ),
        ],
    )
    folder.mkdir(exist_ok=True)
    return seal(folder, files)


def cases(side, plan, y):
    require(
        plan in ("second", "last") and y in (10, 12, "blind", "aware") and side in ("full", "ref"),
        "unregistered stance",
    )
    base = (
        shaft_revision.questions(plan)
        if side == "full"
        else [dict(q, seats=plan) for q in shaft_runs.cases(shaft_order.PLANS[plan][0])]
    )
    return [dict(v, landing=y) for v in base]


def run(work, workers, dynamic=False):
    require(0 < workers <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external runs")
    for side in ("full", "ref"):
        builder = stepped if dynamic else edition
        src = {l: builder(work / "lip", parent(work, side, l)) for l in ((0,) if side == "full" else (1, 2))}
        record(work, ("draw-" if dynamic else "lip-") + side, {str(l): p.name for l, p in src.items()})
        for y in ("blind", "aware") if dynamic else (10, 12):
            for plan in ("second", "last"):
                key = f"lip-{side}-{y}-{plan}"
                result = {}
                qs = cases(side, plan, y)
                for l, p in src.items():
                    verify_bundle(p, p.name)
                    for x in crag_runs.work(p, [q for q in qs if not l or q["level"] == l], workers):
                        q = x["q"]
                        result[q["level"], q["seed"], q["grid"]] = x
                rows = [result[q["level"], q["seed"], q["grid"]] for q in qs]
                record(work, key, rows)
                print(key, len(rows), sum(r["delivered"] for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    require(sys.argv[3:] in ([], ["draw"]), "expected draw or fixed controls")
    run(Path(sys.argv[1]), int(sys.argv[2]), bool(sys.argv[3:]))
