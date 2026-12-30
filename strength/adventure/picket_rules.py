"""Source commitments for the H2–H3 break in contact."""

import json
from pathlib import Path

from . import approach_postcheck as live
from .chain_catalog import read, require
from .validation import digest

HERE = Path(__file__).parent
X = "book/book-xphb.json"
ITEMS = "items-base.json"
ACTIONS = "actions.json"
SPELLS = "spells/spells-xphb.json"
SOURCE = {
    "Light": live.crag.REFS["Light"],
    "Tinderbox": live.crag.REFS["Tinderbox"],
    "Interacting with Things": (X, "/bookData/0/data/1/entries/16/entries/2/entries/3/entries/3"),
    "tiles": (X, "/bookData/0/data/1/entries/16/entries/3/entries/5/entries/2"),
    "creatures": (X, "/bookData/0/data/1/entries/16/entries/3/entries/9"),
    "terrain": ("variantrules.json", "/variantrule/53"),
    "reaction": ("variantrules.json", "/variantrule/180"),
    "Rogue Dash": ("class/class-rogue.json", "/classFeature/27"),
    "Sneak Attack": ("class/class-rogue.json", "/classFeature/24"),
    **{
        n: (ITEMS, "/baseitem/" + str(i))
        for i, n in [
            (49, "Dagger"),
            (96, "Javelin"),
            (157, "Rapier"),
            (169, "Scimitar"),
            (175, "Shield"),
            (177, "Shortbow"),
        ]
    },
    **{
        n: (ACTIONS, "/action/" + str(i))
        for i, n in [(6, "Dash"), (9, "Disengage"), (11, "Dodge"), (31, "Opportunity Attack")]
    },
    **{
        n: (SPELLS, "/spell/" + str(i))
        for i, n in [
            (16, "Armor of Agathys"),
            (117, "Eldritch Blast"),
            (180, "Healing Word"),
            (220, "Magic Missile"),
            (283, "Ray of Frost"),
            (293, "Sacred Flame"),
        ]
    },
}


def inputs():
    previous = live.authority()
    result = {
        k: previous[k]
        for k in ("map", "entrance", "guards", "kennel", "features", "goblin", "boss", "shield", "cover")
    }
    for k, (src, ptr) in SOURCE.items():
        v = read(src, ptr)
        if k not in ("tiles", "creatures", "terrain", "reaction", "Rogue Dash"):
            require(v["name"] == k, "wrong object")
        result[k] = {"ref": "5etools-src/data/" + src + "#" + ptr, "sha256": digest(v)}
    require(
        "2H|XPHB" in read(*SOURCE["Shortbow"])["property"] and read(*SOURCE["Shield"])["ac"] == 2,
        "different firing load",
    )
    require(read(*SOURCE["Rogue Dash"])["level"] == 2, "early bonus")
    return result


def check():
    require(inputs() == json.loads((HERE / "picket_sources.json").read_bytes()), "chapter or rules changed")
