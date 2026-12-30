"""An informed caster may need the arrival square too. No instant transfer."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_rejoin, road_search, road_team
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root, old):
    files = opened(old)
    change(
        files,
        ed.TURNS,
        [("tandem.report(r);return true;", "tandem.report(r,budget);return true;")],
    )
    change(
        files,
        "adventure/road_pair.mjs",
        [
            ("function report(r){", "function report(r,budget){"),
            (
                "    });\n  }\n  return {move,collect,report};",
                """    });
    const from=r.xy.slice(), destination=[from[0],from[1]-5,from[2]];
    const price=moveBody(r,destination,budget,{area:'camp'});
    if(distance(r.xy,destination)>EPS||price>budget+EPS)missing('A scout could not vacate the transfer square');
  }
  return {move,collect,report};""",
            ),
        ],
    )
    return seal(root / "units", files)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    parent = road_search.build(
        root, road_rejoin.build(root, ed.program(root, ed.source(root)))
    )
    code = build(root, road_team.build(root, parent))
    trials.execute(
        root, int(sys.argv[2]), code, road_team.SCRIPT, "clear", road_team.subjects()
    )
