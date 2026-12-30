"""An outcome-independent tree of representative decisions.

A node receives the same share regardless of its number of descendants.
Freeze one complete growth record per leaf. Reusing an identical record
under a second name cannot increase a branch's mass. Keep rules/parties
in separate panels and average a path only after all jobs are measured.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from .chain_catalog import require


@dataclass(frozen=True, slots=True)
class Route:
    path: str
    decisions: tuple[str, ...]
    history: str


@dataclass(frozen=True, slots=True)
class Cell:
    path: str
    job: str
    environment: str
    party: F
    replacement: F


@dataclass(frozen=True, slots=True)
class Reading:
    point: F
    low: F
    high: F
    means: tuple

    @property
    def flips(self):
        return self.low < 0 < self.high


def text(name):
    return isinstance(name, str) and name and name.strip() == name


def number(value):
    require(type(value) in (int, float, F), "invalid measurement")
    return F(str(value)) if type(value) == float else F(value)


def weights(keys, values=None):
    keys = tuple(keys)
    require(
        keys and len(set(keys)) == len(keys) and all(text(k) for k in keys),
        "missing or duplicate alternatives",
    )
    if values is None:
        return dict.fromkeys(keys, F(1, len(keys)))
    require(set(values) == set(keys), "undeclared or absent choice")
    result = {k: number(v) for k, v in values.items()}
    require(min(result.values()) > 0 and sum(result.values()) == 1, "shares do not conserve mass")
    return result


class Schedule:
    def __init__(self, plans, *, shares=None):
        # history is the canonical source key of the entire path, not
        # the opening's name, level-local spell list, or a score.
        self.paths = {}
        self.aliases = {}
        self.mass = {}
        self.nodes = {}
        histories = {}
        for route in plans:
            require(
                isinstance(route, Route)
                and text(route.path)
                and text(route.history)
                and type(route.decisions) is tuple
                and route.decisions
                and all(text(k) for k in route.decisions),
                "incomplete route",
            )
            history = histories.setdefault(route.history, route)
            require(history.decisions == route.decisions, "duplicate history in multiple groups")
            require(
                self.aliases.setdefault(route.path, history.path) == history.path, "label has multiple owners"
            )
            require(self.paths.setdefault(history.path, history) == history, "different path")
        allotment = dict(shares or {})

        def allocate(prefix, remaining, share):
            self.nodes[prefix] = share
            groups = {}
            for route in remaining:
                if len(route.decisions) == len(prefix):
                    require(len(remaining) == 1, "overlapping plans or missing decision level")
                    self.mass[route.path] = share
                    return
                groups.setdefault(route.decisions[len(prefix)], []).append(route)
            portion = weights(groups, allotment.pop(prefix, None))
            for k, v in groups.items():
                allocate((*prefix, k), v, share * portion[k])

        allocate((), list(self.paths.values()), F(1))
        require(not allotment and sum(self.mass.values()) == 1, "unbound share")

    def describe(self, values):
        require(set(values) == set(self.paths), "incomplete route observations")
        rates = {k: number(v) for k, v in values.items()}
        point = sum(rates[k] * w for k, w in self.mass.items())
        return Reading(point, min(rates.values()), max(rates.values()), tuple(sorted(rates.items())))

    def score(self, observations, jobs, *, job_shares=None):
        prices = weights(jobs, job_shares)
        data = {}
        panels = set()
        peers = {}
        for x in observations:
            require(
                isinstance(x, Cell) and x.path in self.aliases and x.job in prices and text(x.environment),
                "foreign observation",
            )
            panels.add(x.environment)
            k = (self.aliases[x.path], x.job)
            pair = (number(x.party), number(x.replacement))
            require(peers.setdefault(x.job, pair[1]) == pair[1], "replacement changed with candidate")
            require(data.setdefault(k, pair) == pair, "duplicate outcomes disagree")
        require(
            len(panels) == 1 and data.keys() == set(product(self.paths, prices)),
            "missing cell or mixed condition",
        )
        return self.describe(
            {p: sum((data[p, j][0] - data[p, j][1]) * w for j, w in prices.items()) for p in self.paths}
        )


def contrast(left, right):
    # Only compare after validating shared environments and denominators.
    # The extrema describe alternative whole paths, never sampling error.
    return Reading(left.point - right.point, left.low - right.high, left.high - right.low, ())


def fields(result):
    return {
        "point": float(result.point),
        "low": float(result.low),
        "high": float(result.high),
        "flips": int(result.flips),
    }
