"""Validate measured work before making any optional cost projection."""

import csv
import io
import json
import lzma
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import after_offer
import bridge
import field
import rates

from strength.adventure import review_budget as budget
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
PUBLIC = ROOT / "docs/work-notes/anchors-20261228"
PREV = ROOT / "docs/work-notes/wait-20261228"
FAMILIES = {"2E": 52, "2A": 192, "4A": 512}
ORDERS = ("original", "candidate", "candidate", "original")


def read(path):
    return json.loads(path.read_bytes())


def stats(samples):
    require(
        samples
        and all(
            math.isfinite(w)
            and w > 0
            and sum(t) > 0
            and n > 0
            and all(q > 0 and math.isfinite(q) for q in t)
            for n, w, t in samples
        ),
        "clock or denominator",
    )
    sizes = {n for n, w, t in samples}
    require(len(sizes) == 1, "unequal batches")
    return {
        "n": sizes.pop(),
        "runs": [w for n, w, t in samples],
        "wall": mean(w for n, w, t in samples),
        "busy": mean(16 * n / sum(t) for n, w, t in samples),
        "wave": mean(n / w for n, w, t in samples),
    }


def column(data):
    original, fast, price, fold = data
    old = bridge.validate(original)
    for col in (original, fast):
        entries = [
            (label, r["q"]) for batch in col["batches"] for label, _, r, _ in batch["results"]
        ]
        require(
            entries == [(k, q) for q in bridge.requests() for k in bridge.BASE]
            and all(
                r["rankEligible"] is False and t > 0 and proof and proof[0] > 0
                for batch in col["batches"]
                for label, t, r, proof in batch["results"]
            ),
            "wrong departures",
        )
    require(len(old) == 108 and bridge.validate(fast) == old, "transcript mismatch")
    for k, h in bridge.BASE.items():
        require(
            original["programs"][k][0] == h
            and fast["programs"][k][0] != h
            and fast["programs"][k][-1] == original["programs"][k][1],
            "origin lost",
        )
    require([t["mode"] for t in price] == ["prior", "sparse", "sparse", "prior"], "unmatched times")
    for t in price:
        require(len(t["groups"]) == 1, "unexpected schedule")
        for (label, ref, elapsed, signed), (who, q) in zip(
            t["groups"][0]["rows"], rates.plan(), strict=True
        ):
            require(
                label == who
                and ref == digest(q)
                and elapsed > 0
                and signed == digest(old[label, ref][0]),
                "wrong timed result",
            )
    pair = {}
    for mode, name in (("prior", "original"), ("sparse", "candidate")):
        pair[name] = stats(
            [
                (len(g["rows"]), g["wall"], [r[2] for r in g["rows"]])
                for trial in price
                if trial["mode"] == mode
                for g in trial["groups"]
            ]
        )
    require(fold["source"] == fast["programs"] and fold["rankEligible"] is False, "unknown plan")
    plans = after_offer.family()
    require(
        [(x["audit"], x["mode"], x["reverse"]) for x in fold["runs"]]
        == [
            ("audit", "group", False),
            ("audit", "group", True),
            ("time", "alone", False),
            ("time", "group", False),
            ("time", "group", True),
            ("time", "alone", True),
        ],
        "trial order",
    )
    times = defaultdict(list)
    for x in fold["runs"]:
        hits = 0
        for (name, secs, items), (family, queries) in zip(x["groups"], plans.items(), strict=True):
            require(tuple(name) == family and secs > 0, "family")
            earlier = {}
            for (key, out, owner, used), q in zip(
                items, reversed(queries) if x["reverse"] else queries, strict=True
            ):
                record = old[name[0], key][0]
                require(
                    digest(q) == key and digest(record) == out, "different person or paid price"
                )
                priceKey = record["paid"]
                if x["mode"] == "group":
                    require(
                        used == int(priceKey in earlier)
                        and earlier.setdefault(priceKey, q["seed"]) == owner,
                        "future owner",
                    )
                else:
                    require(not used and owner == q["seed"], "baseline")
                hits += used
        require(hits == (88 if x["mode"] == "group" else 0), "suspicious fold")
        if x["audit"] == "time":
            times[x["mode"]].append(x["wall"])
    return {
        **pair,
        "tests": len(old),
        "events": sum(p[1][0] for p in old.values()),
        "groups": times,
        "saved": 88,
    }


