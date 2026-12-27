"""Keep exact technical returns and estimate scale separately from the active result database."""

import lzma
import shutil
import sys
from fractions import Fraction
from pathlib import Path
from statistics import mean

from size_check import raw
from vault import BLOCK, GIB, RESERVE, SLACK, codec, unpack

from strength.adventure import review_budget as old
from strength.adventure import score_spread
from strength.adventure import volunteer_rescue_check as march
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT, checksum


def paired(run):
    checks = raw(run / "road/comparison.json")["rows"]
    require(len(checks) == 9, "unfinished comparison")
    full = [q for q in checks if q["detail"]]
    require(len(full) == 2 and {v["flip"] for v in full} == {True, False}, "missing reverse run")

    def records(item):
        return sorted(s for row in item["rows"] for s in row[2])

    require(records(full[0]) == records(full[1]), "order-dependent branch")
    result = {}
    for n in (8, 16):
        costs = {}
        for k in ("solo", "pair"):
            samples = [q for q in checks if q["cores"] == n and not q["detail"] and q["kind"] == k]
            require(samples and all(q["seconds"] > 0 for q in samples), "timer missing")
            scale = 2 if k == "pair" and n == 16 else 1
            for q in samples:
                require(
                    sorted(v[0] for v in records(q)) == sorted(list(range(16)) * scale),
                    "wrong run count",
                )
            costs[k] = {
                "nominal": 16 * scale,
                "wall": mean(q["seconds"] for q in samples),
                "taskSeconds": mean(q["sum"] for q in samples),
                "busy": mean(n * 16 * scale / q["sum"] for q in samples),
                "wave": mean(16 * scale / q["seconds"] for q in samples),
            }
        costs["gain"] = 1 - costs["pair"]["wall"] / costs["solo"]["wall"] / (2 if n == 16 else 1)
        result[str(n)] = costs
    result["events"] = sum(s[2]["count"] for s in records(full[0]))
    return result


def pace(run):
    bank = old.menu()
    scale = old.budget_table(old.PUBLIC)
    road = paired(run)
    rows = []
    for method in ("busy", "wave"):
        base = old.single(bank, scale, set(bank), 0, method)
        placement = old.single(bank, scale, {"3A"}, 0, method)
        roster = old.decks()
        for label, subset in [
            ("all", list(roster.values())),
            ("Cleric", [v for k, v in roster.items() if k.startswith("Cleric/")]),
        ]:
            previous = mean(old.duration(base, d) * 60 for d in subset)
            part = mean(old.duration(placement, d) * 60 for d in subset)
            now = (
                mean(d[11] for d in subset)
                * bank["3A"]["assigned"]
                / road["16"]["pair"][method]
                / 60
            )
            rows.append(
                {
                    "scenario": label,
                    "pace": method,
                    "cases": len(subset),
                    "priorMinutes": previous,
                    "previousRoad": part,
                    "roadOnly": now,
                    "replaceOnlyRoad": previous - part + now,
                }
            )
    return {"timings": road, "positions": rows, "rankEligible": False}


def militia():
    # Different compression levels are applied to the same returned bytes.
    tapes = []
    for folder, tape, pin in (
        (march.PUBLIC, march.TAPE, "tape"),
        (score_spread.PUBLIC, score_spread.TAPE, "raw"),
    ):
        meta = raw(folder / "evidence.json")
        require(checksum(folder / tape) == meta[pin], "unknown retained garrison events")
        tapes.append(lzma.decompress((folder / tape).read_bytes()))
    require(
        len(tapes[0].splitlines()) == len(tapes[1].splitlines()) == 572, "lost garrison opening"
    )
    data = b"".join(tapes)
    v = {"case": "pyarados", "n": 46904, "bytes": len(data)}
    for level in (1, 3, 9):
        size = 0
        for start in range(0, len(data), BLOCK):
            block = data[start : start + BLOCK]
            payload = codec(block, level)
            require(unpack(payload, len(block)) == block, "different militia trace")
            size += len(payload)
        v[str(level)] = size
    return v


def estimates(sizes, free, *, scratch=32 * GIB):
    bank = old.menu()
    fixed = []
    open_positions = 0
    totals = {"raw": Fraction(), "regular": Fraction(), "compact": Fraction()}
    for q, t in bank.items():
        key = q if q in ("4E@20", "throne") else t["anchor"]
        qty = (t["profiles"] + t["routes"]) * t["assigned"]
        if key == "proxy":
            open_positions += qty
            continue
        amounts = totals.fromkeys(totals, Fraction())
        for part in ("profiles", "routes"):
            source = ("1E-reference" if part == "routes" else "1E-cleric") if key == "1E" else key
            row = sizes[source]
            positions = t["assigned"] * t[part]
            for mode in amounts:
                amounts[mode] += Fraction(positions * row[mode], row["n"])
        fixed.append(
            {"case": q, "n": qty, **{m: round(float(v) / GIB, 6) for m, v in amounts.items()}}
        )
        for m in amounts:
            totals[m] += amounts[m]
    count = sum(r["n"] for r in fixed) + open_positions
    require((len(fixed), count) == (15, 248039792), "coverage changed")
    # Free already excludes existing archives. No credit for deleting the old library.
    usable = free - RESERVE - SLACK - scratch
    samples = []
    for per in (64, 128, 256, 512, 1024, 2048, 4096):
        total = int(totals["compact"]) + open_positions * per
        samples.append(
            {
                "each": per,
                "sizeGiB": round(total / GIB, 3),
                "afterGiB": round((free - total - scratch) / GIB, 3),
                "fits": total <= usable,
                "twoFit": 2 * total <= usable,
            }
        )
    return {
        "rankEligible": False,
        "positions": count,
        "measured": fixed,
        "open": open_positions,
        "spare": free,
        "scratchScenario": scratch,
        "keep": RESERVE,
        "margin": SLACK,
        "availableForUnknownPerRow": int((usable - totals["compact"]) // open_positions),
        "ifTwoCopies": int((usable / 2 - totals["compact"]) // open_positions),
        "subtotalGiB": {k: round(float(v) / GIB, 4) for k, v in totals.items()},
        "unknownCases": samples,
    }


def prices(root):
    sizes = {}
    for row in raw(root / "native/traffic.json"):
        sizes[row["case"]] = {
            "n": row["n"],
            "raw": row["bytes"],
            "regular": row["3"],
            "compact": row["9"],
        }
    for term in raw(root / "frames/slabs.json"):
        if term["mode"] == "dictionary":
            sizes[term["topic"]]["compact"] = term["9"]
    for r in raw(root / "sizes/measure.json"):
        if r["source"] in ("3A", "throne", "4E@20"):
            sizes[r["source"]] = {
                "n": r["n"],
                "raw": r["raw"],
                "regular": r["3"][0],
                "compact": r["9"][0],
            }
    control = militia()
    sizes["pyarados"] = {
        "n": control["n"],
        "raw": control["bytes"],
        "regular": control["3"],
        "compact": control["9"],
    }
    return sizes


def emit(root, out, volume):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "fresh external output",
    )
    out.mkdir()
    speed = pace(root)
    sizes = prices(root)
    result = estimates(sizes, shutil.disk_usage(volume).free)
    result["profiles"] = sizes
    (out / "space.json").write_bytes(encode(result))
    (out / "speed.json").write_bytes(encode(speed))
    print({k: v for k, v in result.items() if k not in ("measured", "profiles")})
    print(speed)


if __name__ == "__main__":
    emit(*map(Path, sys.argv[1:4]))
