"""Verify each retained position and its original scenario weight before aggregating."""

import csv
import io
import json
import lzma
import sys
from pathlib import Path
from statistics import mean

import assemble
import gates
import ledger
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
DEST = ROOT / "docs/work-notes/changes-20261228"
CASES = {"2A": 192, "2E": 52, "3A": 32, "4C": 40, "doors": 256}
ITEMS = (*CASES, "controls", "receipts", "clients", "fresh", "balanced")


def book(work):
    inputs = {k: play.read(work / (k + ".audit")) for k in CASES}
    inputs.update(
        {k: play.read(work / "compact" / (k + ".json")) for k in ("controls", "receipts")}
    )
    inputs["clients"] = {
        k: [play.read(work / "client" / k / str(i) / "timing.json") for i in range(4)]
        for k in ("2A", "3A")
    }
    inputs["fresh"] = play.read(work / "extra/test.json")
    inputs["balanced"] = play.read(work / "schedule/report.json")
    return inputs


def index(data):
    rows = {}
    by = {}
    for day, n in CASES.items():
        value = data[day]
        require(
            value["day"] == day
            and not value["rankEligible"]
            and len(value["cases"]) == n
            and set(value["timings"]) == set(assemble.MODES),
            "missing panel",
        )
        for stats in value["timings"].values():
            require(
                stats["workers"] == 16 and min(stats["jobs"]) > 0 and stats["wall"] > 0,
                "wrong controls",
            )
        for i, req, group in value["cases"]:
            require(
                i not in rows and req["day"] == day and set(group) == set(assemble.MODES),
                "unpaired group",
            )
            rows[i] = req
            for m, faces in group.items():
                lower, upper = (1, 12 if m == "team" else 1) if day == "4C" else (0, 0)
                require(
                    set(faces) == {str(f) for f in range(lower, upper + 1)},
                    "rolled away an outcome",
                )
                for z, (h, j, v, proof) in faces.items():
                    require(
                        len(h) == len(proof) == 64
                        and m == j["mode"]
                        and req["request"].get("seed", req["request"].get("q", {}).get("seed"))
                        == j["key"],
                        "different observer",
                    )
                    ledger.validate(j)
                    if m == "parent" and req["prior"]:
                        require(proof == req["prior"], "original result does not match")
                    by[i, m, int(z)] = [h, j, v, proof]
    require(set(rows) == set(range(572)) and len(by) == 2728, "incomplete catalog")
    return rows, by


def linked(data, day, rows, by):
    proof = data["receipts"][day]
    parents = {}
    for i, m, record in proof["parents"]:
        require(
            rows[i]["day"] == day and m in ledger.PAIR and (i, m) not in parents, "duplicate parent"
        )
        h, a, _, _ = by[i, m, int(day == "4C")]
        require(
            record
            == {
                "case": digest(rows[i]),
                "first": a["first"],
                "digest": h,
                "tests": len(a["tests"]),
                "journal": digest(a),
            },
            "changed earlier inputs",
        )
        parents[i, m] = record
    require(len(parents) == 2 * CASES[day], "unpaired parent")
    for m in ("fixed", "team"):
        lookup = {}
        for i, t, f in by:
            if t != m or rows[i]["day"] != day:
                continue
            src = next((k for k in ledger.PAIR if m not in parents[i, k]["first"]), "full")
            if src != "full":
                h, j, v, _ = by[i, m, f]
                other, old, was, _ = by[i, src, int(day == "4C")]
                require(
                    h == other and j["tests"] == old["tests"] and not j["paid"] and v == was,
                    "silent decision difference",
                )
            lookup[i, f] = src
        if day == "doors":
            require(set(lookup.values()) == {"full"}, "new late-only opportunities")
            continue
        plan, receipt = proof["runs"][m]
        require(
            plan["mode"] == m
            and plan["key"] == proof["bank"]["key"]
            and plan["rankEligible"] is False
            and receipt["rankEligible"] is False
            and plan["seconds"] >= plan["allocation"] >= 0
            and plan["total"] == len(lookup),
            "changed clock",
        )
        expected = [
            [i, m, f, s, by[i, m, f][0]] for (i, f), s in sorted(lookup.items()) if s != "full"
        ]
        require(
            plan["inherited"] == expected
            and plan["actuallyRan"] + len(expected) == len(lookup)
            and plan["onlyParent"] == sum(r[3] == "parent" for r in expected),
            "incorrect dispatch",
        )
        require(
            len(receipt["verified"]) == len(lookup)
            and receipt["verified"]
            == [
                [i, f, s, by[i, m, f][0], digest(by[i, m, f][1])]
                for (i, f), s in sorted(lookup.items())
            ],
            "lost caller result",
        )


