"""Equal weight per full trio rotation. Do not use a rotation as two legacy fixed teams."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations

from strength.adventure import repeated_scoring as scoring
from strength.adventure.chain_catalog import require
from strength.adventure.watch_teams import CLASSES, POSITIONS, TRIOS

VERSION = "four-person-rotation-v1"


@dataclass(frozen=True)
class Start:
    seed: int
    order: tuple[int, ...]
    trio: tuple[str, ...]

    def __post_init__(self):
        require(
            type(self.seed) is int
            and 0 <= self.seed < 2**32
            and type(self.order) is tuple
            and all(type(i) is int for i in self.order)
            and self.order in POSITIONS
            and type(self.trio) is tuple
            and self.trio in TRIOS,
            "unauthenticated team",
        )


def validate(batch):
    require(
        type(batch) is tuple
        and len(batch) == len(TRIOS)
        and all(isinstance(x, Start) for x in batch)
        and {s.trio for s in batch} == set(TRIOS),
        "missing or repeated trio",
    )
    few = batch[:26]
    require(
        Counter(z for s in few for z in combinations(s.trio, 2))
        == Counter(combinations(CLASSES, 2)),
        "unbalanced first 26",
    )
    for k in range(0, len(batch), 13):
        require(
            Counter(x for s in batch[k : k + 13] for x in s.trio)
            == Counter(dict.fromkeys(CLASSES, 3)),
            "unbalanced block",
        )
    for k in range(0, len(batch), 24):
        block = batch[k : k + 24]
        require(len({a.order for a in block}) == len(block), "unbalanced positions")


@dataclass(frozen=True)
class Rotation:
    batches: tuple[tuple[Start, ...], tuple[Start, ...]]
    pilot: tuple[int, ...] = ()

    def __post_init__(self):
        require(
            type(self.batches) is tuple
            and len(self.batches) == 2
            and type(self.pilot) is tuple,
            "two rotations",
        )
        for b in self.batches:
            validate(b)
        ids = tuple(x.seed for b in self.batches for x in b) + self.pilot
        require(
            all(type(x) is int and 0 <= x < 2**32 for x in ids)
            and len(set(ids)) == len(ids),
            "reused opening or pilot",
        )

    def compare(self, design, left, right):
        # Each side supplies its own binding. Sharing a seed alone is
        # insufficient when one roster, opening position or trio differs.
        require(isinstance(design, scoring.Design), "missing replay design")
        starts = self.batches[0] + self.batches[1]

        def align(witnesses):
            rows = {}
            for s, tree in witnesses:
                require(isinstance(s, Start) and s not in rows, "duplicate receipt")
                rows[s] = tree
            require(
                rows.keys() == set(starts),
                "other team, missing observation or extra trial",
            )
            return rows

        own, ref = map(align, (left, right))
        pairs = [scoring.Pair(x.seed, own[x], ref[x]) for x in starts]
        # This adapter supplies evidence. It never creates a publication Term.
        return scoring.cohort(design, (s.seed for s in starts), pairs)


def summarize(rows):
    require(len(rows) in (len(TRIOS), len(TRIOS) * 2), "incomplete rotation")
    bounds = scoring.paired_bounds(rows)
    n = len(rows)
    actor = sum((x.own[0] for x in rows), F()) / n
    ref = sum((x.ref[0] for x in rows), F()) / n
    confirmed = actor - ref
    require(bounds["low"] <= confirmed <= bounds["high"], "contrast bounds")
    signs = Counter()
    for x in rows:
        change = x.confirmed
        signs["gain" if change > 0 else "loss" if change < 0 else "tied"] += 1
    return {
        "n": n,
        "confirmed": actor,
        "reference": ref,
        "net": confirmed,
        "low": bounds["low"],
        "high": bounds["high"],
        "gain": signs["gain"],
        "loss": signs["loss"],
        "tied": signs["tied"],
        "rankEligible": False,
    }
