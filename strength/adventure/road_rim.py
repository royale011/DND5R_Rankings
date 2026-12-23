"""Stop at the near edge of a visible obstacle if this move cannot clear it."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_limits, road_rejoin, road_search
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root, base):
    files = opened(base)
    change(
        files,
        ed.TURNS,
        [
            (
                "&&visible(r,b)),clock(),contactLog))break;",
                "&&visible(r,b)),clock(),contactLog,budget-spent))break;",
            )
        ],
    )
    change(
        files,
        "adventure/road_ground.mjs",
        [
            (
                "stopBefore(r,to,q,observed,at,log)",
                "stopBefore(r,to,q,observed,at,log,left)",
            ),
            (
                "  const contact=remains(observed,r).find(t=>intersectsCore(r,to,t)&&",
                """  // Within the core every foot costs two. Walk no farther than
  // the paid portion of this ray, including movement already spent.
  const span=distance(r.xy,to);
  const end=to.map((x,k)=>r.xy[k]+(x-r.xy[k])*Math.min(1,left/2/span));
  const contact=remains(observed,r).find(t=>intersectsCore(r,end,t)&&""",
            ),
            ("next:q.slice(),", "next:q.slice(),predicted:end,left,"),
        ],
    )
    return seal(root / "units", files)


def subjects():
    for old in trials.originals():
        if not old["summary"]["receipt"]:
            yield trials.fresh(old["q"], "briefed") | {"terrain": "edge"}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    parent = road_search.build(
        root, road_rejoin.build(root, ed.program(root, ed.source(root)))
    )
    code = build(root, road_limits.build(root, parent))
    trials.execute(root, int(sys.argv[2]), code, road_limits.SCRIPT, "rim", subjects())