def timing(data, rows, by):
    out = {}
    for day in ("3A", "2A"):
        actual = data["clients"][day]
        expect = {
            (i, f)
            for i, m, f in by
            if m == "team" and rows[i]["day"] == day and not rows[i]["request"].get("control")
        }
        require(
            len(actual) == 4 and len(expect) == (96 if day == "2A" else 32),
            "wrong caller population",
        )
        for n, x in enumerate(actual):
            require(
                not x["rankEligible"]
                and x["direct"] == (n in (0, 3))
                and x["reverse"] == (n >= 2)
                and 0 < x["clock"] <= x["seconds"]
                and x["ran"] == sum(r[2] == "full" for r in x["trace"]),
                "wrong timing conditions",
            )
            require(
                [(i, f) for i, f, *_ in x["trace"]] == sorted(expect, reverse=x["reverse"]),
                "input order",
            )
            for i, f, s, h, j in x["trace"]:
                a, z, *_ = by[i, "team", f]
                parent = next(
                    (k for k in ledger.PAIR if "team" not in by[i, k, f][1]["first"]), "full"
                )
                require(
                    h == a and j == digest(z) and s == ("full" if x["direct"] else parent),
                    "wrong record or source",
                )
        direct = mean(x["seconds"] for x in actual if x["direct"])
        fast = mean(x["seconds"] for x in actual if not x["direct"])
        out[day] = {
            "count": len(expect),
            "baseline": direct,
            "reuse": fast,
            "ran": actual[1]["ran"],
            "saved": round(100 * (1 - fast / direct), 2),
        }
    episodes = data["balanced"]
    require(len(episodes) == 4, "load trials")
    for n, (x, k) in enumerate(zip(episodes, (1, 2, 2, 1), strict=True)):
        tasks = [i for pack in x["tasks"] for i in pack]
        require(
            x["waves"] == k
            and x["reverse"] == (n >= 2)
            and len(x["tasks"]) == len(x["workers"]) == 16 * k
            and not x["rankEligible"]
            and 0 < x["running"] <= x["wall"]
            and x["traces"] == data["clients"]["2A"][1]["trace"]
            and sorted(tasks) == sorted(i for i, f, src, *_ in x["traces"] if src == "full")
            and all(len({rows[i]["unit"] for i in batch}) == 1 for batch in x["tasks"]),
            "regrouping changed work",
        )
    sample = out["2A"]
    sample["previous"] = sample["reuse"]
    sample["waves"] = [mean(p["wall"] for p in episodes if p["waves"] == w) for w in (1, 2)]
    sample["reuse"] = sample["waves"][1]
    sample["saved"] = round(100 * (1 - sample["reuse"] / sample["baseline"]), 2)
    return out


