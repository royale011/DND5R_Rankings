"""Compute disjoint observed intervals. No imputation for blocked measurements."""

from __future__ import annotations
from collections import Counter
import csv, sys, json, lzma, hashlib
from statistics import median
from pathlib import Path
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def get(p):
    return json.loads(p.read_bytes())


def table(p, rows):
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def cost2(day):
    entered = {}
    for variant in ("court7", "courtReverse"):
        path = day / variant / "measured.json"
        run = get(path)
        items = []
        for worker in run["workers"]:
            row = worker["details"][0]
            q = row["queries"]
            items.append(
                [
                    q["issued"],
                    q["nodes"],
                    q["saveMS"],
                    sum(x[0] for x in row["costs"]),
                    worker["wall"] * 1000,
                ]
            )
        entered[variant] = dict(
            parts=items,
            source=hashlib.sha256(path.read_bytes()).hexdigest(),
            proof=run["receipts"]["log"],
        )
    values = Counter()
    parents = Counter()
    sources = []
    for trace in sorted((day / "samples-profile").glob("*.cpuprofile")):
        sources.append(hashlib.sha256(trace.read_bytes()).hexdigest())
        z = get(trace)
        owners = {n: r["id"] for r in z["nodes"] for n in r.get("children", [])}
        names = {
            r["id"]: (Path(r["callFrame"]["url"]).name, r["callFrame"]["functionName"])
            for r in z["nodes"]
        }
        for i, dt in zip(z["samples"], z["timeDeltas"]):
            f, k = names[i]
            if f == "session.mjs" and k in ("data", "normal"):
                values[k] += dt
                while i in owners and names[i][1] in (
                    "data",
                    "normal",
                    "from",
                    "map",
                    "Array.from",
                ):
                    i = owners[i]
                x, y = names[i]
                parents[
                    y
                    if x == "session.mjs"
                    and y
                    in (
                        "#observation",
                        "#emit",
                        "#snapshot",
                        "view",
                        "#decision",
                        "position",
                        "#positions",
                        "#plan",
                    )
                    else "other"
                ] += dt
            else:
                values[
                    k if k in ("structuredClone", "(garbage collector)") else "other"
                ] += dt
    return dict(cases=entered, cost=values, root=parents, sources=sources)


def capture(day, base, out, wall):
    # Reconstruct approximate elapsed time from the start, using only the
    # recorded clock and a file timestamp adjacent to a monitored end.
    progress = [
        json.loads(x) for x in (base / "progress.ndjson").read_text().splitlines()
    ]
    start = progress[0]["ns"]
    p = base / "work/kept13/samples.json"
    a = get(p)
    anchor = p.stat().st_mtime_ns - a["init"] - a["samples"][-1]["ended"]

    def ts(p):
        return round((p.stat().st_mtime_ns - anchor - start) * 1e-9, 2)

    selected = ["times.json", "preparation.json", "samples.json", "result.json"]
    files = [
        base / "work" / folder / name
        for folder, name in zip(("seat1", "insert1", "kept13", "gate"), selected)
    ]
    elapsed = {f.parent.name: ts(f) for f in files}
    elapsed["readable"] = ts(out / "champion.md")
    data = dict(
        stages=[[q["stage"], q["ns"] - start] for q in progress],
        observed=elapsed,
        clock="relative",
        dprWall=float(wall),
        local=get(base / "work/copy1/review.json"),
        control=cost2(day),
        rankEligible=False,
    )
    (out / "progress.json").write_bytes(encode(data))