def programs(k, batches):
    ref = batches[0]
    plan = (
        ORDERS
        if k != "4E@19"
        else (
            "original",
            "clock",
            "shared",
            "candidate",
            "candidate",
            "shared",
            "clock",
            "original",
        )
    )
    require(len(plan) == len(batches), "missing phase")
    captures = defaultdict(list)
    locked = {}
    for i, (item, phase) in enumerate(zip(batches, plan, strict=True)):
        inputs = field.panel(k)
        if i >= len(plan) // 2:
            inputs.reverse()
        require(
            item["method"] == phase
            and item["rankEligible"] is False
            and item["runner"] == checksum(field.RUNNER)
            and item["workers"] == 16
            and item["name"] == k,
            "changed input",
        )
        require(
            [r["q"] for r in item["rows"]] == inputs
            and all(r["rankEligible"] is False for r in item["rows"])
            and len(item["jobs"]) == 16,
            "dropped start",
        )
        require(
            (item["sources"][0] == field.PINS[k]) == (phase == "original")
            and locked.setdefault(phase, item["sources"]) == item["sources"],
            "unbound executable",
        )
        field.same(ref, item)
        captures[phase].append((len(inputs), item["wall"], item["jobs"]))
    result = {kind: stats(trials) for kind, trials in captures.items()}
    rows = ref["rows"]
    result.update({"events": sum(r["count"] for r in rows), "cases": len(field.index(ref))})
    if k == "4E@19":
        checks = []
        for run in batches:
            spans = [x for r in run["rows"] for x in r["diagnostic"]]
            if run["method"] in ("candidate", "clock"):
                require(
                    all(
                        0 <= start < stop <= until and 2 <= n <= stop - start + 1
                        for start, stop, until, n in spans
                    ),
                    "bad wakeup",
                )
                checks.append(sorted(spans))
        require(
            len(checks) == 4
            and checks[0]
            and all(s == checks[0] for s in checks)
            and all(x[1] - x[0] == 180 for x in checks[0]),
            "wrong reinforcements",
        )
        result["restWindows"] = len(checks[0])
    if k in ("3C", "4E@17"):
        result["unresolved"] = sum(r["summary"][3] is None for r in rows)
    if k == "2B":
        result["escaped"] = {
            str(key): v
            for key, v in Counter(r["summary"][1].count("arrived") for r in rows).items()
        }
    return result


