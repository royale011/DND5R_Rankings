"""Join the reviewed fifth-level cards to their actual recovery pools. No published cards changed."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import career_continuity as careers
from strength.adventure import opening_checks as screen
from strength.adventure import opening_index as idx
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PINS = Path(__file__).with_name("lily_sources.json")
UA = ROOT / "5etools-unearthed-arcana/class/Unearthed Arcana - Ranger.json"
CLASSES = tuple(sorted(screen.party_edition.REVIEWED))
HEALING = (
    "Cure Wounds",
    "Healing Word",
    "Goodberry",
    "Enhance Ability",
    "Prayer of Healing",
    "Aura of Vitality",
    "Mass Healing Word",
    "Aid",
    "Guidance",
)
DICE = {
    k: read("class/class-" + k.lower() + ".json", "/class/1/hd/faces") for k in CLASSES
}


def verify():
    pins = json.loads(PINS.read_bytes())
    for loc, sig in pins.items():
        data = (
            json.loads(UA.read_bytes())["class"][0]["hd"]
            if loc == "ua"
            else read(*loc.split("#"))
        )
        require(digest(data) == sig, "reread " + loc)
    require(len(pins) == 81, "missing recovery rule")
    return digest(pins)


def menu(name, raw, c, *, named):
    if named:
        q = idx.inputs(raw)
        health = raw["hit_points"]
        dice = [DICE[k] for k, n in c["levels"].items() for _ in range(n)]
        grant = q["spell_owners"]
        chosen = {
            spell: raw["spellcasting"][grant[spell]]["mod"]
            for spell in HEALING
            if spell in c["known"] and grant.get(spell) in raw["spellcasting"]
        }
        if name.endswith("：远程武器专家"):
            extra = raw["spells"]["limited_uses"].get("Magic Initiate (Druid)", ())
            require(
                "Healing Word" in extra and "Guidance" in c["known"], "wrong origin"
            )
            chosen.update({"Healing Word": c["stat"][4], "Guidance": c["stat"][4]})
        defense = q["ac"]
    else:
        health = raw["hp"]
        dice = [raw["hitDieFaces"]] * raw["hitDieCount"]
        if c["cls"] in CLASSES:
            require(dice == [DICE[c["cls"]]] * 5, "check class hit dice: " + name)
        if c["cls"] == "Ref":
            require(dice == [8] * 5, "missing ordinary pool")
        if c["cls"] == "Ranger (Ambuscade)":
            require(dice == [6] * 10, "two dice per level")
        chosen = {
            k: raw["prime"] for k in HEALING if k in c["known"] and c["cls"] in CLASSES
        }
        defense = raw["ac"]
    require(
        type(health) is int
        and health > 0
        and len(dice) > 0
        and all(d in (4, 6, 8, 10, 12) for d in dice),
        "missing body",
    )
    pact = c["pact"]
    slots = list(c["slots"])
    rank, number = (pact["rank"], pact["count"]) if pact else (0, 0)
    if c["cls"] == "Warlock" and not named:
        require(slots[:3] == [0, 0, 2] and not any(slots[3:]), "check pact pool")
        rank, number = 3, 2
        slots = []
    require(not any(slots[3:]), "unexpected spell rank")
    return {
        "hp": health,
        "dice": sorted(dice, reverse=True),
        "ac": defense,
        "skill": c["skill"],
        "stat": c["stat"],
        "trained": c["trained"],
        "levels": c["levels"],
        "proof": c["proof"],
        "access": chosen,
        "omitted": sorted(set(HEALING).intersection(c["known"]) - set(chosen)),
        "freeWord": named and name.endswith("：远程武器专家"),
        "slots": (slots + [0, 0, 0])[:3],
        "pact": [rank, number],
        "celestial": (name in (careers.celestial.KEY, "Warlock/Celestial Patron/XPHB")),
        "life": name == "Cleric/Life Domain/XPHB",
        "mercy": name == "Monk/Warrior of Mercy/XPHB",
        "silver": any(t[:2] == ["skillfloor", "Silver Tongue"] for t in c["traits"]),
    }


def cards(root):
    require(
        json.loads((root / "manifest.json").read_bytes()) == screen.verify()["raw"],
        "unexpected volume",
    )
    pure = {}
    with idx.full_vocabulary():
        for name, _, level in idx.list_jobs():
            if level == 5:
                for _, group in idx.options(name, 5, 0, 0):
                    for obj in group:
                        pure[name, digest(obj)] = obj
    out = []
    for name, role, level, var, f in idx.records(root):
        if level != 5:
            continue
        alts = []
        total = F()
        for w, group in f:
            require(len(group) == 1 and w > 0, "not a weighted opening")
            c = group[0]
            if role == "build":
                orig = idx.named_cards.card(root / "cards", name, 5, var)
                require(digest(orig) == c["proof"], "foreign career")
                obj = careers.current(orig)
                c = idx.sheet(obj, True)
            else:
                obj = pure[name, c["proof"]]
            p = F(str(w))
            total += p
            alts.append((p, menu(name, obj, c, named=role == "build")))
        require(abs(total - 1) < F(1, 10**8), "unnormalized party")
        out.append([name, var, role, [[str(x / total), c] for x, c in alts]])
    require(
        len(out) == len({(k, v) for k, v, _, _ in out}) == 570
        and sum(r == "build" for _, _, r, _ in out) == 10,
        "incomplete expedition",
    )
    require(
        {(k, "") for k in (*CLASSES, "Ref")} <= {(k, v) for k, v, _, a in out},
        "missing companion",
    )
    return out


def make(root, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (out, root)),
        "external only",
    )
    refs = verify()
    rows = cards(root)
    out.mkdir()
    payload = {
        "version": 1,
        "rows": rows,
        "teams": screen.TEAMS,
        "refs": refs,
        "opening": sha((root / "manifest.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
    }
    (out / "party.json").write_bytes(encode(payload))
    print(
        len(rows),
        sum(len(a) for *_, a in rows),
        Counter(k for *_, a in rows for p, c in a for k in c["omitted"]),
        digest(payload),
    )


def load(src):
    packet = json.loads((src / "party.json").read_bytes())
    require(
        packet["version"] == 1
        and packet["refs"] == verify()
        and packet["code"] == sha(Path(__file__).read_bytes())
        and packet["teams"] == list(map(list, screen.TEAMS)),
        "stale cards",
    )
    return packet["rows"]


if __name__ == "__main__":
    make(*map(Path, sys.argv[1:]))
