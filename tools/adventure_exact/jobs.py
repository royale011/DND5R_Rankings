"""Enumerate the complete cost model without an object for every roll.

No per-case outcome or effective launch condition is inferred from a position.
Reference, environments, groups and both enemy routes remain identifiable.
"""

import json
import sys
from bisect import bisect_right
from dataclasses import astuple, dataclass
from pathlib import Path
from time import perf_counter

from strength.adventure import (
    capacity_shelves,
    current_openings,
    opening_pilot,
    review_budget,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.rotation_scoring import Rotation, Start
from strength.adventure.validation import digest, encode
from strength.contracts import ENVIRONMENTS
from strength.storage import ROOT, checksum


@dataclass(frozen=True, slots=True)
class Group:
    day: str
    level: int
    label: str
    variant: str
    families: int
    exits: int
    receipt: str

    @property
    def width(self):
        return self.exits * 2 * 572

    @property
    def count(self):
        return (self.families + 1) * self.width

    def offset(self, seat, env, start, arm):
        require(
            0 <= seat <= self.families
            and env in range(2)
            and start in range(572)
            and arm in range(self.exits),
            "out of scope",
        )
        return ((env * 572 + start) * (self.families + 1) + seat) * self.exits + arm

    def decode(self, n):
        require(0 <= n < self.count, "invalid local slot")
        pair, arm = divmod(n, self.exits)
        group, seat = divmod(pair, self.families + 1)
        env, start = divmod(group, 572)
        return seat, env, start, arm


class Layout:
    def __init__(self, books):
        roster = tuple(Start(*row) for row in opening_pilot.draws())
        rotation = Rotation((roster[:286], roster[286:]))
        self.starts = rotation.batches[0] + rotation.batches[1]
        self.groups = []
        self.ends = []
        self.offsets = {}
        self.total = 0
        self.own = 0
        self.actors = set()
        menus = {}
        for r in data(current_openings.FAMILIES):
            lv = int(r["level"])
            key = r["identity"], r["variant"]
            count = int(r["families"])
            m = menus.setdefault(lv, {})
            require(key not in m and count > 0, "ambiguous hand")
            m[key] = (count, r["digest"])
            self.actors.add(key[0])
        records = [
            json.loads(line)
            for file in books.glob("*.jsonl")
            for line in file.read_bytes().splitlines()
        ]
        actual = capacity_shelves.summarize(records)
        known = data(review_budget.base.PUBLIC / "shelves.csv")
        require(
            len(known) == len(actual)
            and all(
                all(str(n) == reference[k] for k, n in item.items())
                for item, reference in zip(actual, known, strict=True)
            ),
            "unverified shelf",
        )
        for key, level, shelf, window in records:
            if shelf == "related":
                require((key, shelf) not in menus[level], "duplicated additional resource")
                menus[level][key, shelf] = tuple(window[0][:2])
            else:
                require(
                    shelf == "same" and menus[level][key, ""] == tuple(window[0][:2]),
                    "different input",
                )
        for day, card in review_budget.menu().items():
            lv = card["level"]
            before = self.total
            for (k, v), (size, h) in sorted(menus[lv].items()):
                span = Group(day, lv, k, v, size, card["conditions"], h)
                require(
                    span.width == card["assigned"] and span.exits == (2 if day == "3A" else 1),
                    "mixed scene",
                )
                self.groups.append(span)
                self.offsets[day, k, v] = self.total
                self.total += span.count
                self.own += span.count - span.width
                self.ends.append(self.total)
            require(
                self.total - before == (card["routes"] + card["profiles"]) * card["assigned"],
                "different estimates",
            )
        require(
            (self.total, self.own, len(self.actors)) == (248039792, 211898544, 568),
            "changing universe",
        )

    def row(self, n):
        require(type(n) is int and 0 <= n < self.total, "invalid position")
        i = bisect_right(self.ends, n)
        span = self.groups[i]
        seat, env, start, arm = span.decode(n - self.offsets[span.day, span.label, span.variant])
        return span, seat, ENVIRONMENTS[env], self.starts[start], arm

    def blocks(self, target=2048):
        """Only cut between complete groups of the same four seats and the two roads."""
        require(type(target) is int and target > 0, "invalid grain")
        for g, stop in zip(self.groups, self.ends, strict=True):
            cohort = (g.families + 1) * g.exits
            step = max(1, target // cohort) * cohort
            for n in range(stop - g.count, stop, step):
                yield n, min(n + step, stop)

    def recipe(self):
        return {
            "source": checksum(current_openings.FAMILIES),
            "groups": [astuple(g) for g in self.groups],
            "env": ENVIRONMENTS,
            "rotation": [astuple(s) for s in self.starts],
            "rankEligible": False,
        }


def verify(index):
    require(len(index.offsets) == len(index.ends), "duplicate route")
    # For each possible shape, exercise the entire offset space. Each group
    # reuses its shape's bijection. Ranges are disjoint and adjacent.
    shapes = {}
    for g, end in zip(index.groups, index.ends, strict=True):
        start = index.offsets[g.day, g.label, g.variant]
        require(
            end - start == g.count and index.row(start)[0] == index.row(end - 1)[0] == g,
            "wrong group",
        )
        shapes.setdefault((g.families, g.exits), g)
    for g in shapes.values():
        for n in range(g.count):
            require(g.offset(*g.decode(n)) == n, "non-invertible")
    cursor = 0
    count = 0
    for lo, hi in index.blocks():
        a, b = index.row(lo), index.row(hi - 1)
        require(
            cursor == lo < hi
            and a[0] == b[0]
            and a[1] == 0
            and b[1] == a[0].families
            and a[-1] == 0
            and b[-1] == a[0].exits - 1,
            "partial reservation",
        )
        cursor = hi
        count += 1
    require(cursor == index.total, "truncated panel")
    return len(shapes), count


def make(books, out):
    from vault import BLOCK, codec, unpack

    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir()
    t = perf_counter()
    table = Layout(books)
    ready = perf_counter() - t
    shapes, batches = verify(table)
    proof = table.recipe()
    raw = encode(proof)
    size = 0
    for i, lo in enumerate(range(0, len(raw), BLOCK)):
        piece = raw[lo : lo + BLOCK]
        encoded = codec(piece, 3)
        require(unpack(encoded, len(piece)) == piece, "bad index")
        (out / f"plan{i}").write_bytes(encoded)
        size += len(encoded)
    receipt = {
        "subjects": len(table.actors),
        "groups": len(table.groups),
        "positions": table.total,
        "parties": table.own,
        "shapes": shapes,
        "packets": batches,
        "ready": ready,
        "elapsed": perf_counter() - t,
        "plain": len(raw),
        "saved": size,
        "key": digest(proof),
        "rankEligible": False,
    }
    print(receipt)
    (out / "counts.json").write_bytes(encode(receipt))


if __name__ == "__main__":
    make(*map(Path, sys.argv[1:]))
