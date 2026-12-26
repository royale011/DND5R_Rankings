"""Qualify the same four base classes at 9 and 10 with complete initial cantrip selections."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from . import doomvault_approach_edition, doomvault_edition, party_edition
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

SPELLS = {
    "Wizard": (
        "Fire Bolt",
        "Mage Hand",
        "Minor Illusion",
        "Mending",
        "Prestidigitation",
    ),
    "Cleric": ("Sacred Flame", "Light", "Guidance", "Spare the Dying", "Mending"),
    "Warlock": ("Eldritch Blast", "Mage Hand", "Minor Illusion", "Prestidigitation"),
}


def choices():
    result = {}
    for p in doomvault_edition.PICKS:
        cls, level = p.split(":")[:2]
        if cls in SPELLS:
            row = SPELLS[cls]
            result[p] = [i + "|XPHB" for i in (row if int(level) >= 10 else row[:-1])]
    return result


def caster(work):
    build = party_edition.build

    def initial(where, picks, **opts):
        require(list(picks) == doomvault_edition.PICKS, "unreviewed seats")
        return build(where, picks, cantrip_choices=choices(), **opts)

    with patch.object(party_edition, "build", initial):
        return doomvault_approach_edition.build(work)


def bind(parent, base, work):
    files = opened(parent)
    fresh = opened(base)
    for path in ("own-turn-binding.mjs", "doomvault-native.mjs", "doomvault.json"):
        files[path] = fresh[path]
    card = json.loads(files["doomvault.json"])
    row = read("spells/spells-xphb.json", "/spell/140")
    require(
        digest(row)
        == "3a6c9180340494989ba9d0c65e61050facf644de6788db4d20d9a51d81ed6bc5",
        "Fire Bolt",
    )
    card["rules"]["Fire Bolt"] = dict(
        row=row,
        ref="5etools-src/data/spells/spells-xphb.json#/spell/140",
        sha256=digest(row),
    )
    files["doomvault.json"] = encode(card)
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "'Sacred Flame','Eldritch Blast'];",
                "'Sacred Flame','Eldritch Blast','Fire Bolt'];",
            ),
            (
                "for(let i=0;i<2;i++){\n            const q=rollAttack(id,target",
                """for(let i=0;i<(name==='Fire Bolt'?1:2);i++){
            const q=rollAttack(id,target""",
            ),
            (
                "amount+=dice.sum(q.critical?2:1,10);",
                "amount+=dice.sum((q.critical?2:1)*(name==='Fire Bolt'?2:1),10);",
            ),
            (
                "hits.push(hit(target,amount,'force',name,{by:id}));",
                "hits.push(hit(target,amount,name==='Fire Bolt'?'fire':'force',name,{by:id}));",
            ),
        ],
    )
    return seal(work, files)


if __name__ == "__main__":
    print(caster(Path(sys.argv[1])))
