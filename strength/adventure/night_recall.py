"""When a witnessed grapple precedes the next guard turn, dismiss without cargo."""

import json

from . import museum_credit as credit
from . import museum_flight as flight
from . import museum_outfit as gear
from . import night_depart as exit
from . import ruling_seat as seat
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root):
    f = opened(exit.build(root))
    change(
        f,
        "museum.mjs",
        [
            (
                "    }else if(key==='lose'){",
                """    }else if(key==='eyes'){
      need(t===7506&&rr.bird&&from==='gallery'&&progress===1&&able(traveler),'no sight');
    }else if(key==='recall'){
      need(t===7512&&from==='gallery'&&pos(egg).holder===mover&&able(traveler)&&
        milestones[1].key==='eyes'&&milestones[2].key==='take','bad dismissal');
      effects.push(custody(egg,from,mover,null),{kind:'transfer',mode:'teleport',
        from,to:'pocket',ids:[mover],capacity:1,loads:[{id:mover,units:1}]});
    }else if(key==='lose'){""",
            ),
            (
                "drop[1]==='lose' && t===drop[0]+6 && from==='vanished'",
                "drop[1]==='recall' && t===drop[0]+6 && from==='pocket'",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def requests(cards, spell):
    for old in seat.candidates():
        for alt in (False, True):
            for n in range(seat.batch.RUNS):
                q = seat.launch(old, n, alt, cards, spell)
                e = q["expedition"]
                if e["stop"] != "held-in-V13":
                    continue
                order = flight.initiative(q["seed"], n)
                ring = order[order.index("wizard") :] + order[: order.index("wizard")]
                # The grab and throw were reactions on the bird's turn.
                # Caster watches with the Bonus Action on the launch turn.
                require(
                    ring.index("west") < ring.index("owl")
                    and e["path"][0] == [7506, "launch", "gallery"]
                    and e["path"][1][0] <= 7512
                    and e["path"][1][1] == "take",
                    "not a known grapple",
                )
                e["path"].insert(1, [7506, "eyes", None])
                e["path"].extend(
                    [[7512, "recall", None], [7518, "secure", "wing-partner"]]
                )
                e["cut"] = 7518
                e["recovery"] = dict(at=7518, who="wing-partner", feet=0)
                yield exit.retreat(q, cards, recall=True)


def run(root, workers):
    cards = gear.profiles(root)
    spell = json.loads((root / "wizard.json").read_bytes())
    credit.execute(
        root,
        workers,
        build(root),
        "recall",
        exit.driver(),
        list(requests(cards, spell)),
    )
