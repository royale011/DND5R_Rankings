"""Read only committed effects, then compare *delivered* objectives, never trigger counts.

Adapters prove the physical conditions, source, actual use and causal link.
An opportunity to help is not a delivered objective. No controller sees this module.
"""

import json
import subprocess
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from types import MappingProxyType

from . import marginal, paired_outcomes
from .field_profiles import require
from .live_pilot import HERE
from .validation import digest


@dataclass(frozen=True, order=True)
class Point:
    at: int
    step: int

    def __post_init__(self):
        require(
            all(type(n) is int and n >= 0 for n in (self.at, self.step)),
            "invalid event position",
        )


@dataclass(frozen=True)
class Action:
    actor: str
    name: str
    when: Point
    passed: bool | None = None
    paid: bool | None = None  # None means this action has no separate payment.

    def __post_init__(self):
        require(
            isinstance(self.when, Point)
            and all(type(v) is str and v for v in (self.actor, self.name))
            and all(v is None or type(v) is bool for v in (self.passed, self.paid)),
            "not a completed action",
        )


@dataclass(frozen=True)
class Trigger:
    source: str
    action: str
    response: str
    requires: str  # attempts must be explicit in the adapter, never a default

    def __post_init__(self):
        require(
            all(type(s) is str and s for s in (self.source, self.action, self.response))
            and self.requires in ("attempt", "pass", "paid"),
            "unsourced or unknown trigger",
        )


def causes(crew, rules, completed, response):
    """Which party actions can account for ONE witnessed response?

    Only pass actions satisfying the binding's location, target and opportunity
    constraints. A responder cannot authorize its own or an earlier response.
    """
    require(
        crew and len(set(crew)) == len(crew) and isinstance(response, Action),
        "bad parties",
    )
    return tuple(
        a
        for a in completed
        if a.actor in crew
        and a.when < response.when
        and a.paid is not False
        and any(
            (r.action, r.response) == (a.name, response.name)
            and (
                r.requires == "attempt"
                or r.requires == "pass"
                and a.passed is True
                or r.requires == "paid"
                and a.paid is True
            )
            for r in rules
        )
    )


@lru_cache(1)
def layouts():
    """Take weights and explicit denominators from the existing task contracts."""
    script = """import {cardContracts,cardContract} from './card_contracts.mjs';
    const out=[];
    for(const [day,card] of Object.entries(cardContracts))
      for(const level of card.levels?Object.keys(card.levels).map(Number):[null]){
        const parts=cardContract(day,level).parts.map(({id,weight,test})=>[id,weight,
          test[0]==='mean'?test.length-1:test[0]==='members'&&test[1]==='mean'?test[3]:1]);
        out.push([day,level,parts]);
      }
    console.log(JSON.stringify(out));"""
    data = json.loads(
        subprocess.check_output(
            ["node", "--v8-pool-size=1", "--input-type=module", "-e", script], cwd=HERE
        )
    )
    result = {}
    for day, level, parts in data:
        weights = {}
        for name, (n, d), size in parts:
            require(
                type(size) is int and size > 0 and n > 0 and d > 0,
                "missing denominator",
            )
            for i in range(size):
                key = name if size == 1 else f"{name}/{i+1}"
                require(key not in weights, "repeated component")
                weights[key] = F(n, d * 100 * size)
        require(
            sum(weights.values()) == 1 and (day, level) not in result,
            "invalid card weights",
        )
        result[day, level] = tuple(weights.items())
    require(
        len(result) == 23
        and {d for d, _ in result}
        == {str(t) + k for t in range(1, 5) for k in "ABCDE"},
        "missing day or level",
    )
    return MappingProxyType(result)


def weights(day, level):
    require(type(level) is int and 1 <= level <= 20, "use the actual level")
    parts = layouts().get((day, level if day == "4E" else None))
    require(parts is not None, "unknown day or level")
    return dict(parts)


@dataclass(frozen=True)
class Reading:
    day: str
    level: int
    seed: int
    condition: str
    values: tuple
    low: F
    high: F


def reading(day, level, seed, condition, parts):
    """Use only final, attributable task verdicts. False requires proof of loss."""
    spec = weights(day, level)
    require(
        type(seed) is int
        and 0 <= seed < 2**32
        and type(condition) is str
        and condition
        and isinstance(parts, dict)
        and parts.keys() == spec.keys(),
        "incomplete day or condition",
    )
    require(
        all(v is None or type(v) is bool for v in parts.values()),
        "need delivered, lost or unresolved",
    )
    low = sum((w for k, w in spec.items() if parts[k] is True), F(0))
    high = low + sum((w for k, w in spec.items() if parts[k] is None), F(0))
    return Reading(
        day, level, seed, condition, tuple((k, parts[k]) for k in spec), low, high
    )


def paired(reference, subject):
    """An equal result cancels only that component. Equal gaps remain gaps."""

    def check(rows):
        seen = {}
        for r in rows:
            require(
                isinstance(r, Reading)
                and r.seed not in seen
                and r == reading(r.day, r.level, r.seed, r.condition, dict(r.values)),
                "invalid receipt or duplicate opening",
            )
            seen[r.seed] = r
        return seen

    left, right = map(check, (reference, subject))
    require(left and left.keys() == right.keys(), "different openings")
    base = next(iter(left.values()))
    require(
        all(
            (r.day, r.level, r.condition) == (base.day, base.level, base.condition)
            for r in (*left.values(), *right.values())
        ),
        "changed decision or environment",
    )

    def triples(rows):
        return [(r.seed, r.low, r.high) for r in rows.values()]

    totals = marginal.contrast(triples(left), triples(right))
    by = {}
    for i, (part, _) in enumerate(base.values):
        by[part] = paired_outcomes.compare(
            *([(n, r.values[i][1]) for n, r in rows.items()] for rows in (left, right))
        )
    spec = weights(base.day, base.level)
    for k in ("low", "high"):
        require(
            sum(spec[p] * res["delta_" + k] for p, res in by.items())
            == totals[k] * len(left),
            "mismatched bounds",
        )
        totals[k] = str(totals[k])
    return {
        "bounds": totals,
        "parts": by,
        "condition": digest([base.day, base.level, base.condition, sorted(left)]),
        "rankEligible": False,
    }