def cavern(items):
    import cave

    table = {}
    for method in ("legacy", "after", "light", "cover"):
        states = items[method]
        expected = (
            ("slow", "all", "test", "all", "slow") if method == "after" else ("slow", "all", "test")
        )
        require(len(states) == len(expected), "cave tests missing")
        sources = {}
        for i, (batch, mode) in enumerate(zip(states, expected, strict=True)):
            field.same(states[0], batch)
            expected_q = cave.schedule()
            if i >= 3:
                expected_q.reverse()
            require(
                batch["runner"] == checksum(field.RUNNER)
                and batch["rankEligible"] is False
                and [r["q"] for r in batch["rows"]] == expected_q
                and sources.setdefault(mode, batch["sources"]) == batch["sources"],
                "changed cave",
            )
            require(
                all(row["rankEligible"] is False for row in batch["rows"])
                and len(batch["jobs"]) == 64,
                "incomplete cohort",
            )
        require(len({s[0] for s in sources.values()}) == 3, "independent versions")
        require(
            [r["diagnostic"] for r in states[1]["rows"]]
            == [r["diagnostic"] for r in states[2]["rows"]]
            and all(r["diagnostic"]["state"] > 0 for r in states[1]["rows"]),
            "missing cross-check",
        )
        table[method] = states[0]["rows"]
    totals = Counter()
    for q, a, b, c in zip(*[table[t] for t in ("legacy", "after", "light", "cover")], strict=True):
        require(
            q["summary"]["origin"] == a["summary"]["origin"] == b["summary"]["origin"],
            "pre-rest divergence",
        )
        old, usual, early, spell = [r["summary"] for r in (q, a, b, c)]
        if old["stop"] == "movement":
            require(
                usual["ready"]
                and early["ready"]
                and early["confirmed"]
                and usual["confirmed"]
                and usual["at"] - early["at"] == 6
                and usual["check"] - early["check"] == 6
                and usual["life"] == early["life"]
                and usual["remaining"] == early["remaining"],
                "unpaid movement or calendar change",
            )
            for u, t in zip(usual["ready"], early["ready"], strict=True):
                require(
                    u[0] == t[0]
                    and u[1] == usual["cut"] + 3600
                    and t[1] == early["cut"]
                    and u[2] == t[2] == u[-1] // 2
                    and u[3] == u[1] + 6
                    and t[3] == t[1] + 3600
                    and u[4:] == [20, False, u[-1]]
                    and t[4:] == [20, True, u[-1]],
                    "standing not charged",
                )
                totals["stands"] += 1
            totals["opened"] += 1
        else:
            require(field.clean(q) == field.clean(a) == field.clean(b), "unaffected return changed")
        totals["changedByCover"] += int(c["events"] != a["events"])
        totals["confirmed"] += int(usual["confirmed"])
        totals["casualty"] += int(usual["stop"] == "casualty")
        if usual["stop"] == "casualty":
            require(
                len(usual["dead"]) == 3
                and spell["pending"]["free"] == 50555
                and spell["pending"]["saves"][0] == [50553, "Cleric", 0, 2, 3, True, False]
                and spell["pending"]["whenFree"][1] == ["Cleric", 0, False, True]
                and spell["pending"]["afterMinute"][-1] == ["Rogue", 0, True, False]
                and not spell["confirmed"],
                "lost bounded aftermath",
            )
    require(
        totals
        == {"stands": 17, "opened": 15, "changedByCover": 16, "confirmed": 63, "casualty": 1},
        "different intervention",
    )
    allRuns = items["after"]
    x = {
        k: stats([(64, allRuns[i]["wall"], allRuns[i]["jobs"]) for i in pair])
        for k, pair in [("original", [0, 4]), ("candidate", [1, 3])]
    }
    return {
        **x,
        **dict(totals),
        "events": sum(r["count"] for r in table["after"]),
        "reads": sum(sum(r["diagnostic"].values()) for r in allRuns[1]["rows"]),
    }


def recorded(k, items):
    require(len(items) == 2, "missing old or new")
    expected = None
    records = {}
    for i, item in enumerate(items):
        require(
            item["reverse"] is bool(i)
            and item.get("series", False) is False
            and item["perJob"] == (4 if k == "4A" else 1)
            and len(item["jobs"]) * item["perJob"] == FAMILIES[k]
            and item["day"] == k
            and item["rows"] == FAMILIES[k]
            and item["rankEligible"] is False,
            "unregistered job",
        )
        stamps = {}
        sources = {}
        times = []
        for old, new, elapsed, rows in item["jobs"]:
            require(
                (old != new) == bool(i)
                and sources.setdefault(old, new) == new
                and 0 < len(rows) <= item["perJob"],
                "different groups",
            )
            times.append(elapsed)
            for q, proof in rows:
                require(q not in stamps and len(q) == len(proof) == 64, "wrong batch")
                stamps[q] = [old, proof]
        require(
            len(stamps) == FAMILIES[k] and (expected is None or stamps == expected),
            "different trial results",
        )
        expected = stamps
        records["candidate" if i else "original"] = stats([(len(stamps), item["wall"], times)])
    require(digest(stamps) == PANEL_PINS[k], "unknown archive")
    return records


def occupancy():
    entries = list(csv.DictReader((HERE / "limits.tsv").read_text().splitlines(), delimiter="\t"))
    roster = budget.menu()
    openList = {k for k, r in roster.items() if r["level"] >= 3 and r["anchor"] == "proxy"}
    require(
        openList
        == set(read(PREV / "summary.json")["usingOtherTiming"])
        == {r["key"] for r in entries}
        and len(entries) == 34,
        "changed unresolved slots",
    )
    return roster, entries


