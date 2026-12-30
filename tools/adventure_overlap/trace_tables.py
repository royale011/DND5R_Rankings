"""Rebuild launch, buffering and live-damage results. Requires no GPU to audit."""

import sys, lzma
from collections import defaultdict
from statistics import median
from pathlib import Path
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

if __package__:
    from .outcomes import B, load, xz, table, boot_rows, JOB, RECEIPT
else:
    from outcomes import B, load, xz, table, boot_rows, JOB, RECEIPT


def capture(root, out):
    raw = {
        kind: {
            host: load(root / f"{kind}-{suffix}.json")
            for host, suffix in zip(B, ("flow", "pc"), strict=True)
        }
        for kind in ("switch", "stream", "lanes", "ring")
    }
    for p in raw["ring"].values():
        local = p.pop("nodeBudget")
        require(
            local["minimumFree"] >= local["reserved"] and local["checks"] > 0,
            "memory pressure",
        )
        p["memoryChecks"] = local["checks"]
        p["withinBudget"] = True
    raw["vault"] = load(root / "actual2.json")
    data = encode(raw)
    require(
        all(
            needle not in data.lower()
            for needle in (b"homebrew", b"/home/", b"users/", b"nero-", b"/tmp/")
        ),
        "local data",
    )
    (out / "pipelines.json.xz").write_bytes(lzma.compress(data))


def ms(n):
    return None if n is None else round(n / 1e6, 5)


def device_checks(doc, prior):
    for name in ("switch", "stream", "lanes", "ring"):
        a, b = [doc[name][h] for h in B]
        require(a["hashes"] == b["hashes"], "different source")
        for host, p in doc[name].items():
            known = prior["boot"]["followup"][host]
            device = p["devices"][p.get("chosen", 0)]
            require(
                p["clock"] == "ns"
                and not p["rankEligible"]
                and device == known["devices"][0]
                and p["kernel"] == known["kernel"]
                and p["cores"] == known["cores"]
                and p["compiler"] == known["compiler"],
                "different profile",
            )


def switch_tables(pack, frames):
    results = []
    items = []
    for key, doc in pack.items():
        schedules = defaultdict(list)
        require(len(doc["rows"]) == 28, "handover repeats")
        for row in doc["rows"]:
            n = row["count"]
            mode = row["variant"]
            require(
                row["cpu"] + row["gpu"] == n
                and frames.setdefault(n, row["proof"]) == row["proof"],
                "different output",
            )
            require(
                0
                < row["first"]
                <= row["last"]
                <= row["total"]
                <= row["verified"]
                <= row["outer"],
                "incomplete timing",
            )
            if mode == "reject":
                require(
                    row["fault"] == "InvalidResult"
                    and row["replayed"] == list(range(8))
                    and row["first"] >= row["closed"]
                    and row["discarded"] == 3,
                    "failed recovery",
                )
                continue
            require(not row["fault"] and not row["retried"], "degraded GPU")
            if n == 8:
                continue
            if mode.startswith("handover") and not row["skipped"]:
                require(
                    row["gpu"] == row["remaining"]
                    and 0 <= row["cpu"] - row["cpuBefore"] <= 1,
                    "late CPU work",
                )
            schedules[mode].append(row)
        require(len(schedules) == 8, "lost policy")
        for mode, rows in sorted(schedules.items()):
            require(
                len(rows)
                == (
                    1 if mode == "cpu-sealed" else 3 if mode.endswith("-sealed") else 4
                ),
                "clock count",
            )

            def middle(field):
                nums = [v[field] for v in rows if v.get(field) is not None]
                return median(nums) if nums else None

            rates = []
            for v in rows:
                if v["qualified"] and v["remaining"] and v["last"] > v["qualified"]:
                    rates.append(
                        (v["count"] - v["cpuBefore"])
                        * 1e9
                        / (v["last"] - v["qualified"])
                    )
            results.append(
                dict(
                    host=key,
                    variant=mode,
                    rounds=len(rows),
                    firstMS=ms(middle("first")),
                    readyMS=ms(middle("qualified")),
                    before=middle("cpuBefore"),
                    cpu=middle("cpu"),
                    gpu=middle("gpu"),
                    afterReadyPerSecond=round(median(rates), 2) if rates else None,
                    lastCpuMS=ms(middle("cpuLast")),
                    verifiedMS=ms(middle("verified")),
                    outerMS=ms(middle("outer")),
                    rankEligible=False,
                )
            )
            for lane in ("cpu", "gpu"):
                active = [v for v in rows if v[lane] > 0]
                if active:
                    stats = {
                        k: round(
                            median(
                                v[lane + "Steps"][i] / v[lane] / 1e3 for v in active
                            ),
                            3,
                        )
                        for i, k in enumerate(
                            (
                                "actionUS",
                                "seedUS",
                                "executeAndReadUS",
                                "decodeUS",
                                "wireUS",
                            )
                        )
                    }
                    items.append(
                        dict(
                            host=key,
                            mode=mode,
                            lane=lane,
                            samples=len(active),
                            **stats,
                            rankEligible=False,
                        )
                    )
    return results, items


