"""Verify timings against the original receipts, queue eligibility and versions."""

import hashlib, lzma, sys
from pathlib import Path
from statistics import median
from collections import defaultdict
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

if __package__:
    from .outcomes import B, load, xz, table, RECEIPT
    from .price_tables import validate, PROOFS
    from .receipt_plan import Plan
    from .consumer import initial, ARMS
    from .local_plan import candidate
else:
    from outcomes import B, load, xz, table, RECEIPT
    from price_tables import validate, PROOFS
    from receipt_plan import Plan
    from consumer import initial, ARMS
    from local_plan import candidate

PACKET = "bd5eee61b73711cc6e9977ae2ee6605fd9e9d75165a52dd0934c9be0b6f281cb"
BATCH = "26c4c0be5e2236001252ca6a7e3163fbc3dc7323703fd191a0ebea1624930a76"


def capture(root, folder, run, control):
    live = load(root / "fleet5/work.json")
    for row in live["rows"]:
        whole = row.pop("finalMemory")
        require(whole["reserved"] <= row["minimumFree"], "too little headroom")
        for k in ("minimumFree", "peakUsed"):
            del row[k]
        row.update(withinBudget=True, levels=whole["levels"])
    health = {}
    for host, suffix in zip(B, ("flow", "pc"), strict=True):
        d = load(root / f"vr-{suffix}.json")
        health[host] = dict(
            kind=d["device"]["kind"],
            unified=d["unified"],
            slots=d["slots"],
            protected=d["host"]["free"] >= d["host"]["reserved"],
            backend=d["devices"][0],
        )
    widths = []
    for series in ("width", "joined"):
        for n in (15, 16):
            parent = root / "day" / series / str(n)
            v = load(parent / "timing.json")
            v.update(load(parent / "monitor.json"))
            v.setdefault("groups", 16)
            widths.append(v)
    raw = dict(
        live=live,
        widths=widths,
        health=health,
        paired=load(run / "combined.json"),
        control=load(control / "scheduling.json"),
        rankEligible=False,
    )
    (folder / "scheduler.json.xz").write_bytes(lzma.compress(encode(raw)))


def long_run(doc):
    raw = doc["live"]
    require(not raw["rankEligible"] and len(raw["rows"]) == 3, "incorrect arms")
    stats = []
    for r, arm in zip(raw["rows"], ("day", "world", "park"), strict=True):
        num = r["numeric"]
        require(
            r["withinBudget"]
            and r["mode"] == arm
            and r["cores"] == 8
            and not r["fallback"]
            and r["worlds"] == 104
            and r["scene"] == RECEIPT
            and r["objects"] == 576
            and r["confirmed"]
            == "f63e7a9ccf6980c8155f71bf0da93b0203641ae31ecd136848b62282f2590c16"
            and r["claims"]
            == "1311cea7be8e85b98316f65f07d041d798b47bada9cf545cf8b7d92cec2cc291"
            and num["proof"] == PACKET
            and num["requests"] == 74752
            and num["batches"] == 1024
            and sum(z[0] for z in r["timers"]) == 64
            and r["suspensions"] == len(r["loans"]) == (64 if arm == "park" else 0)
            and len({t[0] for t in r["completed"]}) == len(r["completed"]) == 48
            and 0 < r["gateNS"] < r["roundNS"]
            and r["maximumC"] < 91,
            "different experiment",
        )
        wall = r["roundNS"] / 1e9
        stats.append(
            dict(
                mode=arm,
                seconds=wall,
                pausedS=r["gateNS"] / 1e9,
                firstWorkerS=r["firstDoneNS"] / 1e9,
                lastWorkerS=max(c[2] for c in r["completed"]) / 1e9,
                idleLaneSeconds=r["slotIdleNS"] / 1e9,
                cpuSeconds=r["cpuSeconds"],
                unusedWithPausesS=round(wall * 8 - r["cpuSeconds"], 3),
                loans=r["suspensions"],
                sumLoanMS=sum(z[0] for z in r["loans"]) / 1e6,
                borrowerOverrunMS=sum(z[1] for z in r["loans"]) / 1e6,
                numericMS=num["wall"] / 1e6,
                damageLaunches=len(r["timers"]),
                biggest=max(s[0] for s in r["timers"]),
                waitMS=r["branchWait"] / 1e6,
                peakSummedRSS=r["maxRSS"],
                rankEligible=False,
            )
        )
    return stats


