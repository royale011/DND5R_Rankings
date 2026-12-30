"""Restore each member's own context around a shared calculation, then ask the independent run."""

import json
import lzma
import sys
import time
from dataclasses import asdict
from pathlib import Path

import batch
import dependencies as dep
import observations as obs
import openings
import schedule as sched

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def unpack(path):
    return json.loads(lzma.decompress(path.read_bytes()))


def read(path):
    return json.loads(path.read_bytes())


def validate_controller(data, day):
    raw = data["cards"]
    plan = data["schedule"]
    require(
        data["source"] == sched.CARDS[day] and plan["rankEligible"] is False,
        "unknown trial",
    )
    token = sched.contract(day, data["edition"], data["source"])
    require(token.compatible(), "unreviewed projection")
    parts = sched.partition(day, raw)
    start = sched.layout(day, parts)
    costs = plan["times"]
    require(len(costs) == 4, "unbalanced pilot")
    for wave, pair in enumerate(costs):
        require(len(pair) == 2 and pair[0][0] == pair[1][0], "asymmetric charge")
        for side, (n, run, wall) in enumerate(pair):
            group = {k: side for k, v in start.items() if v == (wave, side)}
            jobs, owners = sched.jobs_for(day, parts, group)
            require(
                len(owners) == n
                and sum(len(k[0]) for k in jobs) == run
                and min(wall) > 0,
                "wrong CPU charges",
            )
    residual = {k: b for k, b in parts.items() if k not in start}
    later = sum(len(i) * len(b) for (i, _), b in residual.items())
    eligible = sum(len(i) * (len(b) - 1) for (i, _), b in residual.items())
    require(
        [later, eligible] == [plan["remaining"], plan["possible"]], "remaining work"
    )
    choice = sched.pick(token, costs, later, eligible)
    require(asdict(choice) == plan["choice"], "selected using other information")
    owners = {}
    for phase, index in [
        ("pilot", {k: side for k, (wave, side) in start.items()}),
        ("tail", dict.fromkeys(residual, choice.use_table)),
    ]:
        jobs, targets = sched.jobs_for(day, parts, index)
        for (i, c), actual in targets.items():
            require((i, c) not in owners, "duplicate hand")
            owners[i, c] = (phase, actual)
    expected = {
        (i, c)
        for indices in batch.cases(day)
        for c in batch.hands(day, indices[0])
        for i in indices
    }
    require(set(owners) == expected, "past or missing positions")
    return owners


def verify_calls(root, cache, day):
    stage = root / ("auto2" if day == "2A" else "auto3")
    baseline = root / ("town" if day == "2A" else "road")
    t = time.perf_counter()
    original = dep.cards(root, day)
    plan = read(stage / "summary.json")
    receipt = read(root / "reports/manifest.json")
    info = {
        "schedule": plan,
        "cards": dep.compile_cards(original, day),
        "source": digest(original),
        "independent": read(baseline / "timing.json"),
        "edition": plan["program"],
    }
    owners = validate_controller(info, day)
    columns = {}
    requests = read(cache / "catalog.json")
    preparation = time.perf_counter() - t
    t = time.perf_counter()
    keys = {}
    for (i, pick), (stage_name, lead) in sorted(owners.items()):
        leader = (i, lead)
        if leader not in columns:
            f = batch.file(stage / stage_name, i, lead)
            z = read_gzip(f)
            measurements = obs.measure(z, i, lead, day, sched.POLICY[day], requests)
            columns[leader] = measurements, z["identity"], z["labels"]
        proof, people, labels = columns[leader]
        local = openings.own(receipt, i, pick)
        identity, gaps = openings.expand(local, people, labels)
        used = digest([identity, gaps])
        keys[i, pick] = [i, list(pick), proof[2], used, *proof[5:]]
    elapsed = time.perf_counter() - t
    # Each computed representative is retained once. Nobody inherits the
    # native transcript or inventory authorization of a different actor.
    result = list(keys.values())
    stats = {
        "build": preparation,
        "check_and_restore": elapsed,
        "roles": receipt["elapsed"],
        "roster": digest(receipt),
        "physical": len(columns),
        "assembled": digest(result),
        "rankEligible": False,
    }
    # Only at this point consult any result generated with all original hands.
    reference = unpack(root / f"{day}-original.xz")
    require(len(reference) == len(keys), "different denominator")
    for rec, row in zip(reference, result, strict=True):
        require(
            [*rec[:3], *rec[4:]] == row,
            (
                "different state",
                day,
                row[:2],
                [
                    j
                    for j, (a, b) in enumerate(
                        zip([*rec[:3], *rec[4:]], row, strict=True)
                    )
                    if a != b
                ],
            ),
        )
    recorded = {(r[0], tuple(r[1])): r[3] for r in reference}
    require(
        all(val[0][3] == recorded[k] for k, val in columns.items()),
        "original receipt changed",
    )
    info.update(
        stats=stats,
        leaders=digest(
            sorted([[k[0], list(k[1]), x[0][3]] for k, x in columns.items()])
        ),
    )
    (root / f"{day}-proof.json").write_bytes(encode(info))
    print(day, stats, flush=True)


def read_gzip(f):
    from play import data

    return data(f)


if __name__ == "__main__":
    verify_calls(*map(Path, sys.argv[1:3]), sys.argv[3])
    print("complete")
