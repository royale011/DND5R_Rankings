"""Quantify approximation from ticket endpoints separately from sampling and actual hand changes."""

import json
import sys
from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path

from strength.adventure import growth_report as earlier
from strength.adventure import relay_all
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import flip_report as later
else:
    import flip_report as later

M = earlier.pair.MASS
PUBLIC = ROOT / "docs/work-notes/source-mass-20261225"


def seats(source):
    cards = relay_all.load(
        [source / t for t in earlier.pair.supply.forge.base.tr.NAMES],
        relay_all.SIGNATURE,
    )
    records = []
    for (name, role, variant, level), entries in sorted(cards.items()):
        require(level == 13 and sum(entries.values()) == 1, "unpriced membership")
        for i, ((p, m), (q, amount)) in enumerate(
            zip(entries.items(), relay_all.weights(entries), strict=True)
        ):
            require(q == p and m > 0, "changed order")
            records.append(
                {
                    "identity": name,
                    "role": role,
                    "variant": variant,
                    "hand": i,
                    "source": str(m),
                    "draw": amount,
                }
            )
    return records


def boundaries(weights, cap=M):
    """Each internal cumulative boundary moves by at most half a ticket."""
    require(type(cap) is int and cap > 0 and weights, "empty population")
    before = 0
    running = Q()
    for share, amount in weights:
        require(
            type(share) is Q and type(amount) is int and amount > 0 and share > 0,
            "unknown share",
        )
        running += share
        after = round(running * cap)
        require(
            after - before == amount and abs(running * cap - after) <= Q(1, 2),
            "unmatched endpoints",
        )
        before = after
    require(running == 1 and before == cap, "partial weight")


def uncertainty(count, n, cap=M):
    # Summation by parts. The difference of adjacent hand counts cannot
    # exceed all three lives in all n openings. The two endpoints are fixed.
    require(
        type(count) is int
        and count > 0
        and type(n) is int
        and n > 0
        and type(cap) is int
        and cap > 0,
        "invalid interval",
    )
    return Q(3 * n * (count - 1), 2 * cap)


def tables(root):
    bank = {}
    for row in data(root / "source.csv.gz"):
        k = row["identity"], row["role"], row["variant"]
        entries = bank.setdefault(k, [])
        require(int(row["hand"]) == len(entries), "duplicate variant")
        entries.append((Q(row["source"]), int(row["draw"])))
    require(
        len(bank) == 548 and sum(map(len, bank.values())) == 3277, "missing candidates"
    )
    for group in bank.values():
        boundaries(group)
    amounts = defaultdict(dict)
    for table in (earlier.PUBLIC, later.PUBLIC):
        for x in data(table / "hands.csv.gz"):
            role = x.get("role", "subclass")
            k = x["identity"], role, x.get("variant", "")
            hand = int(x["hand"])
            require(int(x["mass"]) == bank[k][hand][1], "different selection")
            bucket = amounts[k, x["grid"], x["batch"]]
            n = int(x["first"])
            require(
                bucket.setdefault(hand, n) == n, "changed result for a repeated hand"
            )
    result = {}
    seen = []
    for (key, g, b), points in sorted(amounts.items()):
        group = bank[key]
        n = 572 if b == "all" else 286
        require(
            sorted(points) == list(range(len(group)))
            and all(0 <= v <= 3 * n for v in points.values()),
            "unchecked choices",
        )
        actual = sum(points[h] * m for h, (m, _) in enumerate(group))
        draw = sum(points[h] * t for h, (_, t) in enumerate(group))
        error = uncertainty(len(group), n)
        require(abs(actual - Q(draw, M)) <= error, "weight effect exceeds proof")
        result[key, g, b] = actual, draw, error
        seen.append(
            {
                "identity": key[0],
                "role": key[1],
                "variant": key[2],
                "grid": g,
                "batch": b,
                "n": n,
                "original": str(actual),
                "tickets": draw,
                "envelope": str(error),
                "rankEligible": False,
            }
        )
    summary = []
    stability = defaultdict(list)
    for x in data(later.PUBLIC / "comparison.csv"):
        name, g, b = x["identity"], x["grid"], x["batch"]
        row = result[(name, "subclass", ""), g, b]
        parent = result[(name.split("/")[0], "base", ""), g, b]
        exact = row[0] - parent[0]
        ticks = row[1] - parent[1]
        bound = row[2] + parent[2]
        require(
            ticks == int(x["exact"]) and abs(exact - Q(ticks, M)) <= bound,
            "unexplained discrepancy",
        )
        sign = 1 if exact > bound else -1 if exact < -bound else 0
        if b != "all":
            stability[name].append(sign)
        summary.append(
            {
                "identity": name,
                "grid": g,
                "batch": b,
                "tickets": ticks,
                "source": str(exact),
                "bound": str(bound),
                "direction": sign,
                "reverses": x["opposite"],
                "rankEligible": False,
            }
        )
    final = []
    for name, signs in sorted(stability.items()):
        require(len(signs) == 4, "missing comparison")
        final.append(
            {
                "identity": name,
                "plus": signs.count(1),
                "minus": signs.count(-1),
                "small": signs.count(0),
                "stable": int(len(set(signs)) == 1 and bool(signs[0])),
                "rankEligible": False,
            }
        )
    return {"integrated": seen, "difference": summary, "checks": final}


def meta(root):
    return {
        "schema": "endpoint-precision-v1",
        "ranking": False,
        "scale": M,
        "source": sha((root / "source.csv.gz").read_bytes()),
        "program": sha(Path(__file__).read_bytes()),
        "inputs": [
            sha((p / "hands.csv.gz").read_bytes())
            for p in (earlier.PUBLIC, later.PUBLIC)
        ],
    }


def run(source, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    save(out, "source", seats(source), compress=True)
    h = meta(out)
    h["files"] = [save(out, k, t) for k, t in tables(out).items()]
    (out / "evidence.json").write_bytes(encode(h) + b"\n")


def verify(root=PUBLIC):
    report = json.loads((root / "evidence.json").read_bytes())
    files = report.pop("files")
    require(report == meta(root), "unknown inputs")
    sheets = tables(root)
    for (k, rows), (f, n, pin) in zip(sheets.items(), files, strict=True):
        require(
            f.split(".")[0] == k
            and len(rows) == n
            and sha((root / f).read_bytes()) == pin
            and [{x: str(v) for x, v in r.items()} for r in rows] == data(root / f),
            "different " + k,
        )
    return len(sheets["checks"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        run(*args)
    else:
        print(verify(*args))
