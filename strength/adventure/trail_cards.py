"""Reconnect the actual level-13 spells and initiative traits, retaining every opening's weight."""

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

from . import militia_hands as costs
from . import militia_replay as previous
from .chain_catalog import require
from .inputs import full_vocabulary
from .social_roster import EXTRA, actor, todo
from .validation import digest

CURE = "Mass Cure Wounds"
HEAL = "Heal"
SPARE = "Spare the Dying"
MISSILE = "Magic Missile"
SPELLS = (CURE, HEAL, SPARE, MISSILE)


class Supply(NamedTuple):
    aid: costs.Aid
    spells: tuple = ()
    advantage: bool = False
    boost: int = 0

    def apply(self):
        h = self.aid.hand
        return self.aid._replace(
            hand=h._replace(spells=tuple(sorted(set(h.spells).union(dict(self.spells)))))
        )


def stock(c):
    spells = []
    for name in SPELLS:
        if name not in c["known"] or name in c["free"]:
            continue
        if name in (SPARE, MISSILE, HEAL):
            spells.append([name, 0])
        else:
            ability = costs.tier.ABILITIES.get(c["cls"])
            if c["cls"] == "Spellcaster Sidekick":
                ability = {"healer": 4, "mage": 3, "prodigy": 5}.get(c["mode"].split("/")[0])
            require(
                ability is not None and c["stat"][ability] == c["prime"], "read mass cure owner: " + c["cls"]
            )
            spells.append([name, c["prime"]])
    return [spells, c["cls"] == "Barbarian", 0]


def named(c):
    q = inputs(c)
    choices = []
    for spell in SPELLS:
        owner = q["spell_owners"].get(spell)
        if owner and spell in q["known"]:
            choices.append([spell, c["spellcasting"][owner]["mod"] if spell == CURE else 0])
    return [choices, c["levels"].get("Barbarian", 0) >= 7, 0]


def part(i, n):
    out = {}
    with full_vocabulary() as m:
        prep = m[2]
        try:
            with patch.dict(prep.inputs.SKILLS, EXTRA):
                for key, _, lv in [q for q in todo() if q[-1] == 13][i::n]:
                    for _, (h,) in options(key, lv, 0, 0):
                        out[digest(h)] = stock(h)
        finally:
            prep.normal.cache_clear()
    return out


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
                "strength.adventure.trail_cards",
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
        require(not r.exitcode, str(r.stderr[-850:]))
    data = {}
    for i in range(n):
        for k, v in json.loads((folder / f"{i}.json").read_bytes()).items():
            require(data.setdefault(k, v) == v, "price changed")
    expected = set()
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        expected.add(r["source"])
        if r["role"] == "build":
            h = card(root / "cards", r["key"], 13, r["variant"])
            require(digest(h) == r["source"], "changed manuscript")
            data[r["source"]] = named(h)
    require(expected == data.keys(), "incomplete set")
    (folder / "stock.json").write_text(json.dumps(data, sort_keys=True), encoding="utf8")
    print(len(data), digest(data))


def load(root, body, casts, initial, prices, extra, signature):
    old = costs.load(root, body, casts, initial, prices, previous.SIGNATURE)
    stock = json.loads((extra / "stock.json").read_bytes())
    require(digest(stock) == signature, "reconfirm supply")
    fields = json.loads((initial / "profiles.json").read_bytes())
    saves = json.loads((body / "bodies.json").read_bytes())
    dispel = json.loads((casts / "spells.json").read_bytes())
    prices = json.loads((prices / "extra.json").read_bytes())
    keys = {}
    cut = costs.roster.Seat._fields.index("swift")
    for key, values in old.items():
        for a in values:
            h = a.hand
            tag = key, h.entry.seat[:cut], h.entry[1:], h[1:-1], a[1:]
            require(keys.setdefault(tag, a) == a, "non-unique card")
    out = defaultdict(Counter)
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        key = r["key"], r["role"], r["variant"], 13
        src = r["source"]
        b = saves[src]
        skills = actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        seat = skills, *b[:-1], (tuple(b[-1][0]), tuple(b[-1][1]), b[-1][2])
        tag = (
            key,
            seat,
            tuple(dispel[src]),
            tuple(tuple(x) if isinstance(x, list) else x for x in fields[src]),
            tuple(prices[src]),
        )
        choice, adv, mod = stock[src]
        entry = Supply(keys[tag], tuple(map(tuple, choice)), adv, mod)
        out[key][entry] += F(str(r["mass"]))
    require(out.keys() == old.keys(), "lost opening")
    for k, g in out.items():
        scale = sum(g.values())
        prior = Counter()
        for s in g:
            g[s] /= scale
            prior[s.aid] += g[s]
        require(prior == old[k], "changed build distribution")
    return dict(out)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, folder, i, n = sys.argv
        (Path(folder) / f"{i}.json").write_text(json.dumps(part(int(i), int(n))), encoding="utf8")
    else:
        extract(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
