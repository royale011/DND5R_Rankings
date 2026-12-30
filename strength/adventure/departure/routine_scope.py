"""Source exposure only. A represented choice is never evidence of a live familiar or paid component."""

import gzip
import json
import sys
from math import fsum
from pathlib import Path

from strength.adventure import career_replay, inputs, portfolio_scan
from strength.physical_workers import Job, run_jobs
from strength.resources.cold_cards import options
from strength.storage import ROOT


def describe(p, spells):
    keys = set(p["known"])
    rituals = set(p["ritual"])
    material = []
    missing = []
    for n in sorted(keys | rituals):
        if n not in spells:
            missing.append(n)
            continue
        item = spells[n].get("components", {}).get("m")
        if isinstance(item, dict) and (item.get("cost", 0) > 0 or item.get("consume") is True):
            material.append(n)
    return dict(
        familiar="Find Familiar" in keys | rituals,
        read="Comprehend Languages" in keys,
        ritual="Comprehend Languages" in rituals,
        missile="Magic Missile" in keys,
        clair="Clairvoyance" in keys,
        listedCost=material,
        unclassified=missing,
    )


def part(path, l):
    subjects = portfolio_scan.roster()
    data = []
    with inputs.full_vocabulary() as modules:
        spells = modules[2].inputs.SPELL
        for key, (role, cap) in sorted(subjects.items()):
            if l > cap:
                continue
            choices = options(key, l, 0, 0)
            if abs(fsum(x[0] for x in choices) - 1) > 1e-8:
                raise ValueError("mass")
            items = [
                dict(share=w, alternatives=[describe(p, spells) for p in profiles])
                for w, profiles in choices
            ]
            if not all(x["share"] > 0 and x["alternatives"] for x in items):
                raise ValueError("empty")
            data.append(dict(level=l, identity=key, role=role, choices=items))
    (path / f"census{l}.gz").write_bytes(gzip.compress(career_replay.encode(data), mtime=0))


def build(path, workers):
    path.mkdir()
    queue = [
        Job(
            str(l),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.departure.routine_scope",
                str(path),
                "level",
                str(l),
            ),
            timeout=1800,
        )
        for l in range(20, 0, -1)
    ]
    for r in run_jobs(queue, workers):
        if r.error or r.timed_out or r.exitcode:
            raise ValueError((r.key, r.error, r.stderr.decode("utf8", "replace")[-1000:]))
    rows = [
        x for l in range(1, 21) for x in json.loads(gzip.decompress((path / f"census{l}.gz").read_bytes()))
    ]
    expect = {(k, l) for k, (_, cap) in portfolio_scan.roster().items() for l in range(1, cap + 1)}
    if len(rows) != len(expect) or {(x["identity"], x["level"]) for x in rows} != expect:
        raise ValueError("incomplete")
    (path / "census.json.gz").write_bytes(gzip.compress(career_replay.encode(rows), mtime=0))
    print("rows", len(rows))
    for key in ("read", "ritual", "missile", "familiar", "clair", "listedCost", "unclassified"):
        hit = [x for x in rows if any(a[key] for c in x["choices"] for a in c["alternatives"])]
        print(key, len(hit), len({x["identity"] for x in hit}))


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("external scratch")
    if sys.argv[2] == "level":
        part(path, int(sys.argv[3]))
    else:
        build(path, int(sys.argv[2]))