def schedule(timings):
    bank, rows = occupancy()
    targets = budget.budget_table(budget.PUBLIC)
    books = budget.decks()
    output = []
    for row in rows:
        k = row["key"]
        path = (ROOT / "strength/adventure" / row["witness"]).resolve()
        stat = bank[k]
        require(
            path.is_relative_to(ROOT.resolve())
            and path.is_file()
            and (k in timings) == (row["focus"] == "timed"),
            "missing evidence for " + k,
        )
        load = mean(v[stat["level"]] for v in books.values()) * stat["assigned"]
        item = {
            "case": k,
            "level": stat["level"],
            "title": stat["label"],
            "scope": row["focus"],
            "witness": path.relative_to(ROOT).as_posix(),
            "tested": row["tested"],
            "remaining": row["remaining"],
            "rankEligible": False,
        }
        for method in ("busy", "wave"):
            item[method + "Borrowed"] = round(
                load / (60 * targets["rates"]["2D", "linux16", method]), 5
            )
            item[method + "Conditional"] = (
                round(load / (60 * timings[k]["candidate"][method]), 5) if k in timings else ""
            )
        output.append(item)
    return output


def csv_bytes(rows):
    stream = io.StringIO()
    w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


ADD = (
    "directSecond",
    "ledgerTry",
    "ledgerSecond",
    "recheckNpc",
    "readStage",
    "readBack",
    "auditStage",
)


def additional(inputs, extra, trials):
    # Extra clocks share signatures with the first paired run. The witnesses
    # below are for release validation, not additional independent observations.
    require(set(extra) == set(ADD), "missing additional trials")

    def validate(key, name, reverse, series, seed):
        cur = extra[name]
        old = inputs[key][int(reverse)]
        require(
            cur["day"] == key
            and cur["reverse"] is reverse
            and cur["rankEligible"] is False
            and cur["rows"] == len(cur["jobs"]) == FAMILIES[key]
            and cur["perJob"] == 1
            and cur.get("series", False) is series,
            name,
        )
        require(
            [(u, s) for u, v, t, s in cur["jobs"]] == [(u, s) for u, v, t, s in old["jobs"]],
            "truncated followup",
        )
        ids = {u: v for u, v, t, s in seed["jobs"]}
        require(all(u != v and v == ids[u] for u, v, t, s in cur["jobs"]), "unknown derived code")
        return cur["rows"], cur["wall"], [t for u, v, t, s in cur["jobs"]]

    p = inputs["2E"][1]
    ledgers = [
        validate("2E", name, reverse, True, p)
        for name, reverse in [("ledgerTry", True), ("ledgerSecond", False)]
    ]
    trials["2E"]["beforeLogs"] = stats(
        [
            (52, p["wall"], [r[2] for r in p["jobs"]]),
            validate("2E", "directSecond", False, False, p),
        ]
    )
    trials["2E"]["candidate"] = stats(ledgers)
    v = extra["readStage"]
    old = inputs["2A"][1]
    require(all(x[1] != y[1] for x, y in zip(v["jobs"], old["jobs"], strict=True)), "old plan")
    trials["2A"]["checks"] = {
        "body": stats([validate("2A", "recheckNpc", False, False, old)])["wall"],
        "tiles": stats([validate("2A", "auditStage", False, False, v)])["wall"],
    }
    trials["2A"]["beforeIndex"] = trials["2A"]["candidate"]
    trials["2A"]["candidate"] = stats(
        [
            validate("2A", name, reverse, False, v)
            for name, reverse in [("readStage", True), ("readBack", False)]
        ]
    )


