"""One proposal per decision. Only the team's observations and legal actions enter this process."""

import hashlib
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns as now


@dataclass(frozen=True, slots=True)
class Member:
    hp: int
    maximum: int
    speed: int
    bonus_dash: bool
    climb: bool
    wall: bool
    reroll: bool
    inspired: bool
    athletics: int
    armor: int
    transport: bool
    approach: int
    side: int

    def rounds(self, depth):
        # An unopposed Dash. Never price a wall run with an unsupported stop.
        budget = self.speed * (2 + int(self.bonus_dash))
        ordinary = not self.climb and not (
            self.wall and self.approach + depth <= budget
        )
        distance = self.approach + depth * (1 + int(ordinary))
        return (distance + budget - 1) // budget

    def reserve(self, rope):
        return (0 if rope else -self.athletics, -self.hp, -self.armor)

    @property
    def bloodied(self):
        return 2 * self.hp <= self.maximum


CRITERIA = (
    "transport",
    "descent",
    "contactHealth",
    "saveOption",
    "carrierHealth",
    "transfer",
    "split",
    "contactAthletics",
    "contactHP",
    "contactAC",
    "carrierAthletics",
    "carrierHP",
    "carrierAC",
    "nearContact",
    "sideContact",
    "nearCarrier",
    "sideCarrier",
)


def priorities(crew, rope, depth, options):
    pace = {i: v.rounds(depth) for i, v in crew.items()}
    lone = sum(p.transport for p in crew.values()) == 1
    values = {}
    for candidate in options:
        a, b, n = candidate
        carrier, first = crew[a], crew[b]
        values[tuple(candidate)] = (
            int(lone and first.transport),
            max(pace[a], pace[b]),
            int(first.bloodied),
            int(not (first.reroll or first.inspired)),
            int(carrier.bloodied),
            n,
            int(a != b),
            *first.reserve(rope),
            *carrier.reserve(rope),
            first.approach,
            first.side,
            carrier.approach,
            carrier.side,
        )
    return values


def choose(crew, rope, depth, options):
    ranks = priorities(crew, rope, depth, options)
    if (
        not ranks
        or len(ranks) != len(options)
        or len(set(ranks.values())) != len(ranks)
    ):
        raise ValueError("unresolved or duplicate proposal")
    pick = min(ranks, key=ranks.get)
    return pick, ranks[pick]


def parse(data):
    if set(data) != {"people", "rope", "depth", "offers", "current"}:
        raise ValueError("unexpected information")
    crew = {key: Member(**m) for key, m in data["people"]}
    if (
        len(crew) != len(data["people"])
        or len(crew) != 4
        or data["current"] not in crew
        or type(data["rope"]) is not bool
        or type(data["depth"]) is not int
        or data["depth"] <= 0
        or len(data["offers"]) != 16
        or {(a, b) for a, b, _ in data["offers"]}
        != {(a, b) for a in crew for b in crew}
        or any(c != int(a != data["current"]) for a, b, c in data["offers"])
    ):
        raise ValueError("changed study domain")
    for p in crew.values():
        if not (
            0 < p.hp <= p.maximum
            and p.speed > 0
            and p.approach >= 0
            and all(
                type(b) is bool
                for b in (
                    p.bonus_dash,
                    p.climb,
                    p.wall,
                    p.reroll,
                    p.inspired,
                    p.transport,
                )
            )
        ):
            raise ValueError("unknown ability")
    return crew, data["rope"], data["depth"], data["offers"]


def pin(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(only, out):
    start = now()
    jobs = json.loads(only.read_bytes())
    before = now()
    inputs = [parse(job) for job in jobs]
    prepared = now()
    selected = [choose(*items) for items in inputs]
    stop = now()
    here = Path(__file__).parent
    manifest = dict(
        eligible=False,
        plan=pin(here / "plan.md"),
        choice=pin(Path(__file__)),
        observations=pin(only),
        order=CRITERIA,
        entries=selected,
    )
    with out.open("xb") as f:
        f.write(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode())
        f.flush()
        os.fsync(f.fileno())
    check = json.loads(out.read_bytes())
    if check != json.loads(json.dumps(manifest)):
        raise ValueError("short write")
    print(
        json.dumps(
            dict(
                rows=len(inputs),
                selection=pin(out),
                readNS=before - start,
                parseNS=prepared - before,
                chooseNS=stop - prepared,
                totalNS=now() - start,
            )
        )
    )


if __name__ == "__main__":
    run(*(Path(x) for x in sys.argv[1:]))