def releases(doc):
    require(len(doc["widths"]) == 4, "trial count")
    for w in doc["widths"]:
        require(
            w["proof"] == RECEIPT
            and w["signed"] == BATCH
            and w["groups"] in (15, 16)
            and 0 < w["workerNS"] < w["outer"]
            and max(w["sampleC"]) < 91,
            "width",
        )
    by = defaultdict(list)
    block = doc["paired"]
    require(block["input"] == BATCH and not block["rankEligible"], "new workload")
    for r in block["records"]:
        v = r["packet"]
        require(
            v["proof"] == PACKET
            and v["count"] == 1024
            and v["depth"] == 2
            and r["scene"] == RECEIPT
            and len(r["completed"]) == 16
            and r["peakC"] < 91
            and {int(c[0]) for c in r["completed"]} == set(range(16)),
            "placement",
        )
        by[r["mode"]].append(r)
    rows = []
    for name in ("serial", "share", "return"):
        group = by[name]
        require(sorted(t["trial"] for t in group) == [0, 1, 2], "missing placement")
        rows.append(
            dict(
                mode=name,
                verifiedMS=median(t["wall"] for t in group) / 1e6,
                dayMS=median(t["day"] for t in group) / 1e6,
                numericMS=median(t["packet"]["total"] for t in group) / 1e6,
                firstSceneWorkerMS=median(
                    min(v[1] for v in t["completed"]) for t in group
                )
                / 1e6,
                releaseMS=median(t["release"] or 0 for t in group) / 1e6
                if name != "serial"
                else None,
                setupMS=median(t["setup"] for t in group) / 1e6,
                peakC=max(t["peakC"] for t in group),
                coolS=sum(t["cooling"] for t in group) / 1e9,
                rankEligible=False,
            )
        )
    return rows


def controls(doc, part, *, host=0):
    experiment = doc["control"]
    require(
        hashlib.sha256(encode(part)).hexdigest() == experiment["prior"]
        and not experiment["rankEligible"],
        "wrong costs",
    )
    index, prices = validate(part, PROOFS[host])
    metric = "WorkingSet" if host else "Anon"
    keys = {i: index[i][0] + index[i][1] for i in range(384, 680)}
    expected = hashlib.sha256(
        encode([(j, p, index[j][1].hex()) for j in keys for p in (0, 1)])
    ).hexdigest()
    grouped = defaultdict(dict)
    for row in experiment["rows"]:
        rep, m, arm, layout = (row[k] for k in ("trial", "mib", "arm", "layout"))
        group = grouped[layout, m, arm]
        require(
            rep not in group
            and arm in ARMS
            and m in (2, 32)
            and 0 < row["first"] < row["wall"]
            and row["peakC"] < 91
            and row["proof"] == expected
            and sum(row["methods"].values()) == 592,
            "duplicate or altered trace",
        )
        group[rep] = row
        cache = Plan(ARMS[arm][0], m << 20)
        ready = initial(layout)
        for i in ready:
            for p in (0, 1):
                cache.announce((i, p), keys[i])
        signed = set()
        last = 0
        released = 0
        ids = []
        for j, p, hit in row["trace"]:
            if p == 1:
                require(j in signed and j ^ 1 in signed, "early consumer")
            else:
                signed.add(j)
                ids.append(j)
            key, previous = cache.take((j, p))
            require(
                key == keys[j] and bool(hit) == (previous is not None), "cache mismatch"
            )
            before = cache.used
            cache.settle(key, True, prices[j])
            if p == 1 and hit:
                last += prices[j].size
                released += max(0, before - cache.used)
        require(
            not cache.pending
            and cache.peak == row["peak"]
            and len(signed) == 296
            and sum(v[2] for v in row["trace"]) == row["hits"]
            and last == row["lastEligible"]
            and released == row["retired"],
            "billing changed",
        )
        if arm in ("A", "B"):
            require(ids == ready, "changed control")
        ordered = [j for j in ids if j >= 576]
        due = dict(row["releases"])
        released = []
        tail = 0
        queue = []
        for tasks, start, end, first, proof in row["batches"]:
            require(
                0 < len(tasks) <= 16
                and 0 <= tail <= start < start + first <= end <= row["wall"]
                and experiment["reference"][str(len(tasks))] == proof,
                "device scope",
            )
            for t in tasks:
                require(0 <= due[t] <= start, "premature issue")
                queue.append(start - due[t])
            released.extend(tasks)
            tail = end
        require(
            ordered == released
            and sum(queue) == row["queueWait"]
            and sorted(queue)[98] == row["p95Wait"],
            "mismatched order",
        )
    require(len(grouped) == 24, "missing arms")
    rows = []
    for (layout, m, arm), v in sorted(grouped.items()):
        require(sorted(v) == [0, 1, 2, 3], "missing round")

        def mid(fn):
            return median(fn(a) for a in v.values())

        base = grouped[layout, m, "A"]
        diff = [(base[i]["wall"] - v[i]["wall"]) / 1e6 for i in range(4)]
        rows.append(
            dict(
                order=layout,
                MiB=m,
                arm=arm,
                wallMS=mid(lambda r: r["wall"]) / 1e6,
                savedVsAMS=median(diff),
                wins=sum(d > 0 for d in diff),
                firstMS=mid(lambda r: r["first"]) / 1e6,
                firstNumericMS=mid(lambda r: r["batches"][0][1] + r["batches"][0][3])
                / 1e6,
                hits=mid(lambda r: r["hits"]),
                queueMS=mid(lambda r: r["policy"]) / 1e6,
                issues=mid(lambda r: len(r["batches"])),
                framesPerBatch=mid(lambda r: 416 / len(r["batches"])),
                waitingForFeedMS=mid(lambda r: r["hostIdle"]) / 1e6,
                p95WaitMS=mid(lambda r: r["p95Wait"]) / 1e6,
                tailAfterDeviceMS=mid(lambda r: r["wall"] - r["batches"][-1][2]) / 1e6,
                eligibleBytes=mid(lambda r: r["lastEligible"]),
                removedBytes=mid(lambda r: r["retired"]),
                maxCharged=max(r["peak"] for r in v.values()),
                **{
                    "peak" + metric: max(r["peak" + metric] for r in v.values()),
                    metric.lower() + "Drop": mid(
                        lambda r: r["peak" + metric] - r["after" + metric]
                    ),
                },
                peakC=max(r["peakC"] for r in v.values()),
                gcAndCoolMS=mid(lambda r: r["cool"]) / 1e6,
                rankEligible=False,
            )
        )
    return rows