def capacity(records, bank):
    from tape import HEADER

    q = {(r["name"], r["mode"]): r for r in records}
    require(len(q) == len(records) == 6, "missing storage checks")
    physical = {}
    for k, qty in FAMILIES.items():
        n = bank[k]["assigned"] * (bank[k]["profiles"] + bank[k]["routes"])
        summary = {}
        for label in ("direct", "fast"):
            result = q[k, label]
            require(result["wall"] > 0 and result["rankEligible"] is False, "from another archive")
            frames = result["frames"]
            sums = [sum(row[i] for row in frames) for i in (2, 3, 4, 5, 6, 10)]
            require(sums == result["sizes"] and sums[0] == qty, "dropped frames")
            start = 0
            for day, at, rows, b, g, d, f, h, c, t, z in frames:
                require(
                    day == k
                    and at == start
                    and 0 < rows <= qty
                    and 0 < b <= 8 << 20
                    and 0 < g
                    and 0 < d <= b + 1
                    and HEADER.size < f <= d + HEADER.size
                    and c == int(f < d + HEADER.size)
                    and 0 < t
                    and rows * HEADER.size < z
                    and len(h) == 64
                    and len(bytes.fromhex(h)) == 32,
                    "invalid frame",
                )
                start += rows
            summary[label] = sums
        require(summary["direct"][1] == summary["fast"][1], "changed length")
        physical[k] = {
            "positions": n,
            "samples": qty,
            "bytes": summary,
            "GiB": {
                label: round(n * max(v[i] for v in summary.values()) / qty / (1 << 30), 6)
                for i, label in enumerate(("raw", "gzip", "regular", "grouped", "alone"), 1)
            },
        }
    others = list(
        csv.DictReader(
            (PREV.parent / "exact-20261228" / "size.csv")
            .read_text(encoding="utf-8-sig")
            .splitlines()
        )
    )
    new = read(PREV / "columns.json")
    require(
        len(others) == 15
        and {r["case"] for r in others}.isdisjoint(physical)
        and new["sizes"][1]["level"] == 9
        and new["lines"] == 16,
        "storage baseline changed",
    )
    before = sum(
        (
            int(r["n"]) * new["sizes"][1]["stored"] / new["lines"] / (1 << 30)
            if r["case"] == "3A"
            else float(r["compact"])
        )
        for r in others
    )
    total = sum(r["assigned"] * (r["profiles"] + r["routes"]) for r in bank.values())
    unseen = (
        total - sum(int(r["n"]) for r in others) - sum(r["positions"] for r in physical.values())
    )
    require(total == 248039792 and unseen == 150214064, "another roster")
    combined = {
        m: round(
            before
            + sum(
                r["GiB"][
                    "alone" if k == "2E" and m == "mixed" else "grouped" if m == "mixed" else m
                ]
                for k, r in physical.items()
            ),
            6,
        )
        for m in ("grouped", "alone", "mixed")
    }
    return {
        "trials": physical,
        "previous": round(before, 6),
        "remaining": unseen,
        "sums": combined,
        "rankEligible": False,
    }


def forecasts(timing, inputs):
    points = budget.menu()
    table = budget.budget_table(budget.PUBLIC)
    decks = budget.decks()
    price = read(PREV / "summary.json")["rates"]["wait"]
    result = {}
    for mode in ("busy", "wave"):
        by = {
            k: mean(d[v["level"]] for d in decks.values()) * v["assigned"] / 60
            for k, v in points.items()
            if v["level"] >= 3
        }
        previous = budget.single(points, table, set(by) - {"3A"}, 0, mode)
        base = (
            mean(budget.duration(previous, deck) * 60 for deck in decks.values())
            + by["3A"] / price[mode]
        )
        t0 = sum(by[k] / table["rates"]["2D", "linux16", mode] for k in timing)
        t1 = sum(by[k] / timing[k]["original"][mode] for k in timing)
        t2 = sum(by[k] / timing[k]["candidate"][mode] for k in timing)
        plus = sum(
            max(
                0,
                by[k] / timing[k]["candidate"][mode]
                - by[k] / table["rates"]["2D", "linux16", mode],
            )
            for k in timing
        )
        proxy = sum(
            by[k] / table["rates"]["2D", "linux16", mode]
            for k in by
            if points[k]["anchor"] == "proxy" and k not in timing
        )
        require(abs(sum(r[mode + "Conditional"] or 0 for r in inputs) - t2) < 0.001, "bad cost")
        result[mode] = {
            k: round(v, 5)
            for k, v in {
                "base": base,
                "old9": t0,
                "original9": t1,
                "fast9": t2,
                "unknown25": proxy,
                "conditional": base - t0 + t2,
                "slowerOnly": base + plus,
            }.items()
        }
    return result


