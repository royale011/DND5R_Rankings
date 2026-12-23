"""A failed, occupied Dimension Door destination is not reselected on the next turn."""

import sys
from pathlib import Path

from . import handoff_door, terms, truce_relief
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change


def files_at(parent):
    require(parent.name == truce_relief.PARENT, "wrong base")
    files = opened(parent)
    change(
        files,
        "doomvault_approach.mjs",
        [
            ("const blows=[];", "const blows=[];let obstruction=false;"),
            (
                "possible:here()&&spellSlots>0",
                "possible:here()&&!obstruction&&spellSlots>0",
            ),
            (
                "if(payload.blocked){applyHits(payload.hits);return;}",
                "if(payload.blocked){obstruction=true;applyHits(payload.hits);return;}",
            ),
        ],
    )
    return files


def build(root):
    return seal(root / "vault", files_at(terms.build(root)))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        build(root),
        terms.driver(),
        "obstruction",
        terms.registered("door"),
    )
