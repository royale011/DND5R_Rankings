"""Auditable paired costs. Estimate avoided work separately from the wall clock."""

import lzma, sys, hashlib
from pathlib import Path
from statistics import median
from collections import defaultdict
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.residency import per_gib

if __package__:
    from .price_test import events, order, charge, Price, replay, METHODS, MiB
    from .outcomes import B, load, table, xz
else:
    from price_test import events, order, charge, Price, replay, METHODS, MiB
    from outcomes import B, load, table, xz

PROOFS = (
    "b989ee91222acd225a97e767c308b02d1f4ee7333cfcc54928ab658e777626d1",
    "be6e0342ea6332226db5c57682af9662d00df875c8570f83b13c7d8c052d848f",
)


def capture(root, dest):
    for name in ("prices-flow", "shared-pc"):
        require((root / (name + ".json")).is_file(), "need both nodes")
    data = {
        k: load(root / (n + ".json"))
        for k, n in zip(B, ("prices-flow", "shared-pc"), strict=True)
    }
    require(data[B[0]]["ledger"][384:] == data[B[1]]["ledger"], "hold-out changed")
    (dest / "observations.json.xz").write_bytes(lzma.compress(encode(data)))


def validate(r, expected):
    require(
        not r["rankEligible"] and 0 < r["upkeep"] and len(r["thermal"]) == 18,
        "wrong calibration",
    )
    idx = {n: (bytes.fromhex(k), bytes.fromhex(d)) for n, k, d in r["ledger"]}
    require(order(idx).hex() == r["scope"] == expected, "unsigned data set")
    prices = {}
    for j, size, disk, a, b, c, d, t in r["logs"]:
        require(
            0 < disk < size and min(a, b, d, t) > 0 and bool(c) == bool(j % 2),
            "bad cost",
        )
        prices[j] = Price(charge(idx[j][1] * 3, size), a + b, c, d)
    require(
        list(prices) == list(idx) and len(prices) == len(r["logs"]),
        "missing observations",
    )
    return idx, prices


def estimate(index, prices, events0, policy, mib, tier, upkeep):
    return replay(
        None, index, prices, events0, policy, mib * MiB, tier=tier, maintenance=upkeep
    )


def summarize(part, host):
    idx, prices = validate(part, PROOFS[B.index(host)])
    proof = {}
    groups = defaultdict(dict)
    totals = []
    for a in part["records"]:
        k = (a["task"], a["path"], a["cache"], a["budget"])
        require(
            k[:2] in {(t, p) for t in ("3A", "2E") for p in ("scan", "packed", "tier")}
            and a["cache"] in METHODS
            and a["run"] not in groups[k]
            and a["run"] in range(3)
            and 0 < a["first"] <= a["wall"]
            and 0 < a["verify"] <= a["wall"]
            and 0 <= a["held"] <= a["budget"] * MiB
            and a["proof"] == proof.setdefault(k[:2], a["proof"]),
            "mismatched work",
        )
        groups[k][a["run"]] = a
    require(len(groups) == 62, "incomplete groups")
    for task, stem in (("3A", range(384, 576)), ("2E", range(576, 680))):
        for route in ("scan", "packed", "tier"):
            stream = list(events(stem, route != "scan"))
            zero = groups[task, route, "none", 0]
            for policy in METHODS:
                previous = zero
                last = 0
                for k in (
                    [0]
                    if policy == "none"
                    else ([32] if route == "scan" else [2, 8, 32])
                ):
                    match = estimate(
                        idx, prices, stream, policy, k, route == "tier", part["upkeep"]
                    )
                    rows = groups[task, route, policy, k]
                    require(
                        len(rows) == 3
                        and all(
                            all(
                                v[f] == match[f]
                                for f in (
                                    "hits",
                                    "requests",
                                    "predicted",
                                    "held",
                                    "proof",
                                    "hitMask",
                                    "expanded",
                                )
                            )
                            for v in rows.values()
                        ),
                        "replay and physical reads disagree",
                    )

                    def med(col):
                        return round(median(r[col] for r in rows.values()) / 1e6, 5)

                    def diff(baseline, col):
                        return median(
                            (baseline[i][col] - rows[i][col]) / 1e9 for i in range(3)
                        )

                    delta = diff(previous, "wall")
                    totals.append(
                        dict(
                            host=host,
                            task=task,
                            path=route,
                            policy=policy,
                            MiB=k,
                            requests=match["requests"],
                            hits=match["hits"],
                            peakBytes=match["held"],
                            predictedAvoidedMS=round(match["predicted"] / 1e6, 5),
                            medianWallMS=med("wall"),
                            firstVerifiedMS=med("first"),
                            policyMS=med("policy"),
                            readMS=med("read"),
                            decodeMS=med("decode"),
                            verifyMS=med("verify"),
                            pairedSavedMS=round(1e3 * diff(zero, "wall"), 5),
                            cpuSavedMS=round(1e3 * diff(zero, "cpu"), 5),
                            previousMiB=last,
                            marginalSPerBudgetGiB=per_gib(delta, (k - last) * MiB),
                            wins=sum(
                                rows[i]["wall"] < zero[i]["wall"] for i in range(3)
                            ),
                            rankEligible=False,
                        )
                    )
                    last, previous = k, rows
    require(len(totals) == len(groups) == 62, "missing policy")
    return totals, proof


def forecast(part):
    idx, prices = validate(part, PROOFS[0])
    total = []
    for name in ("scan", "packed", "tier"):
        stream = list(events(list(idx), name != "scan"))
        references = set()
        for policy in METHODS:
            old = 0
            prev = 0
            last = None
            for k in (
                [0]
                if policy == "none"
                else [16, 64, 128, 256, 1024, 2048, 4096, 8192, 16384, 32768]
            ):
                r = estimate(
                    idx, prices, stream, policy, k, name == "tier", part["upkeep"]
                )
                references.add(r["proof"])
                if k > 256:
                    require(r["hitMask"] == last, "more space changed the result")
                last = r["hitMask"]
                if name == "scan":
                    require(r["hits"] == 0, "unplanned reuse")
                total.append(
                    dict(
                        path=name,
                        policy=policy,
                        MiB=k,
                        requests=r["requests"],
                        hits=r["hits"],
                        peakBytes=r["held"],
                        estimatedMS=round(r["predicted"] / 1e6, 5),
                        marginalWorkSPerBudgetGiB=per_gib(
                            (r["predicted"] - old) / 1e9, (k - prev) * MiB
                        ),
                        rankEligible=False,
                    )
                )
                old, prev = r["predicted"], k
        require(len(references) == 1, "input changed")
    return total


def report(folder, dest):
    pack = xz(folder / "observations.json.xz")
    require(
        pack[B[0]]["ledger"][384:] == pack[B[1]]["ledger"]
        and pack[B[0]]["code"] == pack[B[1]]["code"],
        "different evidence",
    )
    for key in ("price_test.py", "receipt_plan.py"):
        require(
            hashlib.sha256(Path(__file__).with_name(key).read_bytes()).hexdigest()
            == pack[B[0]]["code"][key],
            "changed pricing assumptions",
        )
    r1, p1 = summarize(pack[B[0]], B[0])
    r2, p2 = summarize(pack[B[1]], B[1])
    require(p1 == p2, "different request order")
    table(dest / "cache-cost.csv", r1 + r2)
    table(dest / "cache-projection.csv", forecast(pack[B[0]]))


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        capture(*map(Path, sys.argv[2:4]))
    else:
        report(*map(Path, sys.argv[1:3]))