def independent(data, space):
    import doors
    from tape import HEADER
    from vault import sha

    pairs = doors.target()
    times = []
    table = defaultdict(list)
    edition = doors.ref.PROGRAMS["shields"][1]
    sources = set()
    for (doc, blocks), rev in zip(data, (False, True), strict=True):
        cases = list(reversed(pairs)) if rev else pairs
        require(
            doc["day"] == "2E"
            and doc["reverse"] is rev
            and doc["rows"] == len(doc["jobs"]) == 256
            and doc["series"] is True
            and doc["rankEligible"] is False
            and doc["perJob"] == 1
            and len(blocks) == 4,
            "wrong late intervention",
        )
        for row, (q, v) in zip(doc["jobs"], cases, strict=True):
            old, code, t, stamps = row
            require(
                old == edition and code != edition and stamps == [[digest(q), digest(v)]] and t > 0,
                "other deployment",
            )
            sources.add(code)
        times.append((256, doc["wall"], [r[2] for r in doc["jobs"]]))
        for number, block in enumerate(blocks):
            name, at, n, raw, gzip, plain, packed, proof, moved, seconds, single = block
            part = cases[number * 64 : number * 64 + 64]
            labels = {(q["level"], q["lane"]) for q, v in part}
            payload = b"\n".join(encode(v) for q, v in part)
            require(
                len(labels) == 1
                and name == "2E"
                and n == 64
                and at == number * 64
                and 0 < len(payload) == raw <= 8 << 20
                and proof == sha(payload)
                and seconds > 0
                and 0 < gzip
                and 0 < plain <= raw + 1
                and HEADER.size < packed <= plain + HEADER.size
                and moved == int(packed < plain + HEADER.size)
                and single > 64 * HEADER.size,
                "different level or lost trace",
            )
            table["/".join(map(str, labels.pop()))].append([packed, single])
    require(len(sources) == 1 and len(table) == 4, "changed dungeon")
    prices = {}
    for key, rec in sorted(table.items()):
        require(len(rec) == 2 and rec[0][1] == rec[1][1], "ordering changed a standalone block")
        prices[key] = {"grouped": max(v[0] for v in rec) / 64, "alone": rec[0][1] / 64}
    # Keep the latest late-game condition and the independent earlier panel separate.
    base = space["trials"]["2E"]
    nine = max(v["grouped"] for k, v in prices.items() if k.startswith("9/"))
    alt = space["sums"]["mixed"] - base["GiB"]["alone"] + base["positions"] * nine / 2**30
    return {
        "groups": prices,
        "seeds": 64,
        "version": edition,
        "wall": stats(times),
        "scenario": round(alt, 6),
        "rankEligible": False,
    }


def pooled(catalog, earlier, suites, timing):
    import pooling

    require(set(suites) == set(pooling.WIDTHS), "partial pool")
    for k, width in pooling.WIDTHS.items():
        prior = {"2E": earlier["ledgerTry"], "2A": earlier["readStage"], "4A": catalog["4A"][1]}[k]
        versions = {old: changed for old, changed, t, signatures in prior["jobs"]}
        timings = []
        for item, rev in zip(suites[k], [False, True], strict=True):
            baseline = catalog[k][int(rev)]
            before = [
                (u, versions[u], sig)
                for u, v, t, signatures in baseline["jobs"]
                for sig in signatures
            ]
            after = [(u, v, sig) for u, v, t, signatures in item["jobs"] for sig in signatures]
            require(
                item["day"] == k
                and item["reverse"] is rev
                and item["perJob"] == width
                and item["series"] is (k == "2E")
                and item["rankEligible"] is False
                and item["rows"] == FAMILIES[k]
                and len(item["jobs"]) * width == FAMILIES[k]
                and all(len(g[-1]) == width for g in item["jobs"])
                and before == after,
                "pooled history contamination",
            )
            timings.append((item["rows"], item["wall"], [r[2] for r in item["jobs"]]))
        base = timing[k]["candidate"]
        value = stats(timings)
        # A timing trial, not a runtime branch: keep the previous scheduler if
        # either tested ordering is slower, or when occupancy regresses.
        prefer = max(value["runs"]) < min(base["runs"]) and value["busy"] > base["busy"]
        timing[k].update(
            {"fewerProcesses": value, "individual": base, "width": width, "usePool": prefer}
        )
        if prefer:
            timing[k]["candidate"] = value


def compute(data):
    trials = {k: programs(k, v) for k, v in data["scripts"].items()}
    require(sorted(trials) == sorted(field.PINS), "lost program")
    trials.update({k: recorded(k, data["prior"][k]) for k in FAMILIES})
    trials["4C"] = column(data["bridge"])
    trials["3B"] = cavern(data["cave"])
    additional(data["prior"], data["extra"], trials)
    pooled(data["prior"], data["extra"], data["pooled"], trials)
    desk = schedule(trials)
    require(
        data["walking"]
        == {
            "cases": 2052,
            "counts": {"noPath": 592, "recover": 484, "path": 944, "noRecovery": 32},
            "result": "2bdcdcce9ff7a19805de39b9605162696ee2683b9d075608d0bfff3bdb94ea30",
            "rankEligible": False,
        },
        "changed routes",
    )
    space = capacity(data["stock"], budget.menu())
    return {
        "slots": len(desk),
        "walking": data["walking"],
        "space": space,
        "independent": independent(data["doors"], space),
        "minutes": forecasts(trials, desk),
        "new": len(trials),
        "timing": trials,
        "rankEligible": False,
    }, csv_bytes(desk)


