"""Frozen pre-PR weights, two fixed teams and separate confirmation waves. Diagnostics only."""

import csv
import json
import lzma
import math
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
from statistics import fmean

import checkpoint as cp
from play_budget import FROZEN, SUBJECTS, UNIT, B, N, data
from project import csv_bytes
from released import RELEASE, VERSION

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.bands import band
from strength.contracts import tier
from strength.scoring import Scores
from strength.storage import checksum

BORDER = cp.RULES["calendar"]
LEVELS = {i: [j for j in range(1, 21) if tier(j) == i] for i in range(1, 5)}
METHODS = ("quarter", "loose", "guard", "order", "repeat", "repeat-order", "exact")


# quarter = 512 of the original 2048, per seed, for every component.
@dataclass(frozen=True)
class Model:
    code: int
    name: str
    shares: dict
    other: dict
    # (seat coefficient, id); the participant's own data is never an anchor
    offset: tuple


def basis(folder, subjects=SUBJECTS, arms=None):
    bank = folder.parents[1] / "releases" / RELEASE / "release.json"
    require(checksum(bank) == VERSION, "official source")
    files = json.loads(bank.read_bytes())["files"]
    require(
        all(
            checksum(folder / k) == files[k]["sha256"]
            for k in ("baseline.sqlite3", "score-basis.sqlite3")
        ),
        "unverified calendar",
    )
    scores = Scores(folder, include_keys=set(subjects))
    income = scores.evaluate()
    share = data(FROZEN)["shares"] if arms is None else arms
    plans = []
    for i, key in enumerate(subjects):
        other = {}
        for t in LEVELS:
            end = income[key, t].primary
            require(end.environment == "standard", "unknown environment")
            other[t] = math.fsum(x for k, x in end.contributions.items() if k != "days")
        plans.append(
            Model(
                i,
                key,
                {k: F(str(x)) for k, x in share[key].items()},
                other,
                ((-1, 99),),
            )
        )
    return plans, scores.curves


def raw_index(doc):
    result = {}
    for i, l, arm, checksum_, records in doc["rows"]:
        key = i, l, arm
        require(
            key not in result
            and len(checksum_) == 64
            and len(records) == 20
            and all(
                len(a) == 32 and all(type(v) is int and 0 <= v <= UNIT * B for v in a)
                for a in records
            ),
            "incomplete sample",
        )
        result[key] = records
    return result


def one_wave(model, level, observed, controls):
    rows = [(mass, observed[model.code, level, a]) for a, mass in model.shares.items()]
    require(
        sum(model.shares.values()) == 1 and min(model.shares.values()) > 0,
        "cover all preparation arms",
    )
    require(
        all(v != model.code for w, v in model.offset),
        "participant cannot be a baseline",
    )
    rows += [(F(w), controls[i, level, "base"]) for w, i in model.offset]
    require(sum(m for m, x in rows) == 0, "unmatched roles")
    den = math.lcm(*(x.denominator for x, a in rows))
    common = [(int(w * den), v) for w, v in rows]
    # Per day × team × seed in the signed program order. Align all contrasts
    # before averaging, so that a hard opening is hard on both sides.
    c = len(rows[0][1][0])
    require(
        0 < c <= 32
        and all(len(v) == 20 and all(len(z) >= c for z in v) for w, v in rows),
        "truncated replay",
    )
    scale = 100 / (B * UNIT * den)
    return [
        [scale * sum(w * a[k][j] for w, a in common) for j in range(c)]
        for k in range(20)
    ]


