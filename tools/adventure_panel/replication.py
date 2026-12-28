"""Keep the original field result in each batch. Do not compare both deltas to one mean."""

import csv
import sys
from itertools import combinations
from pathlib import Path

from project import SUBJECTS, avg, csv_bytes, dec, pa
from released import RELEASE

from strength.adventure.chain_catalog import require
from strength.bands import band
from strength.contracts import tier
from strength.storage import ROOT, checksum

SOURCE = ROOT / "data/strength/repeatability" / RELEASE / "两批复算.csv"
PIN = "42ae759dbd101322a004eda470d6629dcca5c4bb4e3b955877d8bfe12531516e"


def published():
    require(checksum(SOURCE) == PIN, "changed batches")
    with SOURCE.open(encoding="utf-8-sig", newline="") as s:
        rows = {
            (v["身份"], int(v["Tier"])): v
            for v in csv.DictReader(s)
            if v["身份"] in SUBJECTS and v["书目"] == "same"
        }
    require(len(rows) == 64, "missing subject")
    return {
        k: (
            tuple(float(v[a + " 批重算分"]) for a in "AB"),
            tuple(float(v["冒险日 " + a + " 贡献pp"]) for a in "AB"),
            float(v["未舍入综合分"]),
        )
        for k, v in rows.items()
    }


def estimate(curves, records, vec, actors):
    out = []
    pairs = []
    for t in (1, 2, 3, 4):
        row = {}
        for name in actors:
            base, legacy, canonical = records[name, t]
            require(abs(sum(base) / 2 - canonical) <= 1.0e-9, "changed paired baseline")
            ref = curves[t]
            require(all(0 < v < 70 for v in base), "use uncapped starting values")
            current = []
            changes = []
            for batch, s in enumerate(pa.SEEDS):
                slots = [
                    (name, l, d, team, s)
                    for l in range(1, 21)
                    if tier(l) == t
                    for d, team, k in pa.coordinate(l)
                    if k == s
                ]
                old, after = [avg(vec[*slot, n] for slot in slots) / 2 for n in (0, 2)]
                if legacy:
                    require(
                        abs(float(old) - legacy[batch]) < 2e-8,
                        ("prior batch changed", name, t, s, float(old), legacy[batch]),
                    )
                changes.append(after - old)
                current.append(base[batch] + float(after - old) * ref.step * ref.slope)
            require(
                all(0 < v < 70 for v in current), "recompute the clipped sensitivity"
            )
            row[name] = (*base, *current)
            # Even a one-ULP shift can move an exact reference member below its own rank.
            before, after = (
                band(t, canonical),
                band(t, canonical + float(avg(changes)) * ref.step * ref.slope),
            )
            out.append(
                {
                    "身份": name,
                    "阶段": t,
                    "旧甲": dec(base[0]),
                    "旧乙": dec(base[1]),
                    "对照甲": dec(current[0]),
                    "对照乙": dec(current[1]),
                    "旧跨线": band(t, base[0]) != band(t, base[1]),
                    "对照跨线": band(t, current[0]) != band(t, current[1]),
                    "均值跨线": before != after,
                    "两次完整配对同样跨线": before != after
                    and all(band(t, v) == before for v in base)
                    and all(band(t, v) == after for v in current),
                    "rankEligible": False,
                }
            )
        for a, b in combinations(actors, 2):
            x, y, z, w = [v - q for v, q in zip(row[a], row[b], strict=True)]

            def sign(v):
                return 0 if abs(v) < 1e-9 else 1 if v > 0 else -1

            pairs.append(
                {
                    "阶段": t,
                    "甲方": a,
                    "乙方": b,
                    "旧甲差": dec(x),
                    "旧乙差": dec(y),
                    "对照甲差": dec(z),
                    "对照乙差": dec(w),
                    "旧批次互换": sign(x) * sign(y) < 0,
                    "对照批次互换": sign(z) * sign(w) < 0,
                    "均值翻转": sign(x + y) * sign(z + w) < 0,
                    "两次完整配对同样翻转": sign(x)
                    == sign(y)
                    == -sign(z)
                    == -sign(w)
                    != 0,
                    "rankEligible": False,
                }
            )
    return out, pairs


def save(path, curves, vec, actors, records):
    out, pairs = estimate(curves, records, vec, actors)
    (path / "paired.csv").write_bytes(csv_bytes(out))
    (path / "paired-order.csv").write_bytes(csv_bytes(pairs))
    print(
        sum(r["均值跨线"] for r in out),
        sum(r["两次完整配对同样跨线"] for r in out),
        sum(r["均值翻转"] for r in pairs),
        sum(r["两次完整配对同样翻转"] for r in pairs),
        sum(r["旧批次互换"] for r in pairs),
        sum(r["对照批次互换"] for r in pairs),
    )


if __name__ == "__main__":
    from project import view

    root, out, account = map(Path, sys.argv[1:])
    v = view(root / "align", root / "rebuilt", account)
    save(out, v["curves"], v["vector"], SUBJECTS, published())
