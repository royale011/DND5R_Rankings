"""Reconcile the revised payment evidence with an immutable pre-fix history."""

from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction as F
import json, lzma, gzip, sys
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from stage_opening import SUB
from gate_pool import key, accepted
from gate_report import per_trial
from door_audit import all_rows
from cast_ledger import BOOK_SHA
from pair_plan import INPUT, RUNNER, PRIOR
from field_report import guarded
from twins import archive
from totals import load


def packet(path, s):
    data = json.loads(gzip.decompress((path / f"{s['seq']}.gz").read_bytes()))
    require(
        s["proof"] == data["proof"] == digest([g["outputs"] for g in data["rows"]]),
        "wrong packet",
    )
    return data["rows"]


def pairs(root, label):
    path = root / (label + "-data")
    report = load(path / "done.json")
    require(
        not report["rankEligible"] and report["headers"] == load(path / "plan.json"),
        "setup",
    )
    hashes = []
    seen = set()
    for s in report["packets"]:
        groups = packet(path, s)
        for item in groups:
            x, y = item["outputs"]
            a, b = (x[0], y[0])
            require(
                a["role"] == b["role"] == report["subject"]
                and a["seed"] == b["seed"]
                and a["ruler"] == b["ruler"]
                and a["index"] == b["index"]
                and a["hero"] == b["hero"]
                and F(a["weight"]) + F(b["weight"]) == 1,
                "changed pair",
            )
            require(
                key(a) not in seen and key(b) not in seen and key(a) != key(b),
                "duplicate identity",
            )
            seen.update((key(a), key(b)))
            per_trial(a["index"], a["role"], a["ruler"], [x[:2], y[:2]])
            hashes.append([a, b, s["admitted"] == s["count"]])
            yield from (x, y)
    require(digest(hashes) == report["headers"][2], "out of sequence")


def performance(root, label):
    r = load(root / (label + "-data") / "done.json")
    ledger = Counter()
    claims = Counter()
    counts = Counter()
    for row in r["packets"]:
        ledger.update(row["diagnostic"])
        claims.update(row["failed"])
        for k in ("count", "admitted", "common", "retry", "declined", "worker"):
            counts[k] += row[k]
    return dict(
        clock=guarded(root, label),
        instrumentation=dict(ledger),
        source=r["headers"],
        pool=dict(counts),
        failures=dict(claims),
        first=r["first"],
        internal=r["clock"],
        peakChild=r["peakChild"],
        peakMain=r["peakMain"],
        mode=r["mode"],
        direction=r["direction"],
        role=r["subject"],
        packets=[(b["seq"], b["count"], b["proof"]) for b in r["packets"]],
    )


def compare(root, out, individual, pooled, title):
    left, right = (performance(root, label) for label in (individual, pooled))
    require(
        left["source"] == right["source"]
        and left["mode"] == "independent"
        and right["mode"] == "share",
        "paired cost",
    )
    count = 0
    hashes = []
    for a, b in zip(pairs(root, individual), pairs(root, pooled), strict=True):
        # Check the actual complete route and each individual's own funding
        # and dice tape. Comparing just the objective flags is not sufficient.
        require(encode(a) == encode(b), "unusable reuse; repeat independently")
        count += 1
        hashes.append(digest(a))
    summary = dict(
        independent=left,
        shared=right,
        count=count,
        exact=digest(hashes),
        rankEligible=False,
    )
    for k in ("wall", "active"):
        summary[k + "Saved"] = left["clock"][k] - right["clock"][k]
    (out / (title + ".json")).write_bytes(encode(summary))
    print(
        title,
        count,
        right["pool"],
        left["clock"]["wall"] / 1e9,
        right["clock"]["wall"] / 1e9,
    )


