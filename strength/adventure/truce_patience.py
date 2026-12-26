"""Keep the second-turn offer, with a defensive action instead of the second spell."""

import sys
from pathlib import Path

from . import handoff_door, truce_pressure, truce_relief
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

PARENT = "82b7e20e9654d094485ceda56e3b8fd28cc9debb8f5d4200843207067fb712c2"


def files_at(parent):
    require(parent.name == PARENT, "changed second turn")
    files = opened(parent)
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "return missiles(v,4)??missiles(v,3)??missiles(v,2)??missiles(v,1)??missiles(v,5)??\n        v.attempts.find(is('cast-fire-bolt',{target:'phaia'}))??null;",
                "return v.attempts.find(is('2e-dodge'))??null;",
            )
        ],
    )
    return files


def build(root):
    return seal(root / "vault", files_at(truce_pressure.build(root)))


def cases():
    for q in truce_pressure.cases("wait"):
        yield q | dict(pace="dodge")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root, int(sys.argv[2]), build(root), truce_relief.driver(), "dodge", cases()
    )
