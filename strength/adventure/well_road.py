"""Count actual, qualifying blows before considering a changed strategy. Never assign a prisoner or a success."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import well_repeat as trial
from . import well_streams as check
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
HARNESS = HERE / "well_road.mjs"


def branch(work, parent):
    work.mkdir(exist_ok=True)
    files = opened(parent)
    name = check.runtime.ROOM
    install(
        files,
        name,
        [
            (
                "  function enemyMove(r,t){",
                (HERE / "well_survey.js.inc").read_text() + "  function enemyMove(r,t){",
            ),
            (
                "    events({action:'enemy-movement'",
                "    survey(current,'move',r.id,r.xy);\n    events({action:'enemy-movement'",
            ),
            (
                "          r.xy=moved.point;",
                "          r.xy=moved.point;survey(current,'hostage',r.id,r.xy);",
            ),
            (
                "    const rs=local(),foes=rs.map(r=>r.e);",
                "    const rs=local(),foes=rs.map(r=>r.e);\n    for(const r of active())survey(which,'start',r.id,r.xy);",
            ),
            (
                "    signs:soFar,marchOrder,",
                "    collisions:()=>structuredClone(collisions),signs:soFar,marchOrder,",
            ),
        ],
    )
    return seal(work, files)


def run(base, repeat, out, n, limit=None):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external runs")
    out.mkdir()
    for label, home in (("initial", base), ("repeat", repeat)):
        programs = load(home, "links")
        for side in trial.SIDES:
            prior = load(home, side + "-event")
            qs = [v["q"] for v in prior][:limit]
            replies = {}
            for level in (0,) if side == "full" else (1, 2):
                folder = branch(out / "code", home / "programs" / programs[str(level or "main")])
                verify_bundle(folder, folder.name)
                subset = [q for q in qs if not level or q["level"] == level]
                data = check.runtime.stone_days.jobs(
                    [*check.runtime.stone_days.NODE, str(HARNESS), str(folder)], subset, n, 4
                )
                require([v["q"] for v in data] == subset, "missing road")
                replies.update({trial.address(v["q"]): v for v in data})
                verify_bundle(folder, folder.name)
            rows = [replies[trial.address(q)] for q in qs]
            record(out, label + "-" + side, rows)
            print(
                label,
                side,
                len(rows),
                sum(int(any(h[-1] for h in x["defeats"]) and x["won"]) for x in rows),
                digest(rows),
                flush=True,
            )


if __name__ == "__main__":
    run(*(Path(p) for p in sys.argv[1:4]), int(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else None)