def report(folder, out):
    doc = xz(folder / "scheduler.json.xz")
    history = xz(folder / "pipelines.json.xz")
    observations = xz(folder / "observations.json.xz")
    live = load(folder / "registered.json")
    v = live["evidence"]
    require(
        live["log"] == RECEIPT
        and live["selected"] == "shared"
        and live["rejected"] is None
        and v["day"] == "2E"
        and v["rulers"] == ["alternating", "square"]
        and v["count"] == 104
        and v["proof"]
        == "624eb26f366c22a1b139b984c3a1b742896f7625b48a72739533a527ea10cca9"
        and not (live["rankEligible"] or v["rankEligible"]),
        "changed entrypoint",
    )
    require(max(doc["control"]["memoryAtEnd"]) <= 1024 << 20, "trial high-water mark")
    selections = []
    for h in B:
        local = doc["health"][h]
        run = history["ring"][h]
        require(
            local["protected"]
            and local["backend"] == run["devices"][run["chosen"]]
            and run["withinBudget"],
            "unverified profile",
        )
        choice = candidate(
            run["records"],
            local["slots"],
            "e1ffbad32ed184fd3bb1e588e8d01bed3a58f83992251ad0c2e6f1e1ee17805c",
        )
        require(choice, "insufficient validation")
        selections.append(dict(host=h, **choice))
    table(out / "placement.csv", selections)
    table(out / "fleet.csv", long_run(doc))
    table(out / "release.csv", releases(doc))
    table(out / "four-arms.csv", controls(doc, observations[B[0]]))
    more = xz(folder / "orders.json.xz")
    require(
        more["platform"] == "win32"
        and more["cores"] == 8
        and more["depth"] == selections[1]["slots"]
        and more["devices"] == [doc["health"][B[1]]["backend"]]
        and more["reference"] == doc["control"]["reference"],
        "different controls",
    )
    table(out / "four-pc.csv", controls({"control": more}, observations[B[1]], host=1))


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        capture(*map(Path, sys.argv[2:6]))
    else:
        report(*map(Path, sys.argv[1:3]))
