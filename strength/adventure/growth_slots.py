"""Couple declared choices without changing either marginal or selecting by outcome."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure import opening_review as original
from strength.adventure import roles_loadout
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

MASS = 10**12
supply = original.supply
probe = original.probe


def matched(weights):
    require(
        weights
        and all(type(m) is int and m > 0 for k, m in weights)
        and sum(m for k, m in weights) == MASS,
        "unstated weighting",
    )
    return Counter({j: q for j, (_, q) in enumerate(weights)})


def transport(subject, parent):
    """Reserve unchanged matches first. Pair identical observed selections, then leftovers in order."""
    a, b = matched(subject), matched(parent)
    keys = [dict(enumerate(z)) for z in (subject, parent)]
    i = j = pos = 0
    spans = []
    left, right = [], []
    while pos < MASS:
        n = min(a[i], b[j])
        if subject[i][0] == parent[j][0]:
            spans.append((pos, pos, n, i, j, True))
        else:
            left.append([pos, n, i])
            right.append([pos, n, j])
        pos += n
        a[i] -= n
        b[j] -= n
        i += int(a[i] == 0)
        j += int(b[j] == 0)
    for same in (True, False):
        for u in left:
            for v in right:
                if not min(u[1], v[1]):
                    continue
                if (subject[u[2]][0] == parent[v[2]][0]) != same:
                    continue
                n = min(u[1], v[1])
                spans.append((u[0], v[0], n, u[2], v[2], same))
                for part in (u, v):
                    part[0] += n
                    part[1] -= n
    totals = []
    for d in (0, 1):
        p = 0
        counted = Counter()
        frequency = Counter()
        for t in sorted(spans, key=lambda x: x[d]):
            index = t[3 + d]
            require(t[d] == p and t[2] > 0, "gap or overlap")
            p += t[2]
            counted[index] += t[2]
            frequency[keys[d][index][0]] += t[2]
        require(p == MASS and counted == matched((subject, parent)[d]), "changed mass")
        totals.append(frequency)
    require(
        sum(t[2] for t in spans if t[-1]) == (totals[0] & totals[1]).total(),
        "nonmaximal match",
    )
    return sorted(spans)


def assign(layout, draw):
    require(type(draw) is int and 1 <= draw <= MASS, "draw outside")
    for first, second, n, i, j, same in layout:
        if first < draw <= first + n:
            return i, j, second + draw - first, same
    raise ValueError("missing interval")


def panel(key):
    # All original controls, the full Paladin comparison and three distinct
    # equipment corrections. Never select a hand by its previous outcome.
    name, role, _ = key
    return (
        role != "subclass"
        or name in roles_loadout.SUBS
        or name.startswith("Paladin/")
        or name in (supply.forge.MAPPED[0], supply.ARMORER, supply.HEXBLADE)
    )


def shape(p):
    h = p.kit.apply().hand
    return (
        tuple(p.stats),
        tuple(p.training),
        p.close.name if p.close else "",
        p.far.name if p.far else "",
        tuple(sorted(h.gear)),
    )


def table(deck):
    return [
        [[list(k), [[digest(shape(t)), m] for t, m, _ in hands]], panel(k)]
        for k, hands in deck
    ]


def schedule(deck):
    tasks = [
        (j, h)
        for j, (key, hands) in enumerate(deck)
        if panel(key)
        for h in range(len(hands))
    ]
    require(len({j for j, h in tasks}) == 70 and len(tasks) == 254, "different panel")
    return tasks


def run(src, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    out.mkdir(exist_ok=True)
    stamp = encode(
        [
            original.test.signature(),
            sha(Path(__file__).read_bytes()),
            sha((original.PUBLIC / "evidence.json").read_bytes()),
        ]
    )
    path = out / "source.json"
    if not path.exists():
        path.write_bytes(stamp)
    require(path.read_bytes() == stamp, "different edition")
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=4200,
        )
        for i in range(n)
    ]
    errors = []
    for task in run_jobs(jobs, n):
        if task.exitcode or task.error or task.timed_out:
            errors.append([task.key, str(task.stderr[-655:])])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.jsonl"))) == 572, "unfinished members")


def worker(src, out, n, i):
    stock, cfg = supply.deck(src)
    deck = cfg[0]
    header = table(deck)
    if i == 0:
        shape_file = out / "shapes.json"
        if not shape_file.exists():
            shape_file.write_bytes(encode(header))
        require(shape_file.read_bytes() == encode(header), "unverifiable plans")
    token = digest([stock, header])
    cases = schedule(deck)
    for j in range(i, 572, n):
        seed = probe.draws()[j][0]
        path = out / f"{seed}.jsonl"
        if path.exists():
            lines = path.read_bytes().splitlines()
            require(
                len(lines) == 1 + len(cases)
                and json.loads(lines[0]) == [token, j, seed]
                and all(
                    json.loads(row)[0] == [j, k, h, False, "base"]
                    for (k, h), row in zip(cases, lines[1:], strict=True)
                ),
                "broken restart",
            )
            continue
        results = [encode([token, j, seed])]
        for k, h in cases:
            row = probe.attempt((j, k, h, False, "base"), cfg)
            results.append(encode(row))
        temp = path.with_suffix(".tmp")
        temp.write_bytes(b"\n".join(results) + b"\n")
        temp.replace(path)


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
