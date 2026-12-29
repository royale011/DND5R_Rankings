"""Test both the new opening and the active day entrypoints, without forging completion."""

import sys
from pathlib import Path
from time import perf_counter_ns as tick
from fractions import Fraction
from strength.adventure import (
    day_ranges,
    mission_registry,
    party_expansion,
    recovery_run,
)
from strength.adventure.chain_catalog import require
from strength.contracts import ENVIRONMENTS
from sheets import SUB
from roster import write, read


def inspect(src, out):
    start = tick()
    out.mkdir()
    tasks = list(day_ranges.days(20))
    registry = mission_registry.targets()
    roles = [(l, k) for (l, k), _ in tasks if l >= 3]
    require(
        len(tasks) == len(registry) == 53 and all(k in registry for k, _ in tasks),
        "changed tasks",
    )
    bindings = []
    for level, key in roles:
        for env in ENVIRONMENTS:
            loc = day_ranges.Coordinate(
                SUB, "archer", env, level, key, "source-only-test"
            )
            target = mission_registry.current(level, key)
            bindings.append(
                [level, key, loc.environment, target.signature, target.proof]
            )
    aliases = tick()
    formation = party_expansion.build(
        out / "compiled", [f"{SUB}:{v}:0:0:0:0" for v in (3, 7, 11, 17)]
    )
    own = read(formation / "packet.json")["selections"]
    require(
        len(own) == 4 and {v["identity"] for v in own.values()} == {SUB}, "altered seat"
    )
    supplied = tick()
    builds = recovery_run.build(out / "cold")
    entries = {}
    for name, p in builds.items():
        choices = read(p / "packet.json")["selections"]
        members = sorted(set(v.get("identity") for v in choices.values()))
        entries[name] = dict(seal=p.name, members=members, admitted=SUB in members)
    finished = tick()
    # This is intentionally a negative control on the real aggregator. Do not
    # use two measured roles to stand in for every missing day or environment.
    try:
        day_ranges.combine(SUB, 20, "source-only-test", {"archer": Fraction(1)}, [])
    except ValueError as e:
        failure = str(e)
    else:
        raise AssertionError("incomplete cohort admitted")
    report = dict(
        schedule=bindings,
        preSubclass=len(tasks) - len(roles),
        taskCount=len(tasks),
        templates=entries,
        controller=formation.name,
        publishError=failure,
        rankEligible=False,
        tableNS=aliases - start,
        compileNS=supplied - aliases,
        scenarioNS=finished - supplied,
        blockNS=tick() - finished,
    )
    write(out / "result.json", report)
    print(len(bindings), entries, failure, report["scenarioNS"], flush=True)


if __name__ == "__main__":
    inspect(*map(Path, sys.argv[1:3]))
