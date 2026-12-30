"""Can an apparently identical pair separate on another L13 task? No outcome-conditioned pruning."""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path

from strength.adventure import opening_pilot as pilot
from strength.adventure import opening_review as road
from strength.adventure import resolution_check as ties
from strength.adventure import volunteer_exit as engine
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs


def candidates():
    admitted = {
        z["identity"]
        for z in data(road.PUBLIC / "admission.csv")
        if z["allHands"] == "1"
    }
    parents = {
        v["identity"]: v["parent"]
        for v in data(ties.PUBLIC / "seats.csv")
        if v["sameRecord"] == "1" and v["identity"] in admitted
    }
    roles = set(parents) | set(parents.values()) | {"Ref"}
    require(
        len(parents) == 93 and len(roles) == 101 and roles <= admitted,
        "different coverage",
    )
    return parents, roles


def stamp():
    return {
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    engine.__file__,
                    pilot.__file__,
                    engine.base.end.__file__,
                    engine.base.end.full.__file__,
                ),
            )
        },
        "sources": [
            sha(f.read_bytes())
            for f in (
                road.PUBLIC / road.TAPE,
                ties.PUBLIC / "seats.csv",
                road.PUBLIC / "admission.csv",
            )
        ],
        "keys": engine.OUTPUT,
    }


def spec(src):
    _, cfg = pilot.supply.deck(src)
    deck, opt, _, cost = cfg
    maps, choice = engine.base.end.full.verify_geometry()
    require(
        not choice["quarantined"] and set(maps) == set(road.GRIDS),
        "recheck both full measurements",
    )
    _, roles = candidates()
    cohort = [(i, key, h) for i, (key, h) in enumerate(deck) if key[0] in roles]
    require(len(cohort) == 101, "missing seat")
    return cohort, opt, cost, maps


def one(cfg, j):
    cohort, opt, cost, maps = cfg
    c = pilot.draws()[j]
    team, slot, bags = pilot.assign(c, opt)
    rows = []
    for i, key, hands in cohort:
        h = pilot.choice(hands, c[0], slot)
        actor, _, bag = hands[h]
        team[slot] = actor
        bags[slot] = bag
        mix = pilot.forge.kits.provision(tuple(bags))
        distance = (
            engine.draw.firing.stop_short(slot, actor, Counter())
            if actor.far and actor.far.name in engine.draw.firing.FOCUS
            else nullcontext()
        )
        results = []
        with distance, pilot.supply.charges():
            for g in road.GRIDS:
                try:
                    pairs = engine.scenario(
                        c, i, key, tuple(team), slot, cost, maps, g, mix, survey=True
                    )
                except Exception as exc:
                    raise ValueError((c[0], key, h, g, str(exc))) from exc
                results.append(pairs)
        rows.append([i, h, pilot.pack_info(mix), results])
    return [c[0], slot, rows]


def dispatch(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    expected = encode(stamp())
    if not (out / "inputs.txt").exists():
        require(not list(out.glob("*.json")), "no input stamp")
        (out / "inputs.txt").write_bytes(expected)
    require(expected == (out / "inputs.txt").read_bytes(), "unknown program")
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=5400,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.error or x.timed_out:
            errors.append(x.stderr.decode()[-950:])
            if len(errors) == 1:
                print(errors[0], flush=True)
    require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        dispatch(src, out, n)
    else:
        calibration = spec(src)
        for j in range(int(sys.argv[4]), 572, n):
            f = out / f"{j}.json"
            if f.is_file():
                tag, h, records = json.loads(f.read_bytes())
                require(
                    tag == pilot.draws()[j][0]
                    and h == pilot.draws()[j][1].index(0)
                    and len(records) == 101,
                    "incomplete group",
                )
                continue
            p = f.with_suffix(".tmp")
            p.write_bytes(encode(one(calibration, j)))
            p.replace(f)
