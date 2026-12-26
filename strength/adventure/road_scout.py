"""Give the scout one actual iron spike at camp, not on seeing the floor."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_limits, road_rejoin, road_relief, road_search
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

SCRIPT = "scout"


def build(root, withSignal):
    files = opened(withSignal)
    road_limits.install(files)
    change(
        files,
        "adventure/steading_guide.mjs",
        [
            ("name:'Iron Spike',holder:'wizard'", "name:'Iron Spike',holder:'rogue'"),
        ],
    )
    change(
        files,
        "adventure/road_meet.mjs",
        [
            ("r.id!=='warlock'", "r.id!=='rogue'"),
            (
                "return v.spells.includes('Mage Hand') ? 'succeed' : 'no-tool';",
                "return 'succeed';",
            ),
        ],
    )
    change(
        files,
        "adventure/road_signal.mjs",
        [
            ("const [wizard,priest,scout]=pcs;", "const [wizard,priest,,scout]=pcs;"),
            ("if(!dead||!v.spells.includes('Mage Hand'))", "if(!dead)"),
        ],
    )
    # At the far bank it is the cask itself that is studied. The pit-side
    # approach must not inspect it across the trap with a bare hand.
    change(
        files,
        "adventure/steading_guide.mjs",
        [
            (
                "if (node === 'pitWest' && seen(r).has('pit')) {",
                """if (node==='pitWest' && seen(r).has('inspected-floor') && !seen(r).has('pit'))
        return [action('unknown-floor','No safe crossing has been confirmed')];
      if (node === 'pitWest' && seen(r).has('pit')) {""",
            ),
            (
                "    if (choice.kind.startsWith('paper-'))",
                """    if(choice.kind==='unknown-floor'){state.unboundFloor();return true;}
    if (choice.kind.startsWith('paper-'))""",
            ),
        ],
    )
    change(
        files,
        ed.TURNS,
        [
            (
                "choice,budget,{mapOpened,open:",
                "choice,budget,{mapOpened,unboundFloor:()=>missing('Uninspected trap effect'),open:",
            )
        ],
    )
    return seal(root / "units", files)


def subjects():
    for s in road_relief.subjects():
        if s["latch"] == "quiet":
            yield s | {"load": "spike"}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    parent = road_search.build(
        root, road_rejoin.build(root, ed.program(root, ed.source(root)))
    )
    code = build(root, parent)
    trials.execute(root, int(sys.argv[2]), code, SCRIPT, "scout", subjects())
