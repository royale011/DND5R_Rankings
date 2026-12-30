"""Check every paired day, including policy choice and per-opening outcome changes."""

import gzip
import json
import lzma
import math
import sys
from fractions import Fraction as F
from functools import cache
from pathlib import Path

from fixed import KINDS, kit
from locked import SUBJECTS, cold
from released import field

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.contracts import TEAMS
from strength.function.core import REF, tier
from strength.holdout import preparation
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

SEEDS = cold.CONFIRMS["official"]
N = 2048
GRID = 60000
CASES = ((3, "1E"), (9, "2E"), (11, "3A"), (17, "4C"))
PEOPLE = {**dict(enumerate(SUBJECTS)), 98: "Cleric", 99: REF}


def read(p):
    return json.loads(gzip.decompress(p.read_bytes()))


@cache
def units(rate):
    value = round(rate * GRID)
    require(
        0 <= value <= GRID and abs(value / GRID - rate) < 1e-12, "unsupported fraction"
    )
    return value


def coordinate(lv):
    return [
        (d, t, s)
        for d in range((tier(lv) - 1) * 5, tier(lv) * 5)
        for t in TEAMS
        for s in SEEDS
    ]


def assemble(root, ix, lv, role, folder, key, arm=None):
    f = f"{ix:02}-{lv:02}"
    packet = root / "packets" / (f + ".gz")
    source = read(packet)
    require(
        (source["name"], source["who"], source["lv"]) == (key, ix, lv)
        and source["rankEligible"] is False,
        "unidentified packet",
    )
    if arm:
        require(
            (source["plan"] or "original") == preparation(key, lv, arm),
            "wrong preparation",
        )
    block = {}
    traces = []
    proof = {
        "identity": key,
        "level": lv,
        "arm": arm,
        "plan": source["plan"],
        "source": checksum(packet),
        "before": source["before"],
        "after": source["after"],
    }
    for kind in KINDS:
        path = folder / f"{f}-{kind}.gz"
        data = read(path)
        require(
            (
                data["identity"],
                data["who"],
                data["level"],
                data["source"],
                data["kind"],
                data["rankEligible"],
            )
            == (key, ix, lv, proof["source"], kind, False),
            "unmatched seat",
        )
        home, q = kit(root, source, kind)
        require(
            home.name == data["program"]
            and q["samples"] == N
            and q["screen"] == 160
            and all(
                j["train"] == 290117
                and j["policies"] == [0, 1, 2, 3]
                and j["days"] == [j["task"]]
                for j in q["jobs"]
            ),
            "unverified rules",
        )
        require(
            [tuple(r[:3]) for r in data["results"]]
            == coordinate(lv)
            == [(j["task"], j["team"], j["seed"]) for j in q["jobs"]],
            "incomplete calendar",
        )
        for d, t, s, actor in data["results"]:
            v = actor[role]
            traces.append([d, t, s, v["values"]])
            require(
                len(v["values"]) == N and len(v["metrics"]) == 13,
                "missing or extra draw",
            )
            scores = list(map(units, (r[0] for r in v["values"])))
            total = sum(scores)
            require(
                abs(total / (N * GRID) - v["metrics"][0]) < 1e-10, "inexact aggregate"
            )
            entry = block.setdefault(
                (d, t, s), {"raw": [], "metrics": [], "actions": [], "sum": []}
            )
            entry["raw"].append((scores, v["values"]))
            entry["metrics"].append(v["metrics"])
            entry["actions"].append([v["policy"], v["route"], v["costs"]])
            entry["sum"].append(total)
    rows = []
    for (d, t, s), v in block.items():
        a, b, c = v.pop("raw")
        changes = []
        for (lhs, x), (rhs, y) in ((a, b), (b, c), (a, c)):
            up, down, detail = 0, 0, 0
            for u, w, j, k in zip(lhs, rhs, x, y, strict=True):
                if u < w:
                    up += 1
                elif w < u:
                    down += 1
                if j[1:] != k[1:]:
                    detail += 1
            changes.append([up, down, detail])
        v.update(day=d, team=t, seed=s, changes=changes)
        rows.append(v)
    proof["rolls"] = digest(traces)
    return {"proof": proof, "rows": rows}


def block(root, ix, lv, arm):
    role = "reference" if ix == 99 else "candidate"
    return assemble(root / arm, ix, lv, role, root / arm / "data", PEOPLE[ix], arm)


def packs(root, ix):
    return (
        json.loads((root / "weights.json").read_bytes())[PEOPLE[ix]]
        if ix < 98
        else {"base": 1.0}
    )


def one(root, ix, where):
    result = [
        block(root, ix, lv, arm) for lv in range(1, 21) for arm in packs(root, ix)
    ]
    where.write_bytes(lzma.compress(encode(result), preset=2))


def build(root, where):
    where.mkdir(exist_ok=True)
    jobs = [
        Job(
            str(ix),
            [
                sys.executable,
                "-B",
                str(Path(__file__).resolve()),
                "seat",
                str(root),
                str(ix),
                str(where / f"{ix}.xz"),
            ],
            timeout=1200,
        )
        for ix in PEOPLE
    ]
    for r in run_jobs(jobs, 12):
        if r.error or r.exitcode or r.timed_out:
            raise RuntimeError((r.key, r.stderr.decode(errors="replace")[-840:]))


def indexed(entries):
    data = {}
    for group in entries:
        ids = group["proof"]
        for row in group["rows"]:
            slot = (ids["identity"], ids["level"], row["day"], row["team"], row["seed"])
            arm = ids["arm"] or "base"
            require(arm not in data.setdefault(slot, {}), "duplicate receipt")
            data[slot][arm] = row
    return data


def sums(bundle, weights, metric=None):
    require(
        set(bundle) == set(weights)
        and sum(weights.values()) == 1
        and min(weights.values()) > 0,
        "incomplete arm",
    )
    if metric is not None:
        return [
            math.fsum(r["metrics"][a][metric] * weights[b] for b, r in bundle.items())
            for a in range(3)
        ]
    return [
        sum(F(r["sum"][a], GRID * N) * weights[b] for b, r in bundle.items())
        for a in range(3)
    ]


def verify(index, weights, signed):
    errors = []
    for key, lv, d, t, s, p, own, q, ref in signed:
        for unit, row in ((key, own), (REF, ref)):
            slot = (unit, lv, d, t, s)
            observed = index[slot]
            for i, v in enumerate(row):
                error = abs(sums(observed, weights[unit], i)[0] - v)
                if error > 2e-9:
                    errors.append([unit, lv, d, t, s, i, error])
    return errors


def checked(root, where, archive):
    entries = [
        row
        for i in PEOPLE
        for row in json.loads(lzma.decompress((where / f"{i}.xz").read_bytes()))
    ]
    weights = {
        k: {a: F(str(v)) for a, v in packs(root, i).items()} for i, k in PEOPLE.items()
    }
    cells = indexed(entries)
    require(len(cells) == len(PEOPLE) * 400 and len(entries) == 480, "wrong cohort")
    mistakes = verify(cells, weights, archive)
    require(not mistakes, ("released agreement", len(mistakes), mistakes[:4]))
    return entries, cells, weights


if __name__ == "__main__":
    if sys.argv[1] == "seat":
        one(Path(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]))
    elif sys.argv[1] == "build":
        build(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        entries, cells, w = checked(
            Path(sys.argv[2]), Path(sys.argv[3]), field(Path(sys.argv[4]))
        )
        print(len(entries), len(cells), "confirmed")
