"""Price the observed response from the same opening, including named spell owners."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

from strength.damage.named_cards import card
from strength.function.named_profiles import inputs
from strength.physical_workers import Job, run_jobs
from strength.resources.cold_cards import options
from strength.storage import ROOT

from . import chapter_hands as roster
from . import tier_three_cards as tier
from .chain_catalog import require
from .chapter_replay import PROFILES
from .inputs import full_vocabulary
from .social_roster import EXTRA, actor, todo
from .validation import digest

HEAL = "Healing Word"
MASS = "Mass Healing Word"
COUNTER = "Counterspell"


class Aid(NamedTuple):
    hand: roster.Hand
    heal: int | None = None
    mass: int | None = None
    counter: int | None = None
    pool: int = 0
    initiate: bool = False
    price: str = "slot"
    fragments: int = 0
    fighter: int = 0
    flash: int = 0


def ordinary(c):
    ability = tier.ABILITIES.get(c["cls"])
    if c["cls"] == "Spellcaster Sidekick":
        ability = {"healer": 4, "mage": 3, "prodigy": 5}.get(c["mode"].split("/")[0])
    if c["cls"] in ("Rogue", "Fighter") and c["short"] in (
        "Sanguine Thief",
        "Arcane Trickster",
        "Eldritch Knight",
    ):
        ability = 3
    if (c["cls"], c["short"]) in {("Gunslinger", "Spellslinger"), ("Monster Hunter", "Occultist")}:
        ability = 3
    if c["cls"] == "Monk" and c["short"] == "Mystic Arts":
        ability = 4
    if c["cls"] == "Barbarian" and c["short"] == "Spell Scorned":
        ability = 0
    mod = c["stat"][ability] if ability is not None else None
    proved = mod is not None and c["prime"] == mod

    def level(k):
        return mod if proved and k in c["known"] and k not in c["free"] else None

    cost = {
        ("Ranger", "Demon Hunter"): "fragments",
        ("Wizard", "Leyline"): "leyline",
        ("Barbarian", "Spell Scorned"): "rage",
    }.get((c["cls"], c["short"]), "slot")
    counter = mod if cost != "slot" and COUNTER in c["known"] else level(COUNTER)
    require(
        COUNTER not in c["known"] or counter is not None,
        "review counterspell: " + c["cls"] + "/" + c["short"],
    )
    return [
        level(HEAL),
        level(MASS),
        counter,
        65 if c["cls"] == "Paladin" else 0,
        False,
        cost,
        max(1, c["stat"][4]) if cost == "fragments" else 0,
        13 if c["cls"] == "Fighter" else 0,
        max(1, c["stat"][3]) if c["cls"] == "Artificer" else 0,
    ]


def named(c):
    q = inputs(c)
    initiate = c["id"].endswith("远程武器专家") and HEAL in c["spells"]["limited_uses"].get(
        "Magic Initiate (Druid)", ()
    )

    def mod(name):
        if name == HEAL and initiate:
            return c["modifiers"]["wis"]
        owner = q["spell_owners"].get(name)
        if owner and name in q["known"]:
            return c["spellcasting"][owner]["mod"]
        return None

    return [
        mod(HEAL),
        mod(MASS),
        mod(COUNTER),
        5 * c["levels"].get("Paladin", 0),
        initiate,
        "slot",
        0,
        c["levels"].get("Fighter", 0),
        max(1, c["modifiers"]["int"]) if c["levels"].get("Artificer", 0) >= 7 else 0,
    ]


def part(i, n):
    result = {}
    with full_vocabulary() as m:
        prep = m[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, _, level in [t for t in todo() if t[-1] == 13][i::n]:
                    for _, (c,) in options(key, level, 0, 0):
                        result[digest(c)] = ordinary(c)
        finally:
            prep.normal.cache_clear()
    return result


def extract(root, folder, n):
    require(1 <= n <= 16 and not folder.resolve().is_relative_to(ROOT.resolve()), "external workspace")
    folder.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.militia_hands",
                "part",
                str(folder),
                str(i),
                str(n),
            ),
            env={"DND5R_SOURCE_ONLY_ROSTER": "1"},
            timeout=900,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-500:]))
    data = {}
    for i in range(n):
        for key, v in json.loads((folder / f"{i}.json").read_bytes()).items():
            require(data.setdefault(key, v) == v, "conflicting ability sources")
    expected = set()
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        expected.add(r["source"])
        if r["role"] == "build":
            c = card(root / "cards", r["key"], 13, r["variant"])
            require(digest(c) == r["source"], "wrong named character")
            data[r["source"]] = named(c)
    require(expected == data.keys(), "incomplete joining keys")
    (folder / "extra.json").write_text(json.dumps(data, sort_keys=True), encoding="utf8")
    print(len(expected), digest(data))


def load(root, body, casts, initial, extra, signature):
    prior = roster.load(root, body, casts, initial, PROFILES)
    sources = json.loads((extra / "extra.json").read_bytes())
    require(digest(sources) == signature, "changed healing or reaction input")
    raw = json.loads((body / "bodies.json").read_bytes())
    profiles = json.loads((initial / "profiles.json").read_bytes())
    spell = json.loads((casts / "spells.json").read_bytes())
    index = {}
    for key, group in prior.items():
        for h in group:
            tag = (key, h.entry.seat[: roster.Seat._fields.index("swift")], h.entry[1:], h[1:-1])
            require(index.setdefault(tag, h) == h, "ambiguous hand")
    out = defaultdict(Counter)
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        key = r["key"], r["role"], r["variant"], 13
        k = r["source"]
        c = raw[k]
        skills = actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        seat = (skills, *c[:-1], (tuple(c[-1][0]), tuple(c[-1][1]), c[-1][2]))
        fields = tuple(tuple(x) if isinstance(x, list) else x for x in profiles[k])
        entry = Aid(index[key, seat, tuple(spell[k]), fields], *sources[k])
        out[key][entry] += F(str(r["mass"]))
    require(out.keys() == prior.keys(), "dropped identities")
    for key, counts in out.items():
        total = sum(counts.values())
        back = Counter()
        for a in counts:
            counts[a] /= total
            back[a.hand] += counts[a]
        require(back == prior[key], "changed allocation")
    return dict(out)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, folder, index, n = sys.argv
        (Path(folder) / f"{index}.json").write_text(json.dumps(part(int(index), int(n))), encoding="utf8")
    else:
        extract(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