PANEL_PINS = {
    "4A": "a4c4e544801feea0f93b3360fa35a2bbfb82714b6f82b58f3ee54a7c7dddf5e2",
    "2A": "26c586f0945b573de0346568378f09dc120cee65e41bc8dd7e2b8f54c9c83a66",
    "2E": "8c7d8372ef4c97d7ac6546e0fb031578a3a6ac803e0d4d2e2d0fb51def60748d",
}


def load_run(root):
    dataset = {}
    dataset["prior"] = {
        k: [
            read(root / k / ("fast" if change else "direct") / "receipt.json")
            for change in (False, True)
        ]
        for k in FAMILIES
    }
    dataset["bridge"] = [
        read(root / p)
        for p in ("old/result.json", "shared/result.json", "clock/clock.json", "offers/timing.json")
    ]
    dataset["scripts"] = {
        k: read(root / "field" / k / "complete.json")["trials"] for k in field.PINS
    }
    dataset["cave"] = {
        k: [
            read(root / "whole" / k / str(i) / "batch.json")
            for i in range(5 if k == "after" else 3)
        ]
        for k in ("after", "legacy", "light", "cover")
    }
    dataset["extra"] = {k: read(root / k / "receipt.json") for k in ADD}
    dataset["stock"] = read(root / "stock" / "tape.json")
    dataset["doors"] = [
        [read(root / "doors" / d / f) for f in ("receipt.json", "blocks.json")]
        for d in ("priorOrder", "otherOrder")
    ]
    dataset["pooled"] = {
        k: [read(root / "pooled" / k / str(i) / "receipt.json") for i in (0, 1)] for k in FAMILIES
    }
    dataset["walking"] = read(root / "paths.json")
    return dataset


def code():
    return {
        p.name: checksum(p)
        for p in sorted(HERE.glob("*"))
        if p.suffix in (".inc", ".tsv", ".mjs", ".py", ".cpp") and p.name != "checks.py"
    }


def store(context, dst):
    require(
        not dst.exists() and not dst.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    model, table = compute(context)
    dst.mkdir(parents=True)
    (dst / "performance.json").write_bytes(encode(model))
    (dst / "scope.csv").write_bytes(table)
    for name, observations in context.items():
        (dst / (name + ".json.xz")).write_bytes(lzma.compress(encode(observations), preset=4))
    items = {p.name: checksum(p) for p in dst.iterdir()}
    (dst / "index.json").write_bytes(
        encode({"files": items, "scripts": code(), "rankEligible": False})
    )
    verify(dst)


def load_saved(folder):
    manifest = read(folder / "index.json")
    require(
        manifest["rankEligible"] is False
        and code() == manifest["scripts"]
        and set(manifest["files"])
        == {
            "performance.json",
            "scope.csv",
            "bridge.json.xz",
            "prior.json.xz",
            "scripts.json.xz",
            "cave.json.xz",
            "extra.json.xz",
            "stock.json.xz",
            "doors.json.xz",
            "pooled.json.xz",
            "walking.json.xz",
        },
        "new code or missing evidence",
    )
    for file, h in manifest["files"].items():
        require(checksum(folder / file) == h, "drift in " + file)
    return {
        k: json.loads(lzma.decompress((folder / (k + ".json.xz")).read_bytes()))
        for k in (
            "prior",
            "bridge",
            "scripts",
            "cave",
            "extra",
            "stock",
            "doors",
            "pooled",
            "walking",
        )
    }


def verify(folder):
    current = load_saved(folder)
    model, table = compute(current)
    require(
        read(folder / "performance.json") == model and (folder / "scope.csv").read_bytes() == table,
        "changed report",
    )
    print(model["slots"], model["new"], digest(model))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        store(load_run(Path(sys.argv[1])), Path(sys.argv[2]))
    elif len(sys.argv) == 1:
        verify(PUBLIC)
    else:
        verify(Path(sys.argv[1]))
