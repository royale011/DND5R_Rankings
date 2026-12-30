"""Compile the independent trials, replay attestations and the two one-action interventions."""

import json
import lzma
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import cohorts as c
import hot
import one_choice
import precision
import rules
import tally

from strength.adventure import grid_policy
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
DEST = ROOT / "docs/work-notes/weapons-20261228"
TRACES = "openings.jsonl.xz"
RUNS = ("direct", "forward", "reverse")
COPIES = ("fresh", "compact")
TIMING = (
    "cold",
    "parent",
    "resume",
    "lookup",
    "hot",
    *hot.FAST,
    *COPIES,
    "second-compact",
    "second-cold",
)


def unpack(path):
    return json.loads(zlib.decompress(path.read_bytes()))


def keys(builds):
    return [(i, b, g) for i in c.JOBS for b in builds for g in tally.GRIDS]


def rawkeys(folder, builds):
    r = hot.receipt(folder)
    rows = r.pop("rows")
    stamps = {tuple(row[:3]): row[3] for row in rows}
    require(
        len(rows) == len(stamps)
        and stamps.keys() == set(keys(builds))
        and not r["rankEligible"],
        "partial trial",
    )
    r.update(
        count=len(rows),
        root=digest(sorted(stamps.items())),
        processor=sum(x[4] for x in rows),
    )
    return stamps, r


def past():
    base = c.references()
    data = {}
    fixed = []
    for i, triple in enumerate(base):
        seed, seat, _, history = triple[0]
        fixed.append([i, digest(triple)])
        for grid, arms in history:
            active = any(entry.get("hits") for entry in arms[2][2].values())
            data[i, grid] = (seed, seat, not active)
    require(
        len(data) == 1144 and sum(d[2] for d in data.values()) == 419, "different base"
    )
    return data, fixed


def pack(j, folder):
    c.protect(folder)
    folder.mkdir()
    ref, fixed = past()
    baseline = json.loads((j / "baseline.json").read_bytes())
    require(fixed == baseline.pop("rows"), "historical comparison")
    baseline.update(root=digest(fixed), count=len(fixed))
    timing = {"fixed": baseline}
    ids = {}
    for test, builds in (("all", tally.BUILDS[:2]), ("steel", tally.BUILDS[2:])):
        group = timing[test] = {}
        for tag in RUNS:
            stamps, group[tag] = rawkeys(j / test / tag, builds)
            require(all(len(v) == 64 for v in stamps.values()), "failed comparison")
            if tag == "direct":
                ids.update(stamps)
            else:
                require(all(ids[k] == v for k, v in stamps.items()), "changed address")
    one_ids, timing["one"] = rawkeys(j / "one", tally.BUILDS[:2])
    with lzma.open(folder / TRACES, "wb", preset=3) as f:
        for k in keys(tally.BUILDS):
            i, b, g = k
            name = hot.name(*k)
            directory = j / ("steel" if b == "great" else "all")
            seed, slot, historic = ref[i, g]
            body = unpack(directory / "direct" / name)
            require(
                body[:2] == [seed, slot] and digest(body[:3]) == ids[k],
                "not an independent result",
            )
            plans = {"direct": body[3]}
            for tag in RUNS[1:]:
                actual = unpack(directory / tag / name)
                require(
                    actual[:3] == body[:3],
                    "different choices, payments or survivor record",
                )
                plans[tag] = actual[3]
            action = None
            if b != "great":
                action = unpack(j / "one" / name)
                require(digest(action) == one_ids[k], "different intervention")
                one_choice.compare(body, action)
            f.write(
                encode(
                    [
                        i,
                        b,
                        g,
                        seed,
                        slot,
                        body[2],
                        action,
                        b == "dex" and historic,
                        plans,
                    ]
                )
                + b"\n"
            )
    (folder / "execution.json").write_bytes(encode(timing))
    print("paired", checksum(folder / TRACES), flush=True)


