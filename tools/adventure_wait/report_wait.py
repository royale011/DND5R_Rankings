"""Replay the arithmetic and match every return to an independently retained receipt."""

import json
import math
import re
import sys
from pathlib import Path
from statistics import mean

import hold
import quiet
import stress
from cross import extra

from strength.adventure import review_budget as old
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
PUBLIC = ROOT / "docs/work-notes/wait-20261228"


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(stamp):
    return isinstance(stamp, str) and re.fullmatch("[0-9a-f]{64}", stamp)


def intervals(s, detailed, end):
    indices, rounds, counts, moves, finished = [], 0, 0, 0, 4535
    for row in s["spans"]:
        require(
            len(row) == (9 if detailed else 6) and all(type(n) is int for n in row[:6]),
            "interval fields",
        )
        now, destination, stop, pairs, start, first = row[:6]
        require(
            finished + 24 <= now < destination < stop <= end + 1
            and pairs > 0
            and (stop - 1 - now) // 12 == pairs
            and now + 12 * pairs == destination
            and start >= counts + 184
            and first >= moves + 56,
            "guard or interval length",
        )
        if detailed:
            require(
                fingerprint(row[6]) and row[7:] == [92 * pairs, 28 * pairs], "changed clock proof"
            )
        finished = destination
        counts = start + pairs * 92
        moves = first + pairs * 28
        indices.append([now, destination, stop, pairs, counts - start, moves - first])
        rounds += pairs * 2
    require(
        rounds > 0 and (rounds, rounds * 46, rounds * 14) == (s["merged"], s["events"], s["moves"]),
        "incomplete patrol",
    )
    return indices


def check(data):
    rows = data["audit"]
    plan = [("wait", False), ("shadow", False), ("wait", True)] + [
        (m, False) for m in ["prior", "field", "wait", "wait", "field", "prior"]
    ]
    require([(v["mode"], v["flip"]) for v in rows] == plan, "incomplete sequence")
    ed = rows[0]["edition"]
    require(fingerprint(ed) and ed != quiet.PARENT and data["engine"] == ed, "unbound trial")
    verified = read(old.PUBLIC / "events.json")["thin"]["rows"]
    taps, stats = [], {}
    for i, r in enumerate(rows):
        detail = i < 3
        require(
            r["kind"] == "pair"
            and r["detail"] == detail
            and r["edition"] == (quiet.PARENT if r["mode"] == "prior" else ed),
            "wrong engine",
        )
        expected = list(range(int(r["flip"]), 16, 2)) if detail else list(range(16))
        require(
            [q[0] for q in r["rows"]] == expected
            and len(expected) == r["cores"]
            and math.isfinite(r["seconds"])
            and r["seconds"] > 0
            and abs(r["sum"] - sum(q[1] for q in r["rows"])) < 1e-4,
            "tasks or timing",
        )
        for n, t, checks, values in r["rows"]:
            require(t > 0 and all(x >= 0 and math.isfinite(x) for x in values[:4]), "timer")
            require(
                checks
                == [[j, verified[j][2], verified[j][3][0] if detail else None] for j in (n, n ^ 1)],
                "return or event digest",
            )
            if r["mode"] in ("prior", "field"):
                require(
                    values[4:] == ([] if r["mode"] == "prior" else [None]), "baseline used waiting"
                )
                continue
            spans = intervals(values[4], detail, 9509)
            if i == 0:
                stats[n] = values[4]
                taps.extend(spans)
            else:
                actual = values[4]
                expected_stats = stats[n & ~1]
                if not detail:
                    expected_stats = {
                        **expected_stats,
                        "spans": [z[:6] for z in expected_stats["spans"]],
                    }
                require(actual == expected_stats, "changed wait, decision or expenditure")
    held = data["held"]
    require(
        held["inputs"] == [hold.unique(i) for i in range(8)]
        and held["rankEligible"] is False
        and len(held["results"]) == 8
        and held["engine"] == ed,
        "held panel",
    )
    for key, (seed, ms, proof) in zip(held["inputs"], held["results"], strict=True):
        require(key == seed and fingerprint(proof), "lost fresh input")
        intervals(ms, False, 9509)
    require([x["label"] for x in data["stress"]] == list(stress.CASES), "stress labels")
    for x in data["stress"]:
        require(
            x["engine"] == ed
            and fingerprint(x["main"])
            and all(not (s < 4799 <= f) for s, f, *_ in intervals(x["stats"], False, 4991)),
            "missed intervention",
        )
    require(
        data["stress"][0]["counts"].get("assembly-started") == 4
        and data["stress"][2]["counts"].get("native death save resolved", 0) > 0,
        "inactive controls",
    )
    store = data["storage"]
    require(
        store["rankEligible"] is False
        and store["engine"] == ed
        and len(store["rows"]) == len(verified) == 16,
        "archive size",
    )
    for q, a in zip(store["rows"], verified, strict=True):
        require(
            q["records"] == a[3][0]["count"]
            and q["best"] == min(q["stored"], q["direct"])
            and fingerprint(q["same"]),
            "archive integrity",
        )
    require(
        store["totals"]
        == {
            k: sum(q[k] for q in store["rows"])
            for k in ("records", "raw", "packed", "direct", "stored", "best")
        },
        "archive totals",
    )
    case = data["columns"]
    require(
        case["rankEligible"] is False
        and case["lines"] == 16
        and case["rows"] == [z[2] for z in verified]
        and fingerprint(case["sha"]),
        "wrong column archive",
    )
    require(
        [z["level"] for z in case["sizes"]] == [3, 9]
        and all(
            0 < z["stored"] <= z["prior"] + 1 and z["mode"] in ("A", "C") for z in case["sizes"]
        ),
        "codec changed",
    )
    return taps