def late(data, rows, by):
    controls = data["controls"]
    for mode, (trace, clock) in controls["perTurn"].items():
        wanted = [
            [i, by[i, mode, 0][0], digest(by[i, mode, 0][1])]
            for i in rows
            if rows[i]["day"] == "3A"
        ]
        require(
            trace == sorted(wanted, reverse=True) and clock["workers"] == 16, "skipped intervention"
        )
    for tag, (info, tests) in controls["checks"].items():
        m = info["mode"]
        require(
            info["rankEligible"] is False
            and info["seconds"] > 0
            and sorted(r[0] for r in tests)
            == sorted(i for i, x in rows.items() if x["day"] == "2E"),
            "missing bedside probes",
        )
        choices = {i for line in info["schedule"] for i in line}
        pressure = {i: (h, j, s) for i, h, j, q, s in controls["pressure"]["rows"]}
        require(
            len(choices) == sum(map(len, info["schedule"])) and len(tests) == len(info["rows"]),
            "bad representatives",
        )
        for (n, h, j), (i, owner, reads, stamp) in zip(tests, info["rows"], strict=True):
            require(
                n == i
                and owner in choices
                and gates.match(rows[i]["request"], rows[owner]["request"], reads)
                and (i not in choices or i == owner),
                "wrong later receipt",
            )
            if info["cautious"]:
                require(pressure[i] == (h, j, stamp), "different reserve")
            else:
                require(
                    h == by[i, m, 0][0] and j == digest(by[i, m, 0][1]),
                    "later choice changed result",
                )
    for tag in ("one", "last", "empty"):
        receipts = controls["resource"][tag]
        require(
            len(receipts)
            == len({(r[0], r[1]) for r in receipts})
            == {"one": 32, "empty": 40, "last": 480}[tag],
            "lost pool",
        )
        for i, f, h, j, v in receipts:
            ledger.validate(j)
            require(j["initial"] == int(tag != "empty"), "wrong pool")
            if tag == "one":
                require(
                    rows[i]["day"] == "3A" and f == 0 and len(j["paid"]) <= 1 and 0 <= v[0] <= 2,
                    "unpaid light",
                )
            else:
                require(
                    h == by[i, "parent" if tag == "empty" else "team", f][0], "impossible price"
                )
    require(len(data["receipts"]["tail"]) == 2, "no mirror")
    for rep, (note, lines) in enumerate(data["receipts"]["tail"]):
        require(
            note["reverse"] == bool(rep)
            and note["key"] == data["receipts"]["4C"]["bank"]["key"]
            and note["inherited"] == data["receipts"]["4C"]["runs"]["team"][0]["inherited"]
            and len(lines) == note["count"] == 312
            and sum(v[2] for v in lines) == note["shared"],
            "bad continuation",
        )
        all_items = {(i, f) for i, m, f in by if m == "team" and rows[i]["day"] == "4C"}
        require(
            all_items - {(a, c) for a, b, c, *_ in note["inherited"]}
            == {(i, f) for i, f, *_ in lines},
            "outcome missing",
        )
        for i, f, hit, link, h, j in lines:
            require(
                h == by[i, "team", f][0]
                and j == digest(by[i, "team", f][1])
                and link in play.bridge.faces.SEEDS,
                "lost d12 result",
            )


def series(data, day, rows, by):
    held = day == "fresh"
    controls = data["controls"]
    if held:
        q = data["fresh"]
        ids = {i: r for i, r in enumerate(q["panel"])}
        require(
            q["rankEligible"] is False
            and len(ids) == 64
            and {
                (r["request"]["level"], r["request"]["lane"], r["request"]["seed"])
                for r in ids.values()
            }
            == {
                (l, g, s)
                for l in (9, 10)
                for g in ("square", "alternating")
                for s in range(741001, 741017)
            },
            "missing fresh strata",
        )
        arms = {tag: {i: x[1] for i, x in enumerate(cases)} for tag, v, cases in q["runs"]}
    else:
        ids = {i: r for i, r in rows.items() if r["day"] == day}
        arms = {m: {i: by[i, m, 0][2] for i in ids} for m in assemble.MODES}
        for k in ("pressure", "watchOrders", "wide", "wideOrders"):
            r = controls[k]
            if day == r["day"]:
                arms[r["mode"] + "-care"] = {i: x for i, h, j, x, s in r["rows"]}
    require(
        set(arms) == set(assemble.MODES) | {"team-care", "orders-care"}
        and all(set(v) == set(ids) for v in arms.values()),
        "different roster",
    )
    result = []
    for name, tests in arms.items():
        for i, v in tests.items():
            require(
                v["complete"] == bool(v["passed"] and v["ready"] and v["halted"] == 2)
                and 0 <= v["dead"] <= 4,
                "only one gate",
            )
            q = ids[i]["request"]
            result.append(
                {
                    "panel": day,
                    "mode": name,
                    "level": q["level"],
                    "seed": q["seed"],
                    "grid": q["lane"],
                    "gates": v["halted"],
                    "passage": int(v["passed"]),
                    "complete": int(v["complete"]),
                    "deaths": v["dead"],
                    "seconds": v["at"],
                    "rankEligible": False,
                }
            )
    return result


