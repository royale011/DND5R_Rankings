"""Match departure choices and actual item/spell inputs to the existing 13th-level cohort."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

from strength.damage import named_cards
from strength.function.named_profiles import inputs
from strength.physical_workers import Job, run_jobs
from strength.resources.cold_cards import options
from strength.storage import ROOT

from . import tier_three_cards as tier
from .chain_catalog import require
from .inputs import full_vocabulary
from .inquiry_cards import Seat, other_seats
from .social_roster import EXTRA, actor, todo
from .validation import digest

CHECKS = (
    "Feather Fall",
    "Fly",
    "Arcane Gate",
    "Dimension Door",
    "Levitate",
    "Misty Step",
    "Polymorph",
    "Mass Healing Word",
    "Healing Word",
    "Lesser Restoration",
    "Aid",
    "Freedom of Movement",
    "Mass Cure Wounds",
    "Shield",
    "Mage Armor",
    "Counterspell",
    "Dispel Magic",
    "Water Walk",
    "Teleport",
    "Word of Recall",
    "Wind Walk",
    "Death Ward",
    "Revivify",
    "Mass Suggestion",
    "Haste",
    "Plane Shift",
    "Telekinesis",
    "Bigby's Hand",
)


class Hand(NamedTuple):
    entry: tier.Entry
    hp: int
    armor: int
    dex: int
    cls: str
    spells: tuple = ()
    slots: tuple = ()
    pact: int = 0
    wings: bool = False
    gear: tuple = ()
    aura: int = 0
    evasion: bool = False
    climbing: bool = False
    running: bool = False
    nine_lives: bool = False

    def knows(self, k):
        return k in self.spells


def helpers():
    guard, guide = other_seats(13)
    return Hand(tier.Entry(guard), 109, 18, 2, "Guard"), Hand(tier.Entry(guide), 82, 15, 3, "Guide")


def port(c):
    return [
        c["hp"],
        c["ac"],
        c["stat"][1],
        c["cls"],
        sorted(set(CHECKS) & set(c["known"])),
        list(c["slots"]),
        0,
        "wings" in c["gear"],
        sorted(c["gear"]),
        max(1, c["stat"][5]) if c["cls"] == "Paladin" else 0,
        c["cls"] in ("Rogue", "Monk"),
        c["cls"] == "Ranger" or (c["cls"] == "Rogue" and c["short"] == "Thief"),
        c["cls"] == "Monk",
    ]


def original(c):
    q = inputs(c)
    levels = c["levels"]
    return [
        c["hit_points"],
        q["ac"],
        c["modifiers"]["dex"],
        c["first_class"],
        sorted(set(CHECKS) & set(q["known"])),
        list(q["normal_slots"]),
        q["pact"]["count"] if q["pact"]["rank"] == 5 else 0,
        "Winged Boots" in c["locked_equipment"],
        sorted(c["locked_equipment"]),
        max(1, c["modifiers"]["cha"]) if levels.get("Paladin", 0) >= 6 else 0,
        max(levels.get("Rogue", 0), levels.get("Monk", 0)) >= 7,
        levels.get("Ranger", 0) >= 6 or c["subclasses"].get("Rogue") == "Thief",
        levels.get("Monk", 0) >= 9 and not q["armor"],
    ]


def collect(j, n):
    result = {}
    with full_vocabulary() as m:
        prep = m[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, _, lv in [x for x in todo() if x[-1] == 13][j::n]:
                    for _, (c,) in options(key, lv, 0, 0):
                        result[digest(c)] = port(c)
        finally:
            prep.normal.cache_clear()
    return result


def build(root, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external work only")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.chapter_hands",
                "part",
                str(out),
                str(i),
                str(n),
            ),
            env={"DND5R_SOURCE_ONLY_ROSTER": "1"},
            timeout=900,
        )
        for i in range(n)
    ]
    for result in run_jobs(jobs, n):
        require(result.exitcode == 0, str(result.stderr[-780:]))
    profiles = {}
    for i in range(n):
        for k, v in json.loads((out / f"{i}.json").read_bytes()).items():
            require(profiles.setdefault(k, v) == v, "ambiguous profile")
    expected = set()
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        expected.add(r["source"])
        if r["role"] == "build":
            c = named_cards.card(root / "cards", r["key"], 13, r["variant"])
            require(digest(c) == r["source"], "changed build")
            profiles[r["source"]] = original(c)
    require(profiles.keys() == expected, "wrong cohort")
    (out / "profiles.json").write_text(json.dumps(profiles, sort_keys=True), encoding="utf8")
    print(len(profiles), digest(profiles))


def load(root, body, casts, folder, signature):
    pins = json.loads(Path(tier.__file__).with_name("tier_three_sources.json").read_bytes())
    prior = tier.groups(root, body, casts, pins)
    extra = json.loads((folder / "profiles.json").read_bytes())
    require(digest(extra) == signature, "departure choices changed")
    raw = json.loads((body / "bodies.json").read_bytes())
    spell = json.loads((casts / "spells.json").read_bytes())
    index = {}
    for key, entries in prior.items():
        for e in entries:
            k = (key, e.seat[: Seat._fields.index("swift")], e[1:])
            require(index.setdefault(k, e) == e, "ambiguous physical hand")
    current = defaultdict(Counter)
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        key = (r["key"], r["role"], r["variant"], 13)
        c = r["source"]
        checks = actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        s = raw[c]
        link = (checks, *s[:-1], (tuple(s[-1][0]), tuple(s[-1][1]), s[-1][2]))
        e = index[key, link, tuple(spell[c])]
        fields = [tuple(x) if isinstance(x, list) else x for x in extra[c]]
        hand = Hand(
            e, *fields, nine_lives=key[0] == "Warlock/Exalted Assembly of the Feline Court/CthulhuTorchlight"
        )
        require(
            hand.slots == e.seat.escape[1] and e.seat.dispel == hand.knows("Dispel Magic"),
            "changed resources",
        )
        current[key][hand] += F(str(r["mass"]))
    require(current.keys() == prior.keys(), "missing roster member")
    for key, entries in current.items():
        weight = sum(entries.values())
        matched = Counter()
        for h in entries:
            entries[h] /= weight
            matched[h.entry] += entries[h]
        require(matched == prior[key], "changed option shares")
    return dict(current)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, folder, i, n = sys.argv
        (Path(folder) / f"{i}.json").write_text(json.dumps(collect(int(i), int(n))), encoding="utf8")
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
