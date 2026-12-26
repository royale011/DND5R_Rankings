"""Reattach funded 13th-level casts without adding spells to a preparation or merging identities."""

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

from .chain_catalog import require
from .inputs import full_vocabulary
from .inquiry_cards import Seat, join
from .social_roster import EXTRA, actor, todo
from .validation import digest

SPELL = "Dispel Magic"
ABILITIES = {
    "Wizard": 3,
    "Artificer": 3,
    "Cleric": 4,
    "Druid": 4,
    "Ranger": 4,
    "Warlock": 5,
    "Bard": 5,
    "Paladin": 5,
    "Sorcerer": 5,
    "Ranger (Revised)": 4,
    "Psion": 3,
    "Magus": 3,
    "Tamer": 5,
    "Illrigger": 5,
}


class Entry(NamedTuple):
    seat: Seat
    casting: int | None = None
    slot: int | None = None
    source: str = "none"
    charges: int = 0


def level(slots):
    return next((i for i, n in enumerate(slots, 1) if i >= 3 and n > 0), None)


def direct(c):
    if SPELL not in c["known"]:
        return [None, None, "none", 0]
    cls = c["cls"]
    stat = ABILITIES.get(cls)
    if cls == "Rogue" and c["short"] == "Arcane Trickster":
        stat = 3
    if cls == "Spellcaster Sidekick":
        stat = {"mage": 3, "healer": 4, "prodigy": 5}.get(c["mode"].split("/")[0])
    require(
        stat is not None and c["prime"] == c["stat"][stat],
        "review casting ability: " + cls + "/" + c["short"],
    )
    rank = level(c["slots"])
    require(rank is not None, "needs a separate non-slot source")
    return [c["stat"][stat], rank, "pact" if cls == "Warlock" else "ordinary", c["slots"][rank - 1]]


def manuscript(c):
    q = inputs(c)
    if SPELL not in q["known"]:
        return [None, None, "none", 0]
    owner = q["spell_owners"][SPELL]
    bonus = c["spellcasting"][owner]["mod"]
    rank = level(c["spell_slots"])
    if rank is not None:
        return [bonus, rank, "ordinary", c["spell_slots"][rank - 1]]
    pact = c["pact_slots"]
    require(pact["count"] and pact["rank"] >= 3, "missing pact slots")
    return [bonus, pact["rank"], "pact", pact["count"]]


def collect(j, n):
    out = {}
    with full_vocabulary() as modules:
        prep = modules[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, _, lv in [t for t in todo() if t[2] == 13][j::n]:
                    for _, (hand,) in options(key, lv, 0, 0):
                        out[digest(hand)] = direct(hand)
        finally:
            prep.normal.cache_clear()
    return out


def extract(root, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external work only")
    out.mkdir()
    jobs = [
        Job(
            str(j),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.tier_three_cards",
                "part",
                str(out),
                str(j),
                str(n),
            ),
            env={"DND5R_SOURCE_ONLY_ROSTER": "1"},
            timeout=600,
        )
        for j in range(n)
    ]
    for job in run_jobs(jobs, n):
        require(job.exitcode == 0, str(job.stderr[-650:]))
    extra = {}
    for j in range(n):
        for key, value in json.loads((out / f"{j}.json").read_bytes()).items():
            require(extra.setdefault(key, value) == value, "conflicting spell assignment")
    original = [r for r in json.loads((root / "openings.json").read_bytes()) if r["level"] == 13]
    for r in original:
        if r["role"] == "build":
            c = named_cards.card(root / "cards", r["key"], 13, r["variant"])
            require(digest(c) == r["source"], "changed manuscript")
            extra[r["source"]] = manuscript(c)
    require(extra.keys() == {r["source"] for r in original}, "hand mismatch")
    (out / "spells.json").write_text(json.dumps(extra, sort_keys=True), encoding="utf8")
    print(len(extra), digest(extra))


def groups(root, body, out, pins):
    base = join(root, body, pins["bodies"])
    extra = json.loads((out / "spells.json").read_bytes())
    require(digest(extra) == pins["spells"], "spell choices changed")
    original = json.loads((root / "openings.json").read_bytes())
    bodies = json.loads((body / "bodies.json").read_bytes())
    lookup = {}
    for key, choices in base.items():
        if key[-1] == 13:
            for s in choices:
                sign = (key, s.actor, *s[1 : Seat._fields.index("swift")])
                require(lookup.setdefault(sign, s) == s, "unconfirmed body signature")
    result = defaultdict(Counter)
    for r in original:
        if r["level"] != 13:
            continue
        key = (r["key"], r["role"], r["variant"], 13)
        profile = actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        raw = bodies[r["source"]]
        seat = lookup[(key, profile, *raw[:-1], (tuple(raw[-1][0]), tuple(raw[-1][1]), raw[-1][2]))]
        entry = Entry(seat, *extra[r["source"]])
        require((entry.source != "none") == seat.dispel, "different preparations")
        result[key][entry] += F(str(r["mass"]))
    require(result.keys() == {k for k in base if k[-1] == 13}, "missing level")
    for key, choices in result.items():
        total = sum(choices.values())
        marginal = Counter()
        for entry in choices:
            choices[entry] /= total
            marginal[entry.seat] += choices[entry]
        require(marginal == base[key], "different skill weights")
    return dict(result)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, path, j, n = sys.argv
        (Path(path) / f"{j}.json").write_text(json.dumps(collect(int(j), int(n))), encoding="utf8")
    else:
        extract(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
