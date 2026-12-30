"""Only addresses and hashes are published. Source objects stay in the external edition."""

import json
from pathlib import Path

from . import ambush_edition as earlier
from .chain_catalog import read, require
from .validation import digest

HERE = Path(__file__).parent
A = earlier.ADVENTURE
REFS = {
    **{
        key: (f, p)
        for key, (f, p, h) in earlier.RECORDS.items()
        if key
        in (
            "road",
            "h6",
            "h8",
            "Goblin",
            "Goblin Boss",
            "life",
            "surprise",
            "short rest",
            "turn",
            "capacity",
            "Healing Word",
            "Cure Wounds",
            "Light",
        )
    },
    "H3": (A, earlier.CH1 + "7/entries/4/entries/4"),
    "H7": (A, earlier.CH1 + "7/entries/4/entries/8"),
    "map": (A, earlier.CH1 + "7/entries/4/entries/1/images/0"),
    "cave": (A, earlier.CH1 + "7/entries/3"),
    "Wolf": ("bestiary/bestiary-mm.json", "/monster/425"),
    "Bugbear": ("bestiary/bestiary-mm.json", "/monster/68"),
    "Torch": ("items.json", "/item/2416"),
    "Tinderbox": ("items.json", "/item/2397"),
    "Armor of Agathys": ("spells/spells-xphb.json", "/spell/16"),
    "Shield Spell": ("spells/spells-xphb.json", "/spell/304"),
    "potion": ("items.json", "/item/1672"),
    "influence": ("actions.json", "/action/27"),
    "Cunning Action": ("class/class-rogue.json", "/classFeature/27"),
    "movement": ("book/book-xphb.json", "/bookData/0/data/1/entries/16/entries/3"),
    "cover": ("variantrules.json", "/variantrule/32"),
    "climb": ("variantrules.json", "/variantrule/29"),
}


def reviewed():
    return {
        key: {"ref": "5etools-src/data/" + f + "#" + p, "sha256": digest(read(f, p))}
        for key, (f, p) in REFS.items()
    }


def inside(x, y, points):
    return (
        sum(
            (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
            for a, b in zip(points, points[1:] + points[:1], strict=True)
        )
        % 2
    )


def shape():
    m = read(*REFS["map"])
    g = m["grid"]
    unit = g["size"] / g["scale"]

    def cells(key):
        area = read(*REFS[key])["id"]
        (vertices,) = [r["points"] for r in m["mapRegions"] if r["area"] == area]
        return [
            [x, y]
            for y in range(21)
            for x in range(30)
            if inside(
                g["offsetX"] % unit + (x + 0.5) * unit, g["offsetY"] % unit + (y + 0.5) * unit, vertices
            )
        ]

    return {"h7": cells("H7"), "h8": cells("h8")}


def materialize(files):
    refs = reviewed()
    require(refs == json.loads((HERE / "crag_sources.json").read_bytes()), "unreviewed revision")
    binding = json.loads(files["adventure/ambush-binding.json"])
    binding["refs"].update(refs)
    for name in ("Torch", "Tinderbox"):
        v = read(*REFS[name])
        require(v["name"] == name, "wrong equipment")
        binding["gear"][name] = {
            "sourceRef": refs[name]["ref"],
            "name": name,
            "lb": v["weight"],
            "cp": v["value"],
        }
    for name in ("Wolf", "Bugbear"):
        v = read(*REFS[name])
        require(v["name"] == name, "wrong monster")
        mods = [(v[k] - 10) // 2 for k in ("str", "dex", "con", "int", "wis", "cha")]
        binding["monsters"][name] = {
            "name": name,
            "ac": v["ac"][0]["ac"],
            "hp": v["hp"]["average"],
            "init": mods[1],
            "save": mods,
            "strength": v["str"],
            "speed": v["speed"]["walk"],
            "cr": 0.25 if name == "Wolf" else 1,
            "dex": mods[1],
            "size": v["size"][0],
            "source": "MM",
            "sourceRef": refs[name]["ref"],
            "type": "beast" if name == "Wolf" else "humanoid",
        }
    binding["floor"] = shape()
    from .validation import encode

    files["adventure/ambush-binding.json"] = encode(binding)
