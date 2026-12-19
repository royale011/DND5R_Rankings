"""Additional saves and field-control options, only from paid, pre-existing hands."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import trail_cards as base
from .chain_catalog import require
from .trail_trials import SIGNATURE
from .validation import digest

WALL = "Wall of Force"
PATTERN = "Hypnotic Pattern"
HOLD = "Hold Monster"
BANISH = "Banishment"
CHOICES = (WALL, PATTERN, HOLD, BANISH)


class Kit(NamedTuple):
    origin: base.Supply
    strength_save: int
    controls: tuple
    adept: bool = False

    def apply(self):
        a = self.origin.apply()
        return a._replace(
            hand=a.hand._replace(spells=tuple(sorted(set(a.hand.spells) | dict(self.controls).keys())))
        )


def stock(c):
    return [
        c["save"][0],
        bool(c.get("evocation")),
        [[k, c["dc"]] for k in CHOICES if k in c["known"] and k not in c["free"]],
    ]


def named(c):
    q = base.inputs(c)
    opts = []
    for k in CHOICES:
        owner = q["spell_owners"].get(k)
        if k in q["known"] and owner and k not in q["free"]:
            opts.append([k, c["spellcasting"][owner]["dc"]])
    return [q["saves"][0], False, opts]


def shard(i, n):
    # Use the same inventory enumeration and source digest as trail_cards.
    with patch.object(base, "stock", stock):
        return base.part(i, n)


def extract(root, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external workspace")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.station_cards",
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
    for r in run_jobs(jobs, n):
        require(not r.exitcode, str(r.stderr[-650:]))
    data = {}
    for i in range(n):
        for k, v in json.loads((out / f"{i}.json").read_bytes()).items():
            require(data.setdefault(k, v) == v, "changed save")
    wanted = set()
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        wanted.add(r["source"])
        if r["role"] == "build":
            h = base.card(root / "cards", r["key"], 13, r["variant"])
            require(digest(h) == r["source"], "changed manuscript")
            data[r["source"]] = named(h)
    require(wanted == data.keys(), "lost caster")
    (out / "controls.json").write_text(json.dumps(data, sort_keys=True), encoding="utf8")
    print(len(data), digest(data))


def load(root, body, casts, initial, prices, stock, extra, signature):
    old = base.load(root, body, casts, initial, prices, stock, SIGNATURE)
    new = json.loads((extra / "controls.json").read_bytes())
    require(digest(new) == signature, "changed initiative card")
    physical = json.loads((initial / "profiles.json").read_bytes())
    saves = json.loads((body / "bodies.json").read_bytes())
    ability = json.loads((casts / "spells.json").read_bytes())
    prices = json.loads((prices / "extra.json").read_bytes())
    stock = json.loads((stock / "stock.json").read_bytes())
    cut = base.costs.roster.Seat._fields.index("swift")
    index = {}
    for key, g in old.items():
        for item in g:
            a = item.aid
            h = a.hand
            tag = key, h.entry.seat[:cut], h.entry[1:], h[1:-1], a[1:], item[1:]
            require(index.setdefault(tag, item) == item, "ambiguous source")
    out = defaultdict(Counter)
    for r in json.loads((root / "openings.json").read_bytes()):
        if r["level"] != 13:
            continue
        k = r["key"], r["role"], r["variant"], 13
        src = r["source"]
        b = saves[src]
        skills = base.actor(r["scores"], r["trained"], r["rogue"], r["silver"])
        seat = skills, *b[:-1], (tuple(b[-1][0]), tuple(b[-1][1]), b[-1][2])
        choices, adv, mod = stock[src]
        tag = (
            k,
            seat,
            tuple(ability[src]),
            tuple(tuple(x) if isinstance(x, list) else x for x in physical[src]),
            tuple(prices[src]),
            (tuple(map(tuple, choices)), adv, mod),
        )
        strength, adept, extra_spells = new[src]
        entry = Kit(index[tag], strength, tuple(map(tuple, extra_spells)), adept)
        out[k][entry] += F(str(r["mass"]))
    require(old.keys() == out.keys(), "lost career")
    for key, g in out.items():
        total = sum(g.values())
        check = Counter()
        for h in g:
            g[h] /= total
            check[h.origin] += g[h]
        require(check == old[key], "changed option weight")
    return dict(out)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        _, _, out, index, n = sys.argv
        (Path(out) / f"{index}.json").write_text(json.dumps(shard(int(index), int(n))), encoding="utf8")
    else:
        extract(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