def summary(archive, clock):
    require(not archive["rankEligible"] and not clock["rankEligible"], "diagnostic")
    entries = clock["observed"]
    end = entries["readable"]
    require(
        0
        < entries["seat1"]
        < entries["insert1"]
        < entries["kept13"]
        < entries["gate"]
        < end,
        "incomplete clock",
    )
    paused = archive["pause"]
    require(
        all(
            i < j and (not k or i >= paused[k - 1][1])
            for k, (i, j) in enumerate(paused)
        ),
        "repeated hold",
    )
    intervals = {}
    for item in archive["field"]["timers"]:
        v = item["scheduling"]
        a, b = [item["start"] + v[k] for k in ("started", "ended")]
        overlap = sum(max(0, min(b, z) - max(a, y)) for y, z in paused)
        require(
            overlap == b - a
            and all(not (f < b and g > a) for f, g, _ in intervals.values()),
            "unverified overlap",
        )
        rests = v["pauses"]
        require(
            all(
                0 <= x <= y <= b - a and (not k or x >= rests[k - 1][1])
                for k, (x, y) in enumerate(rests)
            ),
            "overlap",
        )
        intervals[v["variant"]] = (a, b, sum(y - x for x, y in rests))

    def entry(name, s, hold, *, extra=0):
        sec = s - extra
        return dict(
            component=name,
            measuredS=round(s, 6),
            overlapOrHoldS=round(extra, 6),
            accountedS=round(sec, 6),
            partOfObservedPercent=round(100 * sec / end, 2),
            insideCoolingWindowS=round(hold, 6),
            outsideCoolingWindowS=round(sec - hold, 6),
            rankEligible=False,
        )

    # The submitting process remained alive during its pauses. Attribute the
    # full pause to the concurrent cases or leave it unassigned, never twice.
    wait = sum(y - x for x, y in paused) / 1e9
    rows = [entry("damage13", clock["dprWall"], 0, extra=wait)]
    for key, (a, b, slack) in intervals.items():
        rows.append(entry(key, (b - a) * 1e-9, slack * 1e-9))
    for group, tags in (
        ("cards", ("ancestry", "profiles", "road")),
        ("roster", ("replace", "load")),
        ("admission", ("tableNS", "compileNS", "scenarioNS", "blockNS")),
    ):
        z = archive[group]
        rows.append(entry(group, sum(z[k] for k in tags) * 1e-9, 0))
    require(sum(r["accountedS"] for r in rows) < end, "overlapping components")
    return sorted(rows, key=lambda v: -v["accountedS"])


def confirm(archive, clock):
    rows = clock["local"]["data"]
    verified = digest([[j, *archive["field"]["primary"][j]] for j in range(0, 572, 26)])
    require(
        len(rows) == 12 and all(r["proof"] == verified for r in rows), "changed samples"
    )
    observations = []
    for style in ("regular", "lean"):
        sub = sorted([r for r in rows if r["arm"] == style], key=lambda v: v["index"])
        require(
            [r["index"] for r in sub] == list(range(6))
            and all(not q["controlled"] and not q["functions"] for q in sub[:4]),
            "invalid profiling",
        )
        timed = sub[4]["controlled"]
        observations.append(
            dict(
                method=style,
                seconds=median(r["total"] for r in sub[:4]) / 1e9,
                copies=timed["sortie_clock_calls"],
                copyMS=timed["sortie_clock_time"] / 1e6,
                rankEligible=False,
            )
        )
    for name, measures in clock["control"]["cases"].items():
        parts = measures["parts"]
        require(
            len(parts) == 16
            and sum(r[0] for r in parts) == 104
            and sum(r[1] for r in parts) == 808208,
            "altered branch",
        )
        require(
            measures["proof"]
            == "8239d3a7d8a4bd910b0a188b07b189d9c71bf3bce219d9c9ad5b86c1adef3299",
            "different day",
        )
        frac = 100 * sum(z[2] + z[3] for z in parts) / sum(z[4] for z in parts)
        zero = max(z[4] for z in parts) - max(z[4] - z[2] - z[3] for z in parts)
        require(
            (round(frac, 2), round(zero))
            == {"court7": (2.75, 192), "courtReverse": (2.70, 239)}[name],
            "revisit sensitivity",
        )
    return observations


def report(folder, out):
    archive = json.loads(lzma.decompress((folder / "records.json.xz").read_bytes()))
    clock = get(folder / "progress.json")
    table(out / "elapsed.csv", summary(archive, clock))
    table(out / "copy.csv", confirm(archive, clock))


if __name__ == "__main__":
    if sys.argv[1] == "capture":
        capture(*map(Path, sys.argv[2:5]), sys.argv[5])
    else:
        report(*map(Path, sys.argv[1:3]))