def estimates(data):
    taps = check(data)
    clock = data["audit"]
    rates = {}
    for mode in ("prior", "field", "wait"):
        group = [v for v in clock if v["mode"] == mode and not v["detail"]]
        require(len(group) == 2 and all(v["cores"] == 16 for v in group), "timing pair")
        rates[mode] = {
            "wall": mean(v["seconds"] for v in group),
            "wave": mean(32 / v["seconds"] for v in group),
            "busy": mean(32 * 16 / v["sum"] for v in group),
        }
    bank = old.menu()
    rate = old.budget_table(old.PUBLIC)
    books = old.decks()
    prev = read(ROOT / "docs/work-notes/exact-20261228/speed.json")
    positions = bank["3A"]["assigned"]
    require(positions == 2288 and len(books) == 439, "new roster")
    borrowed = {k for k, row in bank.items() if row["level"] >= 3 and row["anchor"] == "proxy"}
    require(len(borrowed) == 34, "new timing anchors")
    budgets = []
    for method in ("busy", "wave"):
        guessed = old.single(bank, rate, borrowed, 0, method)
        full = old.single(bank, rate, set(bank), 0, method)
        without = old.single(bank, rate, set(bank) - {"3A"}, 0, method)
        for tag, decks in [
            ("all", list(books.values())),
            ("Cleric", [v for k, v in books.items() if k.startswith("Cleric/")]),
        ]:
            previous = next(
                q for q in prev["positions"] if q["scenario"] == tag and q["pace"] == method
            )
            other = mean(old.duration(without, q) * 60 for q in decks)
            oldtotal = mean(old.duration(full, q) * 60 for q in decks)
            require(
                abs(previous["priorMinutes"] - oldtotal) < 1e-6
                and abs(previous["previousRoad"] + other - oldtotal) < 1e-6,
                "previous timing changed",
            )
            road = positions * mean(d[11] for d in decks) / rates["wait"][method] / 60
            borrowed_minutes = mean(old.duration(guessed, q) * 60 for q in decks)
            budgets.append(
                {
                    "scenario": tag,
                    "method": method,
                    "count": len(decks),
                    "road": road,
                    "earlier": previous["replaceOnlyRoad"],
                    "next": road + other,
                    "excludingRoad": other,
                    "atBorrowedRate": borrowed_minutes,
                    "ifFree": road + other - borrowed_minutes,
                }
            )
    return {
        **extra(data),
        "edition": data["engine"],
        "intervals": len(taps),
        "seconds": sum(f - s for s, f, *_ in taps),
        "rounds": sum(t[3] * 2 for t in taps),
        "moves": sum(t[5] for t in taps),
        "coalesced": sum(t[4] for t in taps),
        "events": data["storage"]["totals"]["records"],
        "rates": rates,
        "estimates": budgets,
        "usingOtherTiming": sorted(borrowed),
        "rankEligible": False,
    }


def load(folder):
    names = ("audit", "storage", "held", "stress", "columns", "windows", "sea", "bayfull")
    result = {name: read(folder / (name + ".json")) for name in names}
    result["engine"] = result["audit"][0]["edition"]
    return result


def sources():
    return {
        p.name: checksum(p)
        for p in sorted(HERE.iterdir())
        if p.suffix in (".py", ".inc", ".mjs") and p.name != "checks_wait.py"
    }


def collect(root, tag, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external evidence",
    )
    tasks = {
        "audit": ("fast", "audit"),
        "storage": ("trace_bytes", "storage"),
        "held": ("hold", "held"),
        "stress": ("stress", "out"),
        "columns": ("pack", "columns"),
    }
    blobs = {}
    for label, (run, name) in tasks.items():
        blobs[label] = (root / (run + tag) / (name + ".json")).read_bytes()
    for label, run, filename in [
        ("sea", "sea", "time"),
        ("bayfull", "bayfull", "review"),
        ("windows", "forest", "conditions"),
    ]:
        blobs[label] = (root / (run + tag) / (filename + ".json")).read_bytes()
    out.mkdir(parents=True)
    for k, blob in blobs.items():
        (out / (k + ".json")).write_bytes(blob)
    result = estimates(load(out))
    (out / "summary.json").write_bytes(encode(result))
    evidence = {p.name: checksum(p) for p in out.glob("*.json")}
    (out / "proof.json").write_bytes(
        encode(
            {"files": evidence, "scripts": sources(), "parent": quiet.PARENT, "rankEligible": False}
        )
    )
    verify(out)


def verify(folder):
    proof = read(folder / "proof.json")
    require(
        proof["parent"] == quiet.PARENT
        and proof["scripts"] == sources()
        and proof["rankEligible"] is False
        and set(proof["files"])
        == {
            k + ".json"
            for k in [
                "audit",
                "storage",
                "held",
                "stress",
                "columns",
                "windows",
                "sea",
                "bayfull",
                "summary",
            ]
        },
        "incomplete trial",
    )
    for k, sha in proof["files"].items():
        require(sha == checksum(folder / k), "changed file " + k)
    summary = estimates(load(folder))
    require(read(folder / "summary.json") == summary, "different estimate")
    print(encode(summary).decode())


if __name__ == "__main__":
    if len(sys.argv) == 4:
        collect(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
    else:
        verify(Path(sys.argv[1]) if len(sys.argv) > 1 else PUBLIC)
