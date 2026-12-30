"""H2 opportunity at a quiet crossing. No assumed free attack or passage."""

import json
import subprocess
from collections import Counter
from fractions import Fraction as F

from . import captive_initiative as groups
from .chain_catalog import read, require
from .validation import digest

SOURCES = {
    "sentry": ("adventure/adventure-pabtso.json", "/adventureData/0/data/1/entries/7/entries/4/entries/3"),
    "goblin": ("bestiary/bestiary-mm.json", "/monster/196"),
    "boss": ("bestiary/bestiary-mm.json", "/monster/197"),
    **{
        k: ("items-base.json", f"/baseitem/{i}")
        for k, i in [("Scale Mail", 167), ("Breastplate", 24), ("Chain Shirt", 36), ("Leather Armor", 106)]
    },
}


def inputs():
    data = {k: read(*key) for k, key in SOURCES.items()}
    require(data["sentry"]["name"] == "H2: Goblin Guard Post", "wrong gate")
    for k in ("goblin", "boss"):
        require(data[k]["wis"] == 8 and "perception" not in data[k]["skill"], "changed watcher")
    for k in ("Scale Mail", "Breastplate", "Chain Shirt", "Leather Armor"):
        require(
            data[k]["name"] == k
            and data[k]["source"] == "XPHB"
            and bool(data[k].get("stealth")) == (k == "Scale Mail"),
            "changed armor",
        )
    return {
        k: {"ref": f"5etools-src/data/{file}#{ptr}", "sha256": digest(data[k])}
        for k, (file, ptr) in SOURCES.items()
    }


def sheets(path, level):
    code = """
      const root=process.argv[1]+'/adventure/';
      const lv=Number(process.argv[2]);
      const {openAmbush}=await import(root+'ambush.mjs'), {begin}=await import(root+'well_dice.mjs');
      const {selected,picks}=await import(root+'ambush_turns.mjs');
      const seed=116221001;
      begin(seed,'event');
      const deal={seed,grid:'square',equip:true,well:{},captive:JSON.parse(process.argv[3])};
      const t=openAmbush({seed,level:lv,deal});
      console.log(JSON.stringify(t.party.actors.map(({actor:a,id},i)=>({
        id,cls:a.p.cls,mod:a.p.mod.Stealth,floor:a.p.floor.Stealth,armor:selected(picks[lv][i]).armor
      }))));
    """
    command = [
        *groups.ed.grid.source.stone_days.NODE,
        "--input-type=module",
        "-e",
        code,
        str(path),
        str(level),
        json.dumps(groups.trial.BASE),
    ]
    rows = json.loads(subprocess.check_output(command, text=True))
    require(
        [a["id"] for a in rows] == ["wizard", "cleric", "warlock", "rogue"]
        and all(a["floor"] == 1 for a in rows),
        "new scout",
    )
    return rows


def exact(team, ignore_armor=False):
    # Resolve the party's lowest actual check before the independent guards
    # roll. Given this shared DC, and only then, their rolls are independent.
    mass = {100: F(1)}
    for a in team:
        disadvantage = a["armor"] == "Scale Mail" and not ignore_armor
        faces = Counter(
            min(u, v) + a["mod"] if disadvantage else u + a["mod"] for u in range(1, 21) for v in range(1, 21)
        )
        other = Counter()
        for dc, p in mass.items():
            for result, freq in faces.items():
                other[min(dc, result)] += p * F(freq, 400)
        mass = other
    require(team and sum(mass.values()) == 1, "empty party")
    counts = Counter()
    for dc, p in mass.items():
        fail = F(sum(d - 1 < dc for d in range(1, 21)), 20)
        for n, coef in enumerate((1, 3, 3, 1)):
            counts[n] += p * coef * fail**n * (1 - fail) ** (3 - n)
    require(sum(counts.values()) == 1, "shifted mass")
    return counts


def report(folder, codes):
    rows = []
    for side in groups.trial.SIDES:
        for level in (1, 2):
            team = sheets(folder / "programs" / codes["main" if side == "full" else str(level)], level)
            for name, units in (
                ("scout", team[-1:]),
                ("pair", [team[0], team[-1]]),
                ("four", team),
                ("armor-control", team),
            ):
                chances = exact(units, name == "armor-control")
                rows.append(
                    {
                        "side": side,
                        "level": level,
                        "approach": name,
                        "members": len(units),
                        "seat": team[0]["cls"],
                        "modifiers": "/".join(str(a["mod"]) for a in units),
                        "mail": sum(a["armor"] == "Scale Mail" for a in units),
                        **{f"surprised{n}": str(chances[n]) for n in range(4)},
                    }
                )
    return rows