class Series:
    def __init__(self, model, t, curve, grid):
        self.model = model
        self.t = t
        self.curve = curve
        self.grid = grid
        self.factor = curve.step * curve.slope / 2
        require(sorted(grid) == LEVELS[t], "unbalanced levels")
        self.pairs = tuple(
            tuple((n, k) for n in LEVELS[t] for k in range(b, 20, 2)) for b in (0, 1)
        )

    def choose(self, v):
        return self.curve.project(self.model.other[self.t] + v / 2)[1]

    def sample(self, n):
        c = n // B
        require(
            n in BORDER["start"]
            and all(len(z) >= c for m in self.grid.values() for z in m),
            "prefix coverage",
        )
        chunks = [
            [fmean(self.grid[l][k][j] for l, k in group) for j in range(c)]
            for group in self.pairs
        ]
        total = fmean(v for side in chunks for v in side)
        prior = fmean(v for side in chunks for v in side[: c // 2])
        ok, reason, u, width = cp.decision(
            chunks, ceiling=BORDER["targetPP"], nmax=64, prior=prior
        )
        require(abs(total - u) < 1e-8, "mismatched batches")
        score = self.choose(total)
        lo = self.choose(total - width) if math.isfinite(width) else 0
        hi = self.choose(total + width) if math.isfinite(width) else 70
        if ok and n < N and width * self.factor > BORDER["targetScore"]:
            ok = False
            reason = "points"
        return {
            "n": n,
            "tier": self.t,
            "net": total,
            "score": score,
            "grade": band(self.t, score),
            "lo": lo,
            "hi": hi,
            "stable": ok,
            "reason": reason,
            "sameGrade": band(self.t, lo) == band(self.t, hi),
        }

    def daymeans(self, n):
        # Each cell is an exact weighted sum of B integers over UNIT. Restore
        # that denominator before testing the sign of a cancelling A/B pair.
        den = B * UNIT * math.lcm(*(v.denominator for v in self.model.shares.values()))

        def exact_rate(x):
            units = x * den / 100
            require(abs(units - round(units)) < 1e-6, "revisit application precision")
            return round(units)

        return [
            100
            * sum(
                exact_rate(self.grid[l][k + b][j])
                for b in (0, 1)
                for j in range(n // B)
            )
            / (2 * (n // B) * den)
            for l in LEVELS[self.t]
            for k in range(0, 20, 2)
        ]

    def repeated(self, n):
        q = self.sample(n)
        if n == N:
            return q
        q["stable"] = q["stable"] and q["sameGrade"] and n >= 512
        if q["stable"]:
            prior = self.sample(n // 2)
            q["stable"] = (
                prior["stable"]
                and prior["sameGrade"]
                and prior["grade"] == q["grade"]
                and (prior["net"] * q["net"] > 0)
            )
        return q

    def stop(self, rule):
        if rule in ("quarter", "exact"):
            return self.sample(512 if rule == "quarter" else N)
        require(rule in ("loose", "guard", "order", "repeat"), "unknown comparison")
        for n in BORDER["start"]:
            v = self.repeated(n) if rule == "repeat" else self.sample(n)
            if v["stable"] and (rule == "loose" or v["sameGrade"]):
                return v
        raise ValueError("missing fallback")


def overlap(a, b):
    return not (a["hi"] < b["lo"] or b["hi"] < a["lo"])


def resolve(items, rule):
    if rule not in ("order", "repeat-order"):
        return {k: s.stop(rule) for k, s in items.items()}
    # At every checkpoint compare all contemporaneous intervals. Do not use
    # a competitor's completed score to simulate its earlier estimate.
    pending = set(items)
    read = {}
    for n in BORDER["start"]:
        for k in pending:
            read[k] = items[k].sample(n) if rule == "order" else items[k].repeated(n)
        advance = {k for k, v in read.items() if not v["stable"] or not v["sameGrade"]}
        for i, j in combinations(read, 2):
            if overlap(read[i], read[j]):
                advance.update((i, j))
        # A previously stopped arm can be reopened. Replay the unpaid gap.
        pending = advance if n < N else set()
        if not pending:
            break
    return read


def world(plans, curves, index):
    return {
        (m.code, k): Series(
            m, k, curves[k], {l: one_wave(m, l, index, index) for l in LEVELS[k]}
        )
        for m in plans
        for k in LEVELS
    }


def selection(items, rule):
    book = {}
    for t in LEVELS:
        at = {k: v for k, v in items.items() if k[1] == t}
        book.update(resolve(at, rule))
    return book


def compare(items, plans, curves):
    choices = {m: selection(items, m) for m in METHODS}
    full = choices["exact"]
    rows = []
    results = []
    orders = []
    by = {k.code: k for k in plans}
    for method, read in choices.items():
        d = Counter()
        magnitudes = []
        errors = []
        flips = []
        reversals = []
        grade_risk = 0
        nominal = 0
        finals = 0
        for k, s in sorted(items.items()):
            i, t = k
            p, q = read[k], full[k]
            px = s.daymeans(p["n"])
            qy = s.daymeans(N)
            changes = [cp.flip(x, y) for x, y in zip(px, qy, strict=True)]
            d.update(changes)
            for a, b in zip(px, qy, strict=True):
                if a * b < 0:
                    flips.append(abs(b))
                magnitudes.append(abs(a - b))
            err = p["score"] - q["score"]
            errors.append(abs(err))
            boundary = p["grade"] != q["grade"]
            grade_risk += boundary
            nominal += len(s.grid) * len(by[i].shares) * 20 * p["n"]
            finals += int(p["n"] == N)
            rows.append(
                {
                    "policy": method,
                    "identity": by[i].name,
                    "tier": t,
                    "n": p["n"],
                    "approxNet": p["net"],
                    "fullNet": q["net"],
                    "approxScore": p["score"],
                    "fullScore": q["score"],
                    "scoreError": err,
                    "estimate": p["grade"],
                    "goal": q["grade"],
                    "changed": boundary,
                    "signSwaps": changes.count("opposite"),
                    "zeroMisses": changes.count("missed"),
                    "falseNonzero": changes.count("extra"),
                    "largestPP": max(abs(a - b) for a, b in zip(px, qy)),
                    "outside": not (p["lo"] - 1e-9 <= q["score"] <= p["hi"] + 1e-9),
                    "rankEligible": False,
                }
            )
        for t in LEVELS:
            for u, v in combinations(by, 2):
                x = read[u, t]["score"] - read[v, t]["score"]
                y = full[u, t]["score"] - full[v, t]["score"]
                if cp.gate_pair(x, y) == "reverse":
                    reversals.append(abs(y))
                    orders.append(
                        {
                            "policy": method,
                            "tier": t,
                            "left": by[u].name,
                            "right": by[v].name,
                            "fullDifference": y,
                            "estimatedDifference": x,
                            "rankEligible": False,
                        }
                    )
        results.append(
            {
                "policy": method,
                "confirm": nominal,
                "fullStages": finals,
                "stages": len(items),
                "gradeChanges": grade_risk,
                "rankReversals": len(reversals),
                "largestRankGap": max(reversals, default=0),
                "meanScoreError": fmean(errors),
                "maxScoreError": max(errors),
                "daily": len(magnitudes),
                "meanPP": fmean(magnitudes),
                "maxPP": max(magnitudes),
                "opposite": d["opposite"],
                "vanished": d["missed"],
                "spurious": d["extra"],
                "largestOppositePP": max(flips, default=0),
                "rankEligible": False,
            }
        )
    return rows, results, orders


def report(items, plans, curves, out):
    rows, results, orders = compare(items, plans, curves)
    out.mkdir(exist_ok=True)
    for k, v in [("by-seat", rows), ("study", results), ("reversed", orders)]:
        if v:
            (out / (k + ".csv")).write_bytes(csv_bytes(v))
    for r in results:
        print(
            r["policy"],
            r["confirm"],
            r["fullStages"],
            r["gradeChanges"],
            r["rankReversals"],
            round(r["maxScoreError"], 4),
            r["opposite"],
            round(r["largestOppositePP"], 3),
            flush=True,
        )
    return rows


def check_against(rows, path):
    with path.open(encoding="utf-8-sig") as f:
        truth = {(v["身份"], int(v["阶段"])): v for v in csv.DictReader(f)}
    for r in rows:
        signed = truth[r["identity"], r["tier"]]
        require(
            abs(float(signed["冻结其他项的分数"]) - r["fullScore"]) < 5.1e-7
            and signed["固定界线对照"] == r["goal"]
            and abs(float(signed["再改队友后"]) - r["fullNet"]) < 5.1e-7,
            "original projection changed",
        )


def summary(benchmark, account, out):
    official = data(benchmark / "full/blocks.xz")
    plans, curves = basis(account)
    items = world(plans, curves, raw_index(official))
    rows = report(items, plans, curves, out)
    check_against(rows, FROZEN.with_name("stages.csv"))
    meta = {
        "curves": {k: vars(v) for k, v in curves.items()},
        "plans": [
            [
                v.code,
                v.name,
                {a: str(w) for a, w in v.shares.items()},
                v.other,
                v.offset,
            ]
            for v in plans
        ],
        "full": official,
        "rankEligible": False,
    }
    (out / "benchmark.json.xz").write_bytes(lzma.compress(encode(meta)))


if __name__ == "__main__":
    import sys

    summary(*map(Path, sys.argv[1:]))
