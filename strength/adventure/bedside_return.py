"""Continue from the bedside only if the original member can act and the way is open."""

import json
import lzma
import sys
from pathlib import Path

from strength.adventure import rejoin
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change

if __package__:
    from . import bedside_report as trial
else:
    import bedside_report as trial

case = trial.case


def edition(folder):
    d = folder / "vault" / trial.CODE
    if not d.exists():
        d = case.edition(folder)
    require(d.name == trial.CODE, "wrong first intervention")
    f = opened(d)
    change(
        f,
        case.camp.ROOM,
        [
            (
                "    const other=[...formation.places.values()];",
                """    // A scout entering the lab no longer occupies the courtyard landing.
    // Still reserve every person or body that is actually in the court.
    const other=[...formation.places].filter(([who])=>inCourt(who)).map(([,point])=>point);""",
            ),
        ],
    )
    change(
        f,
        case.camp.POLICY,
        [
            (
                "    return answer?'response at bed':'response unavailable';",
                """    if(!answer)return 'response unavailable';
    if(!safeLab(p.view(id)))return 'keep treating on site';
    // A confirmed open room offers time to read a note already present.
    // Do not give a second copy of the message or its cost.
    return lookForParty(p,options);""",
            ),
            (
                "  if(!select(p,id,'ward-read'))return 'direction unknown';",
                """  if(!me().facts.some(f=>f.subject==='door-to-court'&&f.predicate==='covering-nearby')&&
      !select(p,id,'ward-read'))return 'direction unknown';""",
            ),
            (
                "  if(!select(p,id,'cast-cure-wounds',{target:id,route:'slot',rank:4}))return 'no recovery slot';",
                """  if(me().own.state.hp===1&&!select(p,id,'cast-cure-wounds',{target:id,route:'slot',rank:4}))return 'no recovery slot';""",
            ),
        ],
    )
    return seal(folder / "vault", f)


def initial(history):
    with lzma.open(history / trial.TAPE) as f:
        for line in f:
            x = json.loads(line)
            # All declared attempts remain in the denominator. This tests the
            # opportunities from two specific decisions on the original roll.
            if x["q"]["aid"] in ("turn", "both"):
                yield x


def active(x):
    return x["stop"] == "response at bed" and x["visitorsWest"][0]["dead"]


def identifier(d):
    return "resumed" + d.name[:10] + trial.DRIVER[:7]


if __name__ == "__main__":
    root, history = map(Path, sys.argv[1:3])
    d = edition(root)
    qs = [x["q"] for x in initial(history) if active(x)]
    print(d.name, len(qs), flush=True)
    rejoin.execute(root, int(sys.argv[3]), d, case.driver(), identifier(d), qs)
