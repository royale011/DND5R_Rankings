"""Sensitivity to the credited milestone. Do not choose a contract from the direction of its result."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import engine_review as stops
from strength.adventure import rod_review as trial
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/rod-shares-20261226"
STYLES = ("archer", "front")
ENVS = ("original", "farmer")
REVIEWS = ("delivery", "removal", "extraction")
GROUP = trial.style_report.GROUPS
PROCEDURES = ("prior", "retry", "relay", "nimble")
BATCHES = ("a", "b", "all")


def part(seen, part, finish, n):
    require(0 <= finish <= part <= seen <= n, "not nested")
    return (finish / n, (seen + 3 * finish) / (4 * n), (part + 3 * finish) / (4 * n))


def recovered():
    t = defaultdict(Counter)
    with lzma.open(stops.PUBLIC / stops.TAPE) as f:
        for j, (opening, raw) in enumerate(
            zip(trial.rod.trial.cases(), f, strict=True)
        ):
            seed, panels = json.loads(raw)
            require(seed == opening[0], "other opening")
            for label, role, name, g, items in panels:
                for item in items:
                    result, _ = stops.read(g, item, opening[1].index(0))
                    value = result[stops.STEPS.index("persist")]
                    for batch in (BATCHES[int(j >= 286)], "all"):
                        t[label, role, name, g, item[0], batch].update(value)
    for row in data(stops.PUBLIC / "arms.csv"):
        if row["policy"] == "persist":
            key = tuple(row[k] for k in ("input", "style", "name", "grid", "exit")) + (
                "all",
            )
            require(
                all(F(row[k]) == t[key][k] for k in ("n", "pickup", "sent", "piece")),
                "different recovery",
            )
    return t


def reports():
    history = recovered()
    m = {
        (
            r["input"],
            r["style"],
            r["name"],
            r["grid"],
            r["exit"],
            r["batch"],
            r["policy"],
        ): r
        for r in data(trial.PUBLIC / "movement.csv")
    }
    scores = []
    pairs = []
    for origin, archive in zip(
        ENVS, (trial.style_report, trial.origin_results), strict=True
    ):
        road = {
            (x["style"], x["name"], x["grid"], x["batch"]): x
            for x in data(archive.PUBLIC / "outcomes.csv")
            if x["job"] == "road" and x["repeat"] == "8"
        }
        baseline = {
            (t["name"], t["grid"], t["batch"], t["exit"]): F(t["point"])
            for t in data(archive.PUBLIC / "styles.csv")
            if t["repeat"] == "8"
        }
        for g, mode, batch, p in product(
            ("square", "alternating"), ("same", "fast"), BATCHES, PROCEDURES
        ):
            pos = {
                "input": origin,
                "grid": g,
                "exit": mode,
                "batch": batch,
                "method": p,
            }
            table = {}
            for role, name in (("reserve", "off"), *product(STYLES, GROUP)):
                entry = origin if role == "archer" else "original"
                key = entry, role, name, g, mode, batch
                # Retry starts at an old failed touch. New activation has its own
                # original exit. A different transport rule is a separate contrast.
                a = m[*key, "prior" if p == "retry" else p]
                r = history[key] if p == "retry" else Counter()
                h = road[role, name, g, batch]
                n = int(a["n"])
                require(
                    n == int(h["starts"]) == (572 if batch == "all" else 286),
                    "lost opening",
                )
                values = part(
                    F(a["acquired"]) + r["pickup"],
                    F(a["pieceOut"]) + r["piece"],
                    F(a["delivered"]) + r["sent"],
                    n,
                )
                field = F(int(h["lower"]), int(h["denominator"]))
                table[role, name] = tuple((field + t) / 2 for t in values)
            net = {}
            for name in GROUP:
                parts = [
                    tuple(
                        q - b
                        for q, b in zip(
                            table[role, name], table["reserve", "off"], strict=True
                        )
                    )
                    for role in STYLES
                ]
                net[name] = tuple((a + b) / 2 for a, b in zip(*parts, strict=True))
                if p == "prior":
                    require(
                        net[name][0] == baseline[name, g, batch, mode],
                        "unmatched contract",
                    )
                for role, values in zip(
                    (*STYLES, "mean"), [*parts, net[name]], strict=True
                ):
                    scores.append(
                        {
                            **pos,
                            "name": name,
                            "style": role,
                            **dict(zip(REVIEWS, values, strict=True)),
                            "rankEligible": False,
                        }
                    )
            for a, b in combinations(GROUP, 2):
                d = [v - u for u, v in zip(net[a], net[b], strict=True)]
                pairs.append(
                    {
                        **pos,
                        "left": b,
                        "right": a,
                        **dict(zip(REVIEWS, d, strict=True)),
                        "swapAtRemoval": int(d[0] * d[1] < 0),
                        "swapAtExtraction": int(d[0] * d[2] < 0),
                        "swapBetween": int(d[1] * d[2] < 0),
                        "rankEligible": False,
                    }
                )
    return {"seats": scores, "comparisons": pairs}


def stamp():
    return {
        "rankEligible": False,
        "trials": list(REVIEWS),
        "share": "1/4",
        "code": sha(Path(__file__).read_bytes()),
        "runs": [
            sha((m.PUBLIC / "evidence.json").read_bytes())
            for m in (trial, stops, trial.origin_results, trial.style_report)
        ],
    }


def publish(out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "wrong directory",
    )
    out.mkdir()
    tables = [save(out, k, v) for k, v in reports().items()]
    (out / "evidence.json").write_bytes(encode(stamp() | {"tables": tables}) + b"\n")


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    tables = h.pop("tables")
    require(h == stamp(), "inputs have changed")
    for (k, v), (name, n, sha256) in zip(reports().items(), tables, strict=True):
        require(
            name == k + ".csv"
            and n == len(v)
            and sha((folder / name).read_bytes()) == sha256
            and data(folder / name)
            == [{key: str(t) for key, t in x.items()} for x in v],
            "incorrect shares",
        )
    return sum(t[1] for t in tables)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "build":
        publish(Path(sys.argv[2]))
    else:
        print(verify(*map(Path, sys.argv[1:])))
