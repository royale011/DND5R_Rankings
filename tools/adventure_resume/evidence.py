"""Publish only receipts and counters. Frames, controller inputs and worker scratch stay off Git."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

import bank
import branch
import breadth
import ledger
import play
import review
import roads
import survey
import trials

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = branch.HERE
PUBLIC = ROOT / "docs/work-notes/rejoin-20261228"
W = bank.IDS["doors"]
B = bank.IDS["2E"]
SMALL = [
    level + lane + block + i
    for level in (244, 372)
    for lane in (0, 64)
    for block in (0, 32)
    for i in (0, 1, 11, 23)
]
CASES = {
    "fromStart": (W, False, trials.MODES),
    "set1": (W, True, trials.MODES),
    "allBeds": (B, False, trials.MODES[::-1]),
    "bedSet": (B, True, trials.MODES[::-1]),
    "paid0": (W, True, ("fixed", "team")),
    "paid1": (W[::-1], True, ("team", "fixed")),
    "ordersOnly": (W, True, ("parent", "orders")),
    "solou": (W, False, ("team",)),
    "solob": (B, False, ("team",)),
}
DISK = {
    "frozen": (bank.ALL, "parent", True),
    "strict": (bank.ALL[::-1], "fixed", True),
    "thawu": (W, "team", False),
    "thawb": (B, "team", False),
}
GROUPS = {
    "runHot": (W, 4, True),
    "runBack": (W[::-1], 4, True),
    "runPlain": (W[::-1], 4, True),
    "runCold": (W, 4, False),
    "runCabin": (B[::-1], 3, True),
    "hot16": (W, 16, True),
    "wide16": (W[::-1], 16, True),
    "cold16": (W[::-1], 16, False),
    "hot8": (W[::-1], 8, True),
    "wide8": (W, 8, True),
    "wideCold": (W, 8, False),
}
CLIENTS = ("d1", "d2", "d3")
PATH = ("direct", "forward", "reverse", "other")
NAMES = (
    "decisions",
    "movement",
    "delay",
    "portable",
    "grouped",
    "orders",
    "limits",
    "revisit",
    "sizes",
    "clients",
    "fresh",
    "six",
)


def truth():
    return review.index(review.load(review.DEST))


def care(work):
    limits = play.read(work / "limits.json")
    details = []
    for m, control in [("fixed", "parent"), ("team", "orders")]:
        for i in limits["extra"]["doors/" + m]:
            data = play.data(work / "set1" / str(i) / (m + ".gz"))
            baseline = play.data(work / "set1" / str(i) / (control + ".gz"))
            c = data["journal"]["paid"][0]

            def treatment(z, c=c):
                (row,) = [
                    v
                    for v in z["record"]["care"]
                    if v.get("target") == c["patient"] and v.get("at") == c["at"]
                ]
                return row

            a, b = treatment(data), treatment(baseline)
            require(
                a == b
                and a["after"]["hp"] == a["after"]["maxHp"] == c["after"]
                and a["healed"] == c["received"]
                and a["actor"] == "cleric",
                "not capped",
            )
            details.append([i, m, c["after"], c["self"], digest(a)])
    return limits | {"matchedCare": details}


def book(work):
    def jobs(names):
        return {k: play.read(work / k / "index.json") for k in names}

    observed = []
    for i, t, h, g, probes in play.read(work / "observe/raw/result.json")["items"]:
        observed.append(
            [i, h, g, [survey.differences(p) for p in zip(probes["a"], probes["b"], strict=True)]]
        )
    folder = work / "blocks"
    sizes = {
        "cost": play.read(work / "storage.json"),
        "index": play.read(folder / "directory.json"),
        "header": (folder / "manifest.json").stat().st_size,
        "listing": (folder / "directory.json").stat().st_size,
        "decoded": checksum(work / "round-trip" / "frames.bin"),
        "source": checksum(work / "round-trip" / "manifest.json"),
        "packed": checksum(folder / "blocks.bin"),
    }
    require(
        sizes["decoded"] == checksum(work / "raw-bank" / "frames.bin")
        and sizes["source"] == checksum(work / "raw-bank" / "manifest.json"),
        "storage proof",
    )
    return {
        "decisions": jobs(CASES),
        "six": breadth.collect(work),
        "movement": {k: play.read(work / ("motion-" + k) / "result.json") for k in PATH},
        "delay": {k: play.read(work / "delay" / k / "result.json") for k in PATH[:3]},
        "revisit": {"probes": observed, "scope": play.read(work / "delay/scope.json")},
        "portable": jobs(DISK),
        "grouped": jobs(GROUPS),
        "orders": [play.read(work / "roadsFinal" / str(i) / "receipt.json") for i in range(4)],
        "limits": care(work),
        "sizes": sizes,
        "fresh": {
            n: [
                play.read(work / ("fresh" + n[-1]) / "timing.json"),
                play.read(work / ("fresh" + n[-1]) / "output/index.json"),
            ]
            for n in CLIENTS
        },
        "clients": {
            n: [play.read(work / n / "timing.json"), play.read(work / n / "output/index.json")]
            for n in CLIENTS
        },
    }


def positions(rec, ids):
    require(
        rec["rankEligible"] is False
        and not rec.get("bad", [])
        and rec.get("workers", 16) == 16
        and rec.get("wall", rec.get("seconds", 0)) > 0,
        "invalid timing",
    )
    require(
        [r[0] for r in rec["items"]] == ids and all(r[1] > 0 for r in rec["items"]),
        "missing, reordered or duplicate position",
    )


def expected(by, i, mode):
    h, j, *_ = by[i, mode, 0]
    return [h, digest(j)]


def check_decisions(data, by):
    cuts = {}
    for name, (ids, resume, modes) in CASES.items():
        rec = data["decisions"][name]
        positions(rec, ids)
        require(rec["resume"] == resume and tuple(rec["modes"]) == modes, "different intervention")
        for i, t, row, sign in rec["items"]:
            require(
                sign == [[m, *expected(by, i, m)] for m in modes]
                and [p[0] for p in row["rates"]] == list(modes),
                "different replay or receipt",
            )
            edge = row.get("cut")
            if not resume:
                require(edge is None, "reused reference")
                continue
            journal = by[i, modes[0], 0][1]
            single = name in ("ordersOnly", "paid0", "paid1")
            start = journal["first"].get(modes[-1]) if single else 0
            if start is None:
                require(
                    edge is None
                    and row["rates"][-1] == [modes[-1], 0, 0]
                    and sign[0][1] == sign[1][1],
                    "silent override",
                )
                continue
            event = journal["tests"][start]
            require(
                edge
                and edge["offset"] == start
                and event[1] == edge["at"]
                and edge["steps"] >= 0
                and min(edge["before"], edge["nodes"], edge["calls"]) > 0,
                "invalid checkpoint",
            )
            if single:
                a, b = modes
                require(
                    event[0] == "reserve-second"
                    and all(c[3][a] == c[3][b] for c in journal["tests"][:start])
                    and event[3][a] != event[3][b],
                    "skipped a change",
                )
                if a in ("team", "fixed"):
                    require(
                        journal["paid"][:start] == by[i, b, 0][1]["paid"][:start]
                        and len(journal["paid"]) >= start,
                        "incorrect already paid effects",
                    )
            else:
                cuts[i] = edge
    return cuts


def trace_decisions(data, by, rows):
    result = []
    for i, t, r, sign in data["decisions"]["ordersOnly"]["items"]:
        req = rows[i]["request"]
        events = by[i, "parent", 0][1]["tests"]
        c = r.get("cut")
        result.append(
            {
                "id": i,
                "seed": req["seed"],
                "level": req["level"],
                "lane": req["lane"],
                "healing": events[0][1],
                "decision": c["at"] if c else "",
                "retained": c["before"] if c else "",
                "stage": ("later" if c["offset"] else "first") if c else "unchanged",
            }
        )
    require(
        Counter(r["stage"] for r in result) == {"first": 164, "later": 20, "unchanged": 72},
        "shifted fork",
    )
    return result


def check_paths(data):
    runs = {}
    for k, ids, modes in [("movement", W, PATH), ("delay", SMALL, PATH[:3])]:
        current = data[k]
        pairs = {}
        witness = {}
        require(set(current) == set(modes), "missing control")
        for m in modes:
            rec = current[m]
            positions(rec, ids[::-1] if k == "movement" and m in ("other", "reverse") else ids)
            require(
                rec["mode"] == m and rec["version"] == current["direct"]["version"],
                "different path",
            )
            for i, t, h, g, p in rec["items"]:
                require(
                    h != g and len(h) == len(g) == 64 and pairs.setdefault(i, [h, g]) == [h, g],
                    "lost individual receipt",
                )
                if m in ("direct", "other"):
                    require(p is None, "coalesced reference")
                    continue
                join = k == "movement"
                require(
                    p["same"] is join
                    and (p["a"] == p["b"]) is join
                    and p["distinct"]
                    and p["old"] != p["current"]
                    and min(p["n"], p["m"]) > 0,
                    "unproved convergence",
                )
                a = [p["a"], p["old"], p["n"]]
                b = [p["b"], p["current"], p["m"]]
                if m == "forward":
                    witness[i] = [a, b]
                else:
                    require(witness[i] == [b, a], "order-sensitive resumption")
        runs[k] = pairs
    scope = data["revisit"]["scope"]
    require(
        [i for i, a, b in scope] == SMALL
        and all(a == b for i, a, b in scope)
        and sum(int(a[3]) for i, a, b in scope) == 28,
        "changed terminal comparison",
    )
    observations = data["revisit"]["probes"]
    require([item[0] for item in observations] == SMALL, "incomplete revisit")
    for i, h, g, conditions in observations:
        require(
            h == runs["movement"][i][0] and [h, g] == runs["delay"][i], "observation changed action"
        )
        require(
            [t[0] for t in conditions] == ["barracks", "after fight", "court", "end"],
            "different check points",
        )
        for n, a, b, delta, fields, match in conditions:
            changes = dict(fields)
            first = n == "barracks"
            require(
                a == b
                and delta == 12
                and ("party-turns" in changes) == first
                and (7 in changes["session"]) == first
                and 13 in changes["session"]
                and 2 in changes["information"],
                "mistaken synchronization",
            )
            require(
                not match["memory"] and match["timed"] and match["pending"] and match["dedup"],
                "expired fact or schedule changed",
            )


def check_frames(data, cuts, by):
    base = data["portable"]["frozen"]
    total = bank.check(base, by)
    for k, (ids, mode, strict) in DISK.items():
        rec = data["portable"][k]
        positions(rec, ids)
        require(
            rec["mode"] == mode and rec["verify"] == strict and rec["setup"] == base["setup"],
            "wrong frame regime",
        )
        for i, t, item in rec["items"]:
            c = cuts[i]
            require(
                item["mode"] == mode
                and item["returned"] == expected(by, i, mode)
                and item["io"] > 0
                and item["cut"] == c["calls"]
                and all(item[f] == c[f] for f in ("offset", "at", "steps", "before")),
                "wrong branch, time or resource",
            )
    sizes = data["sizes"]
    directory = sizes["index"]
    cost = sizes["cost"]
    ordered = {key: directory[key] for key in ("v", "source", "data")}
    ordered["book"] = [
        {k: item[k] for k in ("ids", "lengths", "size", "address")} for item in directory["book"]
    ]
    serialized = json.dumps(ordered, separators=(",", ":")).encode()
    import hashlib

    require(
        cost["pin"] == hashlib.sha256(serialized).hexdigest()
        and len(serialized) == sizes["listing"]
        and sizes["source"] == directory["source"]
        and sizes["packed"] == directory["data"],
        "unbound directory",
    )
    meta = {
        "v": 1,
        "setup": branch.CACHE,
        "readers": bank.readers(),
        "bytes": total,
        "data": sizes["decoded"],
        "index": base,
        "rankEligible": False,
    }
    require(
        digest(meta) == sizes["source"] and len(encode(meta)) == sizes["header"],
        "frame/version mismatch",
    )
    books = directory["book"]
    require(
        sorted(i for b in books for i in b["ids"]) == sorted(bank.ALL)
        and all(
            0 < len(b["ids"]) == len(b["lengths"]) <= 8
            and 0 < sum(b["lengths"]) <= bank.LIMIT
            and b["size"] > 0
            for b in books
        ),
        "invalid storage units",
    )
    require(
        sum(b["size"] for b in books) == cost["bytes"] < total
        and cost["pack"] > 0
        and cost["read"] > 0,
        "storage result",
    )
    return cost["bytes"] + sizes["header"] + sizes["listing"]


def batch_match(r, ids, w, arch, fast, by):
    positions(r, ids)
    require(
        r["mode"] == "team" and r["width"] == w and r["frames"] == arch and r["fast"] == fast,
        "different scheduling rule",
    )
    for i, t, h, j in r["items"]:
        require([h, j] == expected(by, i, "team"), "lost payment or stale result")


def check_batches(data, by):
    for k, (ids, w, arch) in GROUPS.items():
        batch_match(data["grouped"][k], ids, w, arch, k != "runPlain", by)
    for n in CLIENTS:
        info, r = data["clients"][n]
        day = "2E" if n == "d3" else "doors"
        ids = [i for b in data["sizes"]["index"]["book"] for i in b["ids"] if i in bank.IDS[day]]
        if n == "d2":
            ids.reverse()
        require(
            digest(r) == info["index"]
            and info["day"] == day
            and info["pin"] == data["sizes"]["cost"]["pin"]
            and info["reverse"] == (n == "d2")
            and info["total"] >= info["prepared"] + r["wall"],
            "client not timed end-to-end",
        )
        batch_match(r, ids, 1 if n == "d3" else 8, True, True, by)
        timing, reference = data["fresh"][n]
        require(
            digest(reference) == timing["index"]
            and timing["day"] == day
            and timing["reverse"] == info["reverse"]
            and timing["total"] >= timing["prepared"] + reference["wall"]
            and not timing["rankEligible"]
            and not info["rankEligible"],
            "different control cost",
        )
        batch_match(reference, ids, 1 if n == "d3" else 8, False, True, by)


def check_rest(data, by, rows):
    fresh = {}
    for run, rec in enumerate(data["orders"]):
        fold = run in (1, 2)
        require(
            not rec["rankEligible"]
            and rec["fold"] == fold
            and rec["reverse"] == (run >= 2)
            and rec["wall"] > 0
            and rec["cpu"] > 0,
            "wrong road trial",
        )
        require(
            rec["returns"]
            == [[i, *expected(by, i, "team")] for i, r in rows.items() if r["day"] == "3A"],
            "lost assignment, payment, or original task",
        )
        ids = sorted(i for group in rec["pools"] for i in group)
        require(
            len(ids) == len(set(ids)) == 14
            and len(rec["pools"]) == (7 if fold else 14)
            and ids == fresh.setdefault("ids", ids),
            "wrong number of fresh positions",
        )
        for group in rec["pools"]:
            require(len(group) == 1 + fold, "wrong regrouping")
            if fold:
                i, k = group
                require(roads.paired(rows[i], rows[k]), "roster or conditions differ")
                a, b = [by[x, "team", 0][1]["tests"][0] for x in group]
                require(
                    a[:3] == b[:3]
                    and a[:2] == ["cover-two-roads", 3630]
                    and a[2]["knows"]
                    and a[3]["team"] == b[3]["team"] == "posts",
                    "not the same public order",
                )
    limits = data["limits"]
    require(
        not limits["rankEligible"]
        and [(z[0], z[1], z[4]) for z in limits["town"]]
        == [(144, "parent", 30), (144, "orders", 30), (188, "parent", None)],
        "unknown healing case",
    )
    for i, parent, other, bill, at, pair in limits["town"]:
        j = by[i, other, 0][1]
        require(
            bill == j["paid"][:1] and bill[0]["received"] == 4 and not bill[0]["self"],
            "extra recovery",
        )
        if pair is not None:
            require(pair == expected(by, i, other) and at is None, "wrong patient or caster")
        else:
            require(at == j["paid"][1]["at"], "changed later timing")
    matched = []
    for mode in ("fixed", "team"):
        expected_ids = []
        for i in W:
            c = by[i, mode, 0][1]["paid"][0]
            if c["received"] <= c["rolled"]:
                require(
                    c["patient"] == "kelson" and c["self"] > 0 and c["now"] == c["own"] + c["self"],
                    "forgot caster",
                )
                matched.append([i, mode, c["after"], c["self"]])
                expected_ids.append(i)
        require(
            len(expected_ids) == 76
            and expected_ids == limits["extra"]["doors/" + mode]
            and not limits["extra"]["2E/" + mode],
            "wrong control group",
        )
    require([r[:4] for r in limits["matchedCare"]] == matched, "wrong actual healed amount")


def policy_comparison(by, rows):
    totals = []
    for day in ("2E", "doors", "2A", "3A"):
        indices = [
            i for i, r in rows.items() if r["day"] == day and not r["request"].get("control")
        ]

        def can(i, source, target):
            h, j, *_ = by[i, source, 0]
            if target in j["first"]:
                return False
            h2, j2, *_ = by[i, target, 0]
            require(h == h2 and j | {"mode": target} == j2, "equivalent label, different payments")
            return True

        basic = {i for i in indices if can(i, "parent", "orders")}
        life = {i for i in indices if can(i, "team", "fixed")}
        paid = [i for i in sorted(life) if by[i, "team", 0][1]["paid"]]
        totals.append(
            {
                "day": day,
                "n": len(indices),
                "ordinary": len(basic),
                "subclass": len(life),
                "afterUse": len(paid),
                "lost": sorted(basic - life),
                "gained": sorted(life - basic),
            }
        )
    require(
        totals[1]["lost"] == [393, 411, 457, 475] and not totals[1]["gained"],
        "different early evidence",
    )
    return totals


def reports(data):
    require(set(data) == set(NAMES), "scope changed")
    rows, by = truth()
    cuts = check_decisions(data, by)
    decision = trace_decisions(data, by, rows)
    check_paths(data)
    size = check_frames(data, cuts, by)
    check_batches(data, by)
    check_rest(data, by, rows)
    cases = data["decisions"]
    summary = {
        "rankEligible": False,
        "positions": len(cuts),
        "six": breadth.check(data["six"], rows, by),
        "reused": policy_comparison(by, rows),
        "segments": {n: r["wall"] for n, r in cases.items()},
        "routes": {n: r["seconds"] for n, r in data["movement"].items()},
        "checks": {n: r["wall"] for n, r in data["portable"].items()},
        "storage": size,
        "raw": sum(z["packet"]["raw"] for i, t, z in data["portable"]["frozen"]["items"]),
        "separate": sum(z["packet"]["stored"] for i, t, z in data["portable"]["frozen"]["items"]),
        "doorsBytes": sum(z["size"] for z in data["sizes"]["index"]["book"] if z["ids"][0] in W),
        "doorsSeparate": sum(
            z["packet"]["stored"] for i, t, z in data["portable"]["frozen"]["items"] if i in W
        ),
        "batch": {n: r["wall"] for n, r in data["grouped"].items()},
        "request": {n: [v["total"], r["wall"]] for n, (v, r) in data["clients"].items()},
        "fresh": {n: [v["total"], r["wall"]] for n, (v, r) in data["fresh"].items()},
        "roads": [[v["wall"], v["cpu"], len(v["pools"])] for v in data["orders"]],
        "limit": 76,
        "pin": data["sizes"]["cost"]["pin"],
    }
    for name in ("paid0", "paid1"):
        require(
            Counter(r[2].get("cut", {}).get("offset") for r in cases[name]["items"])
            == {0: 164, 1: 22, 2: 2, None: 68},
            "shifted after healing",
        )
    for row in decision:
        row["life"] = next(
            r[2].get("cut", {}).get("at", "") for r in cases["paid0"]["items"] if r[0] == row["id"]
        )
    return summary, decision


def outputs(data):
    summary, decision = reports(data)
    return {
        "summary.json": encode(summary),
        "forks.csv": review.csv_bytes(decision),
        "families.csv": review.csv_bytes(summary["six"]["inputs"]),
        "cost.html": (HERE / "panel.html.in")
        .read_bytes()
        .replace(b"__DATA__", encode(summary).replace(b"<", b"\\u003c"))
        .replace(b"__ROWS__", encode(decision).replace(b"<", b"\\u003c")),
    }


def code():
    return {
        p.name: checksum(p)
        for p in sorted(HERE.iterdir())
        if p.suffix in {".py", ".inc", ".mjs", ".in"} and p.name != "checks.py"
    }


def manifest(folder):
    return {
        "baseline": checksum(review.DEST / "index.json"),
        "tools": code(),
        "files": {
            k: checksum(folder / k)
            for k in ("summary.json", "forks.csv", "families.csv", "cost.html", "trials.json.xz")
        },
        "rankEligible": False,
    }


def pack(work, folder):
    ledger.check_space(folder, 1 << 25)
    data = book(work)
    generated = outputs(data)
    folder.mkdir()
    for name, content in generated.items():
        (folder / name).write_bytes(content)
    (folder / "trials.json.xz").write_bytes(lzma.compress(encode(data), preset=4))
    (folder / "index.json").write_bytes(encode(manifest(folder)))
    verify(folder)


def verify(folder):
    require(
        play.read(folder / "index.json") == manifest(folder), "code, sample or package mismatch"
    )
    data = json.loads(lzma.decompress((folder / "trials.json.xz").read_bytes()))
    for filename, content in outputs(data).items():
        require(content == (folder / filename).read_bytes(), "changed derived summary")
    print("verified", len(W), len(B), checksum(folder / "summary.json"))
    return data


if __name__ == "__main__":
    if len(sys.argv) == 3:
        pack(*map(Path, sys.argv[1:]))
    else:
        verify(Path(sys.argv[1]) if len(sys.argv) == 2 else PUBLIC)
