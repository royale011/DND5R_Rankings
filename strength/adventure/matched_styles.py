"""Paired and independently varying styles answer different questions.

Keep all arithmetic rational until display. Only the verified level-13 slice is
eligible for this diagnostic, never the full career or official leaderboard.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from strength.adventure import choice_balance as decisions
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest

LEVEL = 13
PLANS = ("archer", "front")
JOBS = ("road", "giant")


@dataclass(frozen=True)
class Input:
    opening: str
    identity: str
    role: str
    grid: str
    exit: str
    repeat: int
    data: tuple

    def cells(self):
        require(
            self.role in PLANS
            and decisions.text(self.identity)
            and decisions.text(self.opening)
            and self.grid in ("square", "alternating")
            and self.exit in ("same", "fast")
            and type(self.repeat) is int
            and self.repeat in (1, 2, 4, 8)
            and type(self.data) is tuple
            and len(self.data) == 2,
            "invalid matched role",
        )
        stamp = digest([LEVEL, self.opening, self.grid, self.exit, self.repeat])
        for task, (party, reserve) in zip(JOBS, self.data, strict=True):
            require(
                type(party) is F
                and type(reserve) is F
                and 0 <= party <= 1
                and 0 <= reserve <= 1,
                "unbound observation",
            )
            yield decisions.Cell(self.role, task, stamp, party, reserve)


@dataclass(frozen=True)
class Evaluation:
    panel: str
    subject: str
    shares: tuple
    by_task: tuple
    rate: decisions.Reading


@dataclass(frozen=True)
class Matched:
    averaged: F
    same: tuple
    independent: tuple
    by_role: tuple
    threshold: F | None

    @property
    def switched(self):
        return self.same[0] < 0 < self.same[1]


def allocation(records, w=F(1, 2)):
    require(
        type(w) is F and 0 < w < 1 and set(records) == set(PLANS),
        "missing declared style",
    )
    return decisions.Schedule(
        [decisions.Route(p, (p,), records[p]) for p in PLANS],
        shares={(): {PLANS[0]: 1 - w, PLANS[1]: w}},
    )


def score(rows, history, w=F(1, 2)):
    plan = allocation(history, w)
    cells = []
    labels = set()
    for row in rows:
        require(isinstance(row, Input), "unknown input")
        labels.add(row.identity)
        cells.extend(row.cells())
    require(len(labels) == 1, "mixed witnesses")
    rating = plan.score(cells, JOBS)
    known = {(cell.path, cell.job): (cell.party, cell.replacement) for cell in cells}
    require(set(known) == set(product(PLANS, JOBS)), "missing task")
    return Evaluation(
        cells[0].environment,
        next(iter(labels)),
        tuple(sorted(plan.mass.items())),
        tuple((role, job, *known[role, job]) for role, job in product(PLANS, JOBS)),
        rating,
    )


def compare(left, right):
    require(
        left.panel == right.panel
        and left.shares == right.shares
        and [(p, t, r) for p, t, _, r in left.by_task]
        == [(p, t, r) for p, t, _, r in right.by_task],
        "unmatched condition, style shares or reserve",
    )
    a, b = dict(left.rate.means), dict(right.rate.means)
    require(set(a) == set(b) == set(PLANS), "partial comparison")
    x, y = delta = tuple(a[k] - b[k] for k in PLANS)
    free = decisions.contrast(left.rate, right.rate)
    aligned = sum(dict(left.shares)[k] * (a[k] - b[k]) for k in PLANS)
    require(
        free.point == aligned
        and free.low <= min(delta) <= aligned <= max(delta) <= free.high,
        "inequivalent endpoints",
    )
    return Matched(
        aligned,
        (min(delta), max(delta)),
        (free.low, free.high),
        delta,
        x / (x - y) if x * y < 0 else None,
    )


def alternatives(result):
    # The first expression is inadmissible as a build. It quantifies how much
    # an oracle changing career between the two jobs would add.
    jobs = {(p, t): own - reserve for p, t, own, reserve in result.by_task}
    oracle = sum(max(jobs[p, t] for p in PLANS) for t in JOBS) / len(JOBS)
    require(oracle >= result.rate.high, "inconsistent diagnostic")
    return oracle - result.rate.high