def count(folder):
    ref, _ = past()
    store = tally.storage()
    audit = {g: {} for g in tally.GRIDS}
    series = defaultdict(list)
    with lzma.open(folder / TRACES) as f:
        for expected, line in zip(keys(tally.BUILDS), f, strict=True):
            row = json.loads(line)
            i, b, g, seed, slot, rows, paired, old, plans = row
            require(
                (i, b, g) == expected and (seed, slot) == ref[i, g][:2],
                "unmatched team",
            )
            require(old == (b == "dex" and ref[i, g][2]), "historical subset")
            require(plans.keys() == set(RUNS), "missing order")
            raw = [seed, slot, rows]
            suite = "steel" if b == "great" else "all"
            series[suite].append([expected, digest(raw)])
            if b != "great":
                one_choice.compare(raw, paired)
                series["one"].append([expected, digest(paired)])
            tally.collect(*row, store)
            audit[g][i, b] = sum(steps[1] for steps in plans["direct"])
    timing = json.loads((folder / "execution.json").read_bytes())
    for suite, entries in series.items():
        stamp = digest(sorted(entries))
        for run in [timing["one"]] if suite == "one" else timing[suite].values():
            require(
                stamp == run["root"] and not run["rankEligible"], "comparison digest"
            )

    # RangeConflict is raised at the actual shot. An absent run is never evidence for a fallback.
    def checked(mode, key, n):
        require(n > 0, "missing distance receipt")

    grids = grid_policy.choose(audit, checked)
    accuracy = precision.counts(folder / precision.TAPE)
    report = {
        "summary": tally.final(store),
        "grid": grids,
        "source": c.SOURCE,
        "rule": rules.stamps(),
        "historical": c.TAPES,
        "accuracy": accuracy,
        "rankEligible": False,
        "files": {
            k: checksum(folder / k) for k in (TRACES, precision.TAPE, "execution.json")
        },
    }
    require(digest(report["rule"]) == c.RULES, "unverified rules")
    return report


def speed(j):
    results = {}
    target = {}
    for method in TIMING:
        tag = method.removeprefix("second-")
        trial = "hybrid" if tag in COPIES else tag
        if tag != method:
            folder = j / "confirm" / ("compact/hybrid" if tag == "compact" else "cold")
        else:
            folder = j / (tag if tag in COPIES else "hot") / trial
        rows = hot.receipt(folder)
        hot.verify(rows, folder, j / "all" / "direct")
        require(rows["method"] == trial and not rows["rankEligible"], "wrong benchmark")
        group = defaultdict(Counter)
        checks = {}
        for i, b, g, witness, cpu, freq, _ in rows.pop("rows"):
            checks[i, b, g] = witness
            group[b + "/" + g].update(freq)
            group[b + "/" + g].update(
                starts=1,
                processor=cpu,
                bytes=(folder / hot.name(i, b, g)).stat().st_size,
            )
        require(checks.keys() == set(keys(("dex", "str"))), "incomplete benchmark")
        if method == "cold":
            target = checks
        if method != "parent":
            require(checks == target, "incomplete result")
        results[method] = dict(
            rows, method=method, root=digest(sorted(checks.items())), cost=group
        )
        if tag != method:
            require(
                results[tag]["root"] == results[method]["root"], "repeated comparison"
            )
    for group in results["checked"]["cost"].values():
        require(
            group["path_checked"] == group["path_planned"] + group["path_restored"] > 0,
            "unverified native move",
        )
    require(len({r["version"] for r in results.values()}) == 1, "version drift")
    return results


def build(j, folder):
    c.protect(folder)
    report = count(folder)
    report["timing"] = speed(j)
    (folder / "summary.json").write_bytes(encode(report))
    print("summary", checksum(folder / "summary.json"), flush=True)


if __name__ == "__main__":
    import sys

    action, j, target = sys.argv[1:]
    {"pack": pack, "finish": build}[action](Path(j), Path(target))
