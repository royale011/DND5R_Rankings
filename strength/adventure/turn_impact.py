"""Within-opening diagnostics only. Use the same task weights, never select a result by score."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import turn_population_report as parent
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha

PUBLIC = ROOT / "docs/work-notes/turn-impact-20261222"
TABLES = ("influence", "timing", "return")


def evaluate(folder=parent.PUBLIC):
    differences = defaultdict(list)
    effects = defaultdict(Counter)
    offer = {x["receipt"]: x for x in parent.rows("origins", folder)}
    joined = defaultdict(dict)
    for x in parent.rows("pairs", folder):
        key = x["level"], x["grid"], x["seed"]
        require(x["mode"] not in joined[key], "duplicate opening")
        joined[key][x["mode"]] = x
    for (lv, g, seed), v in sorted(joined.items()):
        for k, j in parent.PAIRS:
            for p in (v[k]["part"], "all"):
                value = F(v[k]["net"]) - F(v[j]["net"])
                differences[lv, g, p, k + "-" + j].append((seed, value))
    impact = []
    for m in parent.rows("net", folder):
        key = tuple(m[k] for k in ("level", "grid", "part", "test"))
        samples = differences.pop(key)
        n = len(samples)
        s = sum(v for _, v in samples)
        require(n == int(m["n"]) and s == n * F(m["change"]), "unmatched population")
        omitted = [((s - v) / (n - 1), seed) for seed, v in samples]
        low, lo = min(omitted)
        high, hi = max(omitted)
        impact.append(
            {k: m[k] for k in ("level", "grid", "part", "test", "n", "change")}
            | {
                "different": sum(bool(v) for _, v in samples),
                "up": sum(v > 0 for _, v in samples),
                "down": sum(v < 0 for _, v in samples),
                "low": low,
                "high": high,
                "omitLow": lo,
                "omitHigh": hi,
            }
        )
    require(not differences, "unassigned openings")
    cases = defaultdict(dict)
    for x in parent.rows("receipts", folder):
        case = cases[x["receipt"]]
        require(x["mode"] not in case, "duplicate policy")
        case[x["mode"]] = x
    require(offer.keys() == cases.keys(), "orphan record")
    roll = defaultdict(Counter)
    for receipt, modes in cases.items():
        mark = offer[receipt]
        g = mark["grid"]
        lv = mark["level"]
        side = mark["side"]
        w = parent.tables.dose(mark["face"])
        p = "A" if int(mark["seed"]) in parent.tables.town_tables.seeds["A"] else "B"
        for part in (p, "all"):
            if int(mark["offer"]):
                for subset in ("all", "later" if int(mark["eventual"]) else "rest"):
                    c = effects[lv, g, part, side, subset]
                    c["n"] += w
                    for col in ("saved", "eventual", "attack"):
                        c[col] += w * int(mark[col])
                    a, b = modes["first"], modes["wait"]
                    for key in (
                        "cargo",
                        "hostage",
                        "safe",
                        "unknown",
                        "dead",
                        "selfSafe",
                        "othersSafe",
                    ):
                        change = int(a[key]) - int(b[key])
                        c[key] += w * change
                        c[key + "Up"] += w * (change > 0)
                        c[key + "Down"] += w * (change < 0)
            for left, right in (("more", "first"), ("both", "wait")):
                a, b = modes[left], modes[right]
                if not int(a["tries"]):
                    require(
                        a["life"] == b["life"] and a["score"] == b["score"],
                        "phantom intervention",
                    )
                    continue
                require(
                    a["denAt"] == b["denAt"] and b["denAt"] and not int(b["hostage"]),
                    "unexpected state",
                )
                signed = bool(b["signed"] and int(b["signed"]) <= int(b["denAt"]))
                require(
                    not signed or a["signed"] == b["signed"], "lost prior signature"
                )
                for scenario in ("all", "signed" if signed else "pending"):
                    d = roll[lv, g, part, side, left, scenario]
                    for label in (
                        "tries",
                        "breach",
                        "retryFall",
                        "retryGift",
                        "retryDead",
                        "retryOpen",
                        "retryLost",
                    ):
                        d[label] += w * int(a[label])
                    d["deathWithEntry" if int(a["breach"]) else "deathNoEntry"] += (
                        w * int(a["retryDead"])
                    )
                    d["wagon"] += w * (int(a["cargo"]) - int(b["cargo"]))
    lines = []
    for (lv, g, p, side, subset), c in sorted(effects.items()):
        lines.append(dict(level=lv, grid=g, part=p, side=side, subset=subset, **c))
    stages = []
    for (lv, g, p, side, choice, task), c in sorted(roll.items()):
        require(
            c["deathWithEntry"] + c["deathNoEntry"] == c["retryDead"], "missing losses"
        )
        c.setdefault("deathWithEntry", 0)
        c.setdefault("deathNoEntry", 0)
        stages.append(
            dict(level=lv, grid=g, part=p, side=side, test=choice, task=task, **c)
        )
    return dict(influence=impact, timing=lines, **{"return": stages})


def pins():
    return [
        sha(Path(__file__).read_bytes()),
        sha((parent.PUBLIC / "evidence.json").read_bytes()),
    ]


def verified(folder=PUBLIC):
    previous = parent.verified()
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["pins"] == pins()
        and h["primary"] == previous["primary"]
        and h["scoresWritten"] is h["rankEligible"] is False,
        "different version",
    )
    require(len(h["tables"]) == 3, "missing data")
    for k, (path, count, stamp) in zip(TABLES, h["tables"], strict=True):
        require(
            path == k + ".csv"
            and sha((folder / path).read_bytes()) == stamp
            and len(parent.climb.parent.captive_report.data(folder / path))
            == count
            > 0,
            "changed influence study",
        )
    return h


def emit(out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external verification")
    previous = parent.verified()
    out.mkdir(parents=True, exist_ok=True)
    h = {
        "primary": previous["primary"],
        "scoresWritten": False,
        "rankEligible": False,
        "pins": pins(),
        "tables": [save(out, k, v) for k, v in evaluate().items()],
    }
    (out / "evidence.json").write_text(json.dumps(h, indent=2, sort_keys=True) + "\n")
    verified(out)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(Path(sys.argv[1]))
