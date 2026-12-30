"""Talk at the agreed rendezvous, on each person's turn. Verify before reassignment."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_rejoin, road_relief
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
SCRIPT = "search"


def build(root, parent):
    files = opened(parent)
    files["adventure/road_signal.mjs"] = (HERE / "road_signal.mjs").read_bytes()
    change(
        files,
        "adventure/road_meet.mjs",
        [
            ("orders,byId,moveBody", "orders,exchange,byId,moveBody"),
            (
                "    }else{\n      orders[r.id].goal='hold';",
                """    }else if(contact==='check'){
      exchange.request(r);
    }else{
      orders[r.id].goal='hold';""",
            ),
        ],
    )
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {exchange} from './road_signal.mjs';\nimport {readFileSync}",
            ),
            (
                "  note({action:'damage',id:r.id",
                "  if(before.hp>0&&!a.hp)relay.saw(r,witnesses);\n  note({action:'damage',id:r.id",
            ),
            (
                " const relief=rendezvous({orders,",
                """ const relay=exchange({pcs,orders,clock,moveBody,note,missing,own,silenceAt,blockedSound,
    canSpeak:id=>stock.inventory.forActor(id).read().canSpeak});
 const relief=rendezvous({orders,exchange:relay,""",
            ),
            (
                "  if(relief(r,v,budget))return true;",
                "  if(relay.turn(r,v,budget)||relief(r,v,budget))return true;",
            ),
        ],
    )
    return seal(root / "units", files)


def run(root, n):
    code = build(root, road_rejoin.build(root, ed.program(root, ed.source(root))))
    trials.execute(root, n, code, SCRIPT, "search", road_relief.subjects())


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