def buffers(doc, frames):
    rows = []
    for name in ("stream", "lanes", "ring"):
        for host, block in doc[name].items():
            data = defaultdict(list)
            require(
                len(block["records"]) == {"stream": 36, "lanes": 60, "ring": 54}[name],
                "missing queue",
            )
            require(
                sorted(x["depth"] for x in block["rejected"]) == [1, 2, 3],
                "missing control",
            )
            for v in block["rejected"]:
                require(
                    v["proof"] == frames[8] and v["replayed"] == list(range(8)),
                    "changed order",
                )
            for v in block["records"]:
                require(
                    v["proof"] == frames[256]
                    and v["count"] == 256
                    and 0 < v["deviceBytes"] <= 64 << 20,
                    "different outcome",
                )
                require(
                    0 < v["flush"] < v["total"]
                    and 0 < v["read"] < v["total"]
                    and 0 < v["drain"] < v["total"]
                    and v["peakBytes"] <= 1024 << 20,
                    "incomplete or too large",
                )
                data[v["mode"], v["depth"]].append(v)
            for (mode, depth), values in sorted(data.items()):
                require(
                    sorted(v["round"] for v in values) == list(range(6)),
                    "incomplete rotation",
                )

                def timing(k):
                    parts = [v[k] for v in values if v.get(k) is not None]
                    return ms(median(parts)) if parts else None

                times = {
                    k + "MS": timing(k)
                    for k in (
                        "total",
                        "first",
                        "stage",
                        "issue",
                        "wait",
                        "upload",
                        "solve",
                        "download",
                        "deviceGap",
                        "decode",
                        "compare",
                        "drain",
                        "flush",
                        "read",
                    )
                }
                for label, a, b in (
                    ("p95", "tailRawOrInline", "tail"),
                    ("producerWait", "makerWait", "blocked"),
                    ("submitWait", "submitWait", "submitIdle"),
                    ("verifyWait", "checkWait", "checkIdle"),
                    ("beforeSubmit", "inputWait", "waitSubmit"),
                    ("beforeVerify", "verifyWait", "waitVerify"),
                ):
                    times[label + "MS"] = (
                        timing(a) if timing(a) is not None else timing(b)
                    )
                rows.append(
                    dict(
                        stage=name,
                        host=host,
                        method=mode,
                        depth=depth,
                        **times,
                        maxProcess=max(x["peakBytes"] for x in values),
                        maxBuffers=max(x["deviceBytes"] for x in values),
                        hostSlots=max(x["hostFrameBytes"] for x in values),
                        rankEligible=False,
                    )
                )
    return rows


def vault(doc):
    raw = doc["baseline"]
    arms = doc["runs"]
    require(
        raw["history"] == RECEIPT
        and raw["events"] == JOB
        and raw["rolls"] == 20944
        and raw["count"] == 968
        and len(arms) == 2,
        "different day",
    )
    result = []
    for r in arms:
        v = r["evidence"]
        require(
            v["offered"] == sum(q[0] for q in r["rows"]) == 64
            and all(
                v[k] == raw[k]
                for k in ("history", "events", "rolls", "count", "faces", "uniform")
            ),
            "changed time or roll",
        )
        require(
            v["replies"] == arms[0]["evidence"]["replies"] and len(v["replies"]) == 64,
            "new live result",
        )
        for start, n, sides, total, last in v["replies"]:
            value = start
            score = 0
            for _ in range(n):
                value ^= value << 13 & 4294967295
                value ^= value >> 17
                value ^= value << 5 & 4294967295
                score += 1 + (value * sides >> 32)
            require(score == total and value == last, "different draw")
        result.append(
            dict(
                delayUS=r["delayNS"] // 1000,
                requests=64,
                launches=len(r["rows"]),
                largest=max(q[0] for q in r["rows"]),
                queueWaitMS=ms(v["waitNS"]),
                dispatchUS=round(median(q[2] for q in r["rows"]) / 1000, 3),
                rankEligible=False,
            )
        )
    return result


def report(folder, out):
    doc = xz(folder / "pipelines.json.xz")
    prior = xz(folder / "timings.json.xz")
    _, frames = boot_rows(prior["boot"])
    device_checks(doc, prior)
    events, clock = switch_tables(doc["switch"], frames)
    out.mkdir(exist_ok=True, parents=True)
    for k, v in [
        ("switch", events),
        ("steps", clock),
        ("buffers", buffers(doc, frames)),
        ("damage", vault(doc["vault"])),
    ]:
        table(out / f"{k}.csv", v)


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        capture(*map(Path, sys.argv[2:4]))
    else:
        report(*map(Path, sys.argv[1:3]))
