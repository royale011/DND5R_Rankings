"""Can a PC sign over the cargo without transporting the rest of the party?"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import priority_runs as runs
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

j = runs.trial
ed = j.stage.ed
HERE = Path(__file__).parent


def child(work, parent):
    files = opened(parent)
    # This version stops at the shop. Everyone must be ready at the fork.
    # Keep the crew, turn timing, load and actual custody transfer unchanged.
    anchor = "    if(wagonStage(from,to)){"
    install(
        files,
        ed.DAY,
        [
            (
                anchor,
                anchor
                + """
      if(to==='village'){
        need(from==='junction'&&!mode,'different destination');
        roster.splice(0,roster.length,'warlock');
      }""",
            ),
            (
                "seconds:seconds+npc.standingDelay(ids)",
                "seconds:seconds+npc.standingDelay(to==='village'?['warlock']:ids)",
            ),
            (
                "    const leg=journey(from,to);",
                """    const leg=journey(from,to);
    if(to==='village'&&leg.roster.includes('supply-wagon'))need(leg.roster[0]===ctx.actorId,'absent driver');""",
            ),
            (
                """      if(!go('village'))return stop('no-arrival');
      p.acceptGoods(true);
      if(!go('junction'))return stop('cannot-return');
      p.readyBody();""",
                """      if(!act('travel-party',(d,v)=>d.to==='village'&&v.id==='warlock'))return stop('no-arrival');
      p.acceptGoods(false);
      return stop('driver-arrived');""",
            ),
            (
                "const next=shop(Math.max(s.now,...mobile().map(id=>s.nextOwnTurnAt(id))));",
                "const next=shop(Math.max(s.now,s.nextOwnTurnAt('warlock')));",
            ),
        ],
    )
    harness = files[ed.CASE].decode()
    start = harness.index("  const prefix=t.session.audit()")
    end = harness.index("for(const q of JSON.parse(requests))")
    files[ed.CASE] = (
        harness[:start] + (HERE / "priority_driver.js.inc").read_text() + harness[end:]
    ).encode()
    return seal(work, files)


def questions(side):
    return [
        v for v in j.run.cases(side, "deliver", None) + runs.questions(side, "deliver") if v["level"] == 1
    ]


def execute(clock, out, n, smoke=False):
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external physical cores")
    out.mkdir(parents=True, exist_ok=True)
    parent = runs.gate.public()["clock"]["deliver"]
    require(load(clock, "deliver-links") == parent, "changed controller")
    dest = out / "programs"
    dest.mkdir(exist_ok=True)
    codes = {k: child(dest, clock / "programs" / v).name for k, v in parent.items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "new branch")
    else:
        record(out, "links", codes)
    for side in j.run.SIDES:
        qs = questions(side)
        if smoke:
            qs = qs[:4]
        print(side, len(qs), flush=True)
        if (out / (side + ".gz")).exists():
            rows = load(out, side)
        else:
            rows = ed.ed.grid.play(out, codes, qs, side, n)
            record(out, side, rows)
        require([x["q"] for x in rows] == qs, "not paired")
        print(side, len(rows), digest(rows), sum(v["done"] is not None for v in rows), flush=True)
    for v in codes.values():
        verify_bundle(dest / v, v)


if __name__ == "__main__":
    execute(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "--smoke" in sys.argv)