def all_seats(root, out, labels):
    old = archive()
    requests = load(root / "v2/all.json")
    require(digest(requests) == INPUT, "unrecognized queue")
    issued = {key(q): q for q in requests}
    require(len(issued) == 12584 and old.keys() == issued.keys(), "schedule")
    roles = defaultdict(Counter)
    facts = []

    def record(q, r):
        seat = key(q)
        require(q == issued.pop(seat), "new request")
        accepted(q, r)
        h = digest({k: v for k, v in r.items() if k != "casting"})
        require(old[seat] == h, "earlier payment history or outcome changed")
        totals = roles[q["role"]]
        focus = q["hero"]
        actor = "seat" + str(focus)
        bill = r["casting"]
        cast = sources = 0
        releasable = Counter()
        for (
            step,
            who,
            target,
            spell,
            route,
            rank,
            code,
            before,
            after,
            used,
            ok,
        ) in bill["entries"]:
            if not ok:
                continue
            totals["all_" + route] += 1
            if who == actor:
                totals["actor_" + spell] += 1
                if route == "slot":
                    cast += 1
                    releasable[rank] += 1
                    if spell == "Healing Word":
                        sources += 1
        charges = [
            a - b
            for a, b in zip(r["starts"][focus][4], r["final"][focus][4], strict=True)
        ]
        require(
            all(releasable[n] == v for n, v in enumerate(charges, 1)), "rank coverage"
        )
        formerly = r["personal"].get("Cure Wounds", 0) + r["personal"].get(
            "Magic Missile", 0
        )
        require(
            cast == sum(charges) == formerly + sources, "unexplained levelled spell"
        )
        totals.update(
            routes=1,
            charged=cast,
            previouslyVisible=formerly,
            difference=sources,
            affected=bool(sources),
        )
        facts.append(
            [
                seat,
                h,
                bill["proof"],
                r["starts"][focus][4],
                r["final"][focus][4],
                bill["entries"],
            ]
        )

    reviewed = {}
    for tag in labels:
        if tag.startswith("paired"):
            report = performance(root, tag)
            require(
                report["source"][0]["orders"] == INPUT
                and report["source"][0]["driver"] in (RUNNER, PRIOR),
                "stale pairs",
            )
            if report["role"] == SUB[2]:
                require(
                    report["pool"]["declined"] == 1144
                    and report["pool"]["common"] == 0
                    and report["instrumentation"]["executions"] == 2288,
                    "unproved equivalence",
                )
            reviewed[tag] = report
            for q, r, _ in pairs(root, tag):
                record(q, r)
        else:
            require(
                load(root / (tag + "-data") / "done.json")["group"]
                in (SUB[0], "baselines"),
                "wrong baseline",
            )
            inputs = load(root / (tag + "-data") / "done.json")
            require(
                inputs["source"] == RUNNER and not inputs["rankEligible"],
                "unknown runner",
            )
            reviewed[tag] = report = dict(receipt=inputs, clock=guarded(root, tag))
            if inputs.get("recovered"):
                restored = {i: v for i, v in inputs["recovered"]}
                require(len(restored) <= inputs["earlier"], "unexpected carried total")
                n = 0
                for i, (version, claim, h) in restored.items():
                    f = root / (tag + "-data") / f"{i}.gz"
                    held = json.loads(gzip.decompress(f.read_bytes()))
                    n += len(held["rows"])
                    require(
                        version == PRIOR
                        and held["claim"]
                        == claim
                        == digest(
                            [
                                [q for q, _ in held["rows"]],
                                inputs["program"],
                                PRIOR,
                                "no",
                                "fixed",
                            ]
                        )
                        and h == held["proof"] == digest(held["rows"]),
                        "changed historical claim",
                    )
                report["earlierRows"] = n
                report["formerObserver"] = load(root / "updatedBase.json")
                report["retry"] = load(root / "repair-first/repairBase.interrupted")
            if inputs.get("remote"):
                require(
                    inputs["local"] + inputs["remote"] == 36
                    and sum(row["count"] for row in inputs["worker"])
                    == inputs["remote"],
                    "lost recovery",
                )
                report["retry"] = load(root / "abortedF/updatedF.interrupted")
                report["clockPurpose"] = "receipt collection and verification only"
            for q, r in all_rows(root / (tag + "-data")):
                record(q, r)
    require(not issued, "missing route")
    prior = roles["Cleric"] + roles[SUB[1]]
    require(
        [prior[k] for k in ("routes", "affected", "difference")] == [4576, 2368, 4270],
        "different published diagnosis",
    )
    data = dict(
        issued=BOOK_SHA,
        schedule=INPUT,
        preserved=len(old),
        summary={k: dict(v) for k, v in roles.items()},
        rankEligible=False,
        legacy=digest(sorted(old.items())),
        entries=digest(facts),
        runs=reviewed,
    )
    (out / "payments.json").write_bytes(encode(data))
    (out / "charged.json.xz").write_bytes(lzma.compress(encode(facts), preset=2))
    print(data["summary"], flush=True)


if __name__ == "__main__":
    args = map(Path, sys.argv[2:4])
    if sys.argv[1] == "check":
        all_seats(*args, sys.argv[4:])
    else:
        compare(*args, *sys.argv[4:7])
