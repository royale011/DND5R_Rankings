"""Paired, fixed-menu confirmation at the shrine. Grouped starts are the sampling units."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import grid_policy as grid
from strength.adventure import lily_backup as actor
from strength.adventure import lily_backup_report as prior
from strength.adventure import lily_shares as plans
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-confirm-20261227"
SEATS = (337, 417, 463)
RULES = ("care", "watch", "continue")
SEEDS = (53000000, 56000000)


def replay(people, volume, doses, work, n):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()),
        "new external workspace",
    )
    work.mkdir()
    jobs = {}
    for seed, rule in product(SEEDS, RULES):
        path = work / (str(seed) + "-" + rule)
        jobs[seed, rule] = path
        actor.focus.lily_deal.run(
            people,
            volume,
            doses,
            path,
            n,
            focus=SEATS,
            seed=seed,
            sets=16,
            overlay=actor.overlay(rule),
        )
    return jobs


def loads(jobs):
    check = {
        (int(r["series"]), int(r["i"]), r["mode"], int(r["batch"]), int(r["id"])): r[
            "matched"
        ]
        for r in data(plans.PUBLIC / "blocks.csv.gz")
    }
    baseline = {
        (r["plan"], int(r["i"]), r["mode"], int(r["batch"]), r["proof"]): r
        for r in data(prior.PUBLIC / "cards.csv.gz")
        if r["design"] == "opening"
    }
    raw = {}
    earlier = {}
    for (seed, rule), path in sorted(jobs.items()):
        for f in sorted(path.glob("*.part")):
            part = int(f.stem.split("-")[-1])
            for x in json.loads(f.read_bytes()):
                i, m, b = x["i"], x["mode"], x["wave"]
                k = seed, rule, i, m, b, part
                require(
                    k not in raw and check[seed, i, m, b, part] == x["pairing"],
                    "different companion draws",
                )
                combined = Counter()
                for z in x["choices"]:
                    prior.valid(z, rule, False)
                    original = baseline[rule, i, m, b, z["key"]]
                    require(original["share"] == z["p"], "new weight")
                    unique = seed, i, m, b, part, z["key"]
                    signal = tuple(
                        z["all"][key]
                        for key in ("entered", "dead", "slots", "tries", "down")
                    )
                    require(
                        earlier.setdefault(unique, signal) == signal,
                        "earlier battle changed",
                    )
                    for field in (
                        "equal",
                        "entered",
                        "full",
                        "freed",
                        "spent",
                        "rescue",
                        "groups",
                        "onLow",
                        "several",
                        "short",
                        "remains",
                        "waitSeconds",
                    ):
                        n = (z["all"] if field in z["all"] else z["support"])[field]
                        if seed == SEEDS[0] and part == 0:
                            require(int(original[field]) == n, "first sample changed")
                        combined[field] += F(z["p"]) * n
                require(
                    plans.combine(x["choices"], 286)["declared"]
                    == combined["equal"] / (48 * 286),
                    "incomplete menu",
                )
                raw[k] = combined
    require(
        set(raw) == set(product(SEEDS, RULES, SEATS, grid.MODES, (1, 2), range(16))),
        "missing cohort",
    )
    return raw


def mix(raw, seed, rule, m, b, j):
    selected = [
        (wave, rep)
        for wave in (1, 2)
        for rep in range(16)
        if (not b or wave == b) and (j < 0 or j == rep)
    ]
    n = 286 * len(selected)

    def total(i):
        items = [raw[seed, rule, i, m, w, h] for w, h in selected]
        return {k: sum(x[k] for x in items) for k in items[0]}

    stats = list(map(total, SEATS))
    ref, patron, diviner = stats

    def d(a, b):
        return (a["equal"] - b["equal"]) / (48 * n)

    x = d(patron, ref)
    y = d(diviner, ref)
    require(x - y == d(patron, diviner), "shared reference not canceled")
    rec = {
        "seed": seed,
        "plan": rule,
        "mode": m,
        "wave": b,
        "part": j,
        "n": n,
        "warlockNet": x,
        "divinerNet": y,
        "lead": x - y,
        "rankEligible": False,
    }
    for who, s in zip(("Ref", "Future", "Portent"), stats, strict=True):
        rec.update({who + "_" + k: v for k, v in s.items()})
    return rec


def tables(jobs):
    traces = loads(jobs)
    parts = []
    all_ = []
    for seed, rule, m in product(SEEDS, RULES, grid.MODES):
        for b, j in product((1, 2), range(16)):
            parts.append(mix(traces, seed, rule, m, b, j))
        for b in (1, 2, 0):
            all_.append(mix(traces, seed, rule, m, b, -1))
    return {"blocks": parts, "checks": all_}


def meta():
    prior.verify()
    return {
        "rankEligible": False,
        "prior": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "script": sha(Path(__file__).read_bytes()),
    }


def build(jobs, out):
    require(
        not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (*jobs.values(), out)
        ),
        "new external destination",
    )
    parts = tables(jobs)
    report = meta()
    out.mkdir()
    report["tables"] = [
        save(out, s, q, compress=s == "blocks") for s, q in parts.items()
    ]
    (out / "evidence.json").write_bytes(encode(report))
    print(report["tables"])


def verify():
    p = json.loads((PUBLIC / "evidence.json").read_bytes())
    t = p.pop("tables")
    require(
        p == meta()
        and [(f, n) for f, n, h in t] == [("blocks.csv.gz", 384), ("checks.csv", 36)],
        "unverified series",
    )
    for f, n, h in t:
        require(
            len(data(PUBLIC / f)) == n and sha((PUBLIC / f).read_bytes()) == h,
            "unverified plans",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        build(replay(people, volume, doses, work, int(sys.argv[6])), out)