def reports(data):
    rows, by = index(data)
    for day in CASES:
        linked(data, day, rows, by)
    clocks = timing(data, rows, by)
    late(data, rows, by)
    summary = {}
    table = []
    for day in ("2E", "doors", "fresh"):
        pairs = series(data, day, rows, by)
        table.extend(pairs)
        summary[day] = {
            m: {
                label: sum(v[label] for v in pairs if v["mode"] == m)
                for label in ("passage", "complete", "deaths")
            }
            for m in ("parent", "fixed", "orders", "team", "orders-care", "team-care")
        }
    geo = data["2A"]["geometry"]
    require(
        len(geo) == 48
        and all(v["primary"] == "square" and not v["quarantined"] for v in geo.values()),
        "recheck both rulers",
    )
    summary["town"] = {}
    for mode in assemble.MODES:
        cases = [
            by[i, mode, 0]
            for i, r in rows.items()
            if r["day"] == "2A" and not r["request"]["control"]
        ]
        require(len(cases) == 96, "missing party")
        summary["town"][mode] = {
            "dead": sum(v[2]["deaths"] for v in cases),
            "goals": {
                n: [sum(row[2]["bounds"][n][t] for row in cases) for t in range(2)]
                for n in ("residents", "relic", "secure", "message")
            },
        }
    for k in ("2A", "3A"):
        groups = [
            (by[i, "parent", 0], by[i, "team", 0], by[i, "orders", 0])
            for i, r in rows.items()
            if r["day"] == k and not r["request"].get("control")
        ]
        no_use = [(a, b, c) for a, b, c in groups if not b[1]["paid"] and a[0] != b[0]]
        require(no_use and all(b[0] == c[0] for a, b, c in no_use), "changed without a legal order")
        summary[k + "-unused"] = {
            "different": len(no_use),
            "differentEnds": sum(
                a[2].get("bounds", a[2]["score"] if k == "3A" else [])
                != b[2].get("bounds", b[2]["score"] if k == "3A" else [])
                for a, b, c in no_use
            ),
        }
    summary["roads"] = {}
    for m in assemble.MODES:
        q = [
            by[i, m, 0][2]
            for i, r in rows.items()
            if r["day"] == "3A" and r["request"]["plan"] == "rotate"
        ]
        require(len(q) == 16, "unbalanced deployment")
        summary["roads"][m] = {k: sum(v[k] for v in q) for k in ("map", "held", "dead")} | {
            "range": [mean(v["score"][j] for v in q) for j in (0, 1)]
        }
    summary["speaker"] = {}
    for m in assemble.MODES:
        positions = [by[i, a, f][2] for i, a, f in by if a == m and rows[i]["day"] == "4C"]
        n = len(positions)
        require(n == (480 if m == "team" else 40), "lost d20 weight")
        summary["speaker"][m] = {
            "count": n,
            "lowerPrice": sum(v["fee"] == 250 for v in positions),
            "people": mean(v["delivered"] for v in positions),
            "charges": sum(v["charge"] for v in positions),
        }
    require(summary["speaker"]["team"]["lowerPrice"] == 414, "price verification")
    extra = {
        "direct": data["4C"]["timings"]["team"]["wall"],
        "group": mean(row[0]["seconds"] for row in data["receipts"]["tail"]),
    }
    return {"readings": summary, "time": clocks, "other": extra, "rankEligible": False}, table


