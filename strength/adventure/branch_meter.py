"""Measure both sides of each boundary. No zero-cost snapshot is assumed."""

import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import branch_replay as replay
from . import branch_roads as trials
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest

f = trials.f
ORDER = (0, 1)


def instrumentation(home, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external timed work")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, code in trials.anchor(home).items():
        path = home / "pool" / "programs" / code
        files = opened(path)
        files["adventure/branch_meter.mjs"] = (f.HERE / "branch_meter.mjs").read_bytes()

        def change(path, preamble, changes, files=files):
            files[path] = preamble.encode() + files[path]
            f.change(files, path, changes)

        change(
            "adventure/well_practice.mjs",
            "import {startCost,stopCost} from './branch_meter.mjs';\n",
            [
                ("  begin(seed,mode);", "  startCost();begin(seed,mode);"),
                ("  return {q,firstWest:", "  return {q,cpu:stopCost(),firstWest:"),
            ],
        )
        change(
            "adventure/ambush.mjs",
            "import {point as measureAt} from './branch_meter.mjs';\n",
            [
                (
                    "    need(s.startNative({zone:'threshold',npcOperationId:'h2'})",
                    "    measureAt('post');need(s.startNative({zone:'threshold',npcOperationId:'h2'})",
                ),
                (
                    "    need(s.startNative({zone:'threshold',npcOperationId:'h4'})",
                    "    measureAt('west');need(s.startNative({zone:'threshold',npcOperationId:'h4'})",
                ),
                (
                    "      need(s.startNative({zone:room,npcOperationId:room})",
                    "      if(room==='h8')measureAt('den');need(s.startNative({zone:room,npcOperationId:room})",
                ),
            ],
        )
        codes[key] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed meter")
    return codes


def run(home, work, n):
    require(1 <= n <= 16, "workers")
    out = work / "meter"
    codes = instrumentation(home, out)
    result = []
    for tag, episodes in replay.streams(home, work, 0, trials.DEVELOP):
        if not episodes:
            continue
        for cycle in ORDER:
            before = episodes if not cycle else list(reversed(episodes))
            rows = replay.launch(
                out, tag + "-" + str(cycle), codes[tag], [x["q"] for x in before], n
            )
            for x, y in zip(before, rows, strict=True):
                time = y.pop("cpu")
                require(digest(x) == digest(y), "timing changed response")
                stamps = [time[s] for s in trials.NODES if replay.hit(x, s)]
                require(
                    sorted(stamps) == stamps
                    and len(time) == len(stamps) + 1
                    and 0 < min(stamps + [time["total"]])
                    and max(stamps + [0]) <= time["total"],
                    "backwards CPU reading",
                )
                q = x["q"]
                result.append(
                    {
                        "level": q["level"],
                        "grid": q["grid"],
                        "seed": q["seed"],
                        "cycle": cycle,
                        "tag": tag,
                        "program": codes[tag],
                        "receipt": digest(x),
                        **{s: time.get(s, "") for s in (*trials.NODES, "total")},
                    }
                )
    save(out, "meter", result, compress=True)


def compare(meter, baseline, table):
    lookup = {
        r["receipt"]: r
        for r in baseline
        if int(r["seed"]) in trials.seeds(0, trials.DEVELOP)
    }
    observed = set()
    sums = defaultdict(lambda: [0, 0])
    for row in meter:
        k = row["receipt"]
        actual = lookup[k]
        run = int(row["cycle"])
        s = int(row["seed"])
        label = "A" if s < trials.PREFIXES[2] else "B"
        cost = int(row["total"])
        require(
            (k, run) not in observed
            and s == int(actual["seed"])
            and (int(row["level"]), row["grid"])
            == (int(actual["level"]), actual["grid"]),
            "invalid timing receipt",
        )
        observed.add((k, run))
        marks = [int(row[site]) for site in trials.NODES if row[site] != ""]
        require(
            all(bool(int(actual[site])) == (row[site] != "") for site in trials.NODES)
            and marks == sorted(marks)
            and min([cost, *marks]) > 0
            and max(marks + [0]) <= cost,
            "invalid visit",
        )
        for site in trials.NODES:
            for name in ("pilot", label):
                vals = sums[int(row["level"]), row["grid"], site, name, run]
                vals[0] += cost
                if row[site] != "":
                    vals[1] += cost - int(row[site])
    require(observed == {(r, t) for r in lookup for t in ORDER}, "missing time samples")
    result = []
    for row in table:
        if int(row["copies"]) == 1:
            continue
        parts = []
        n = int(row["copies"])
        for run in ORDER:
            total, later = sums[
                int(row["level"]), row["grid"], row["site"], row["group"], run
            ]
            parts.append(F(later, total))
        within = F(row["within"])
        between = F(row["between"])
        mean = sum(parts) / len(parts)
        expected = (
            (1 + (n - 1) * mean) * (between + within / n) / (between + within)
            if between + within
            else ""
        )
        result.append(
            {
                k: row[k]
                for k in ("level", "grid", "site", "group", "copies", "limitRatio")
            }
            | {"first": parts[0], "second": parts[1], "mean": mean, "ideal": expected}
        )
    return result


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