def material(data, summary, rows):
    roads = []
    for i, q, runs in data["3A"]["cases"]:
        for mode, x in runs.items():
            h, j, v, _ = x["0"]
            roads.append(
                {
                    "seed": q["request"]["q"]["seed"],
                    "route": q["request"]["q"]["window"],
                    "initial": q["request"]["plan"],
                    "mode": mode,
                    "assignment": v["plan"],
                    "used": len(j["paid"]),
                    "left": j["remaining"],
                    "held": v["held"],
                    "delivered": int(v["map"]),
                    "dead": v["dead"],
                    "low": v["score"][0],
                    "high": v["score"][1],
                    "rankEligible": False,
                }
            )
    table = []
    for i, q, runs in data["2A"]["cases"]:
        req = q["request"]
        for mode, x in runs.items():
            h, j, v, _ = x["0"]
            table.append(
                {
                    "seed": req["seed"],
                    "grid": req["mode"],
                    "control": req["control"],
                    "mode": mode,
                    "decision": next(
                        (p[3][mode] for p in j["tests"] if p[0] == "assign-aid"), "unchanged"
                    ),
                    "power": len(j["paid"]),
                    "changed": h != runs["parent"]["0"][0],
                    "dead": v["deaths"],
                    **{
                        k + suffix: pair[col]
                        for k, pair in v["bounds"].items()
                        for col, suffix in enumerate(("Low", "High"))
                    },
                    "rankEligible": False,
                }
            )
    overview = []
    for k in CASES:
        for m in ("fixed", "team"):
            b = data["receipts"][k]
            if k == "doors":
                fast = 0
                total = ran = 256
                initial = 0
            else:
                p, _cert = b["runs"][m]
                total = p["total"]
                ran = p["actuallyRan"]
                initial = p["onlyParent"]
                fast = p["seconds"]
            overview.append(
                {
                    "case": k,
                    "mode": m,
                    "n": total,
                    "parent": initial,
                    "newOrders": total - ran - initial,
                    "separate": ran,
                    "baselineSeconds": round(data[k]["timings"][m]["wall"], 4),
                    "schedulerSeconds": round(fast, 4) if fast else "",
                    "precomputeSeconds": round(
                        sum(data[k]["timings"][z]["wall"] for z in ledger.PAIR)
                        + b["bank"]["seconds"],
                        4,
                    ),
                    "bytes": sum(b["bank"]["sizes"].values()),
                    "rankEligible": False,
                }
            )
    groups = []
    for group in ("2E", "doors", "fresh"):
        for level in (9, 10):
            for grid in ("square", "alternating"):
                for part in ("A", "B", "other"):
                    for name in ("parent", "fixed", "orders", "team", "orders-care", "team-care"):
                        picks = [
                            r
                            for r in rows
                            if r["panel"] == group
                            and r["level"] == level
                            and r["mode"] == name
                            and r["grid"] == grid
                            and part
                            == ("other" if group != "doors" else "A" if r["seed"] < 300000 else "B")
                        ]
                        if not picks:
                            continue
                        groups.append(
                            {
                                "group": group,
                                "level": level,
                                "grid": grid,
                                "batch": part,
                                "mode": name,
                                "rows": len(picks),
                                "seeds": len({r["seed"] for r in picks}),
                                **{
                                    x: sum(r[x] for r in picks)
                                    for x in ("complete", "passage", "deaths")
                                },
                                "rankEligible": False,
                            }
                        )
    return {"roads.csv": roads, "town.csv": table, "gates.csv": groups, "cost.csv": overview}


def csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def outputs(data):
    report, rows = reports(data)
    return {
        "summary.json": encode(report),
        "compare.html": (HERE / "panel.html.in")
        .read_bytes()
        .replace(b"__DATA__", encode(report).replace(b"<", b"\\u003c")),
        **{k: csv_bytes(v) for k, v in material(data, report, rows).items()},
    }


def code():
    return {
        p.name: checksum(p)
        for p in sorted(HERE.iterdir())
        if p.suffix in (".py", ".mjs", ".in") and p.name != "checks.py"
    }


def pack(work, dst):
    ledger.check_space(dst)
    require(not dst.exists(), "fresh output outside checkouts")
    data = book(work)
    dst.mkdir()
    for key, content in outputs(data).items():
        (dst / key).write_bytes(content)
    for key, v in data.items():
        (dst / (key + ".json.xz")).write_bytes(lzma.compress(encode(v), preset=4))
    manifest = {
        "sources": assemble.bind_rules(),
        "tools": code(),
        "files": {p.name: checksum(p) for p in sorted(dst.iterdir())},
        "rankEligible": False,
    }
    (dst / "index.json").write_bytes(encode(manifest))
    verify(dst)


def load(folder):
    meta = play.read(folder / "index.json")
    names = {k + ".json.xz" for k in ITEMS} | {
        "summary.json",
        "compare.html",
        "cost.csv",
        "roads.csv",
        "town.csv",
        "gates.csv",
    }
    require(
        meta["rankEligible"] is False
        and meta["tools"] == code()
        and meta["sources"] == assemble.bind_rules()
        and set(meta["files"]) == names,
        "missing binding",
    )
    for file, stamp in meta["files"].items():
        require(checksum(folder / file) == stamp, "changed " + file)
    return {
        key: json.loads(lzma.decompress((folder / (key + ".json.xz")).read_bytes()))
        for key in ITEMS
    }


def verify(folder):
    data = load(folder)
    for name, b in outputs(data).items():
        require(b == (folder / name).read_bytes(), "different " + name)
    print("cross-checked", len(index(data)[1]), checksum(folder / "summary.json"))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        pack(*map(Path, sys.argv[1:]))
    else:
        verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DEST)
