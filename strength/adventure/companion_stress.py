"""Follow-up checks at high, middle and low observations and on three fixed subjects."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import multiprocessing
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path

from . import companion_days as days
from . import companion_signals as signals
from . import companion_summary as summary
from .field_profiles import physical_set, require
from .live_pilot import ROOT, encode, sha, write

RECHECK = (76541201, 76148113)
TRAIN = 6237207
N, SCREEN = 256, 32
ACTORS = "tier-adventure-days/trial/actors.mjs"


def select(work):
    manifest = (work / "plan.json").read_bytes()
    plan = json.loads(manifest)
    signed = json.loads((work / "receipt.json").read_bytes())
    require(signed["plan"] == sha(manifest) and len(plan["cases"]) == signed["cases"], "incomplete plan")
    clusters = defaultdict(list)
    probes = defaultdict(set)
    digests = []
    for task in plan["cases"]:
        key, _, lv = task
        raw = gzip.decompress(days.row_path(work, task).read_bytes())
        digests.append(sha(raw))
        body = json.loads(raw)
        require(body["case"] == task and len(body["rows"]) == 20, "missing task")
        trials = defaultdict(list)
        for r in body["rows"]:
            trials[r["day"], r["team"]].append(r["declared"]["candidate"]["metrics"][0])
        require(len(trials) == 10, "partial observation")
        for (d, team), samples in trials.items():
            require(len(samples) == 2, "partial pair")
            k = (*task, d, team)
            score = sum(samples) / 2
            clusters[d, team].append((score, k))
            if lv in (3, 7, 11, 17) and key in ("Cleric", "Wizard", "Warlock"):
                probes[k].add("fixed")
    require(sha(encode(digests)) == signed["receipts"] and len(clusters) == 40, "different calibration")
    for seq in clusters.values():
        seq.sort()
        for label, ix in [("low", 0), ("median", len(seq) // 2), ("high", -1)]:
            probes[seq[ix][1]].add(label)
    return {key: sorted(labels) for key, labels in sorted(probes.items())}


@lru_cache(None)
def disabled(directory):
    # Remove ONLY the list indexed by adventure ID. Calendar actions, visible
    # windows, book permissions, training and the same paid builds remain.
    original = json.loads((directory / "function-engine.json").read_bytes())
    data = (directory / ACTORS).read_bytes()
    marker = b"wanted=priority[day]||[]"
    require(data.count(marker) == 2 and data.count(b"priority[day]") == 2, "recheck preparation seam")
    reduced = data.replace(marker, b"wanted=[]")
    identity = sha(encode({**original, ACTORS: sha(reduced)}))
    dest = directory.parent / ("no-list-" + identity)
    for filename, h in original.items():
        payload = (directory / filename).read_bytes()
        require(sha(payload) == h, "changed program before intervention")
        write(dest / filename, reduced if filename == ACTORS else payload)
    return dest


def score(r):
    c = r["candidate"]["metrics"]
    b = r["reference"]["metrics"]
    return (c[0], b[0], c[0] - b[0], c[1], c[2], c[3], c[4], c[5])


def execute(key, cards, work):
    task = key[:3]
    day, team = key[-2:]
    root, spec = days.inputs(days.CTX, *task, cards / str(task[2]) / "named", N, SCREEN)
    program = days.variant(root)
    sample = json.loads(gzip.decompress(days.row_path(work, task).read_bytes()))
    require((root.name, program.name) == (sample["parent"], sample["engine"]), "other simulator")
    before = [row for row in sample["rows"] if row["day"] == day and row["team"] == team]
    require(len(before) == 2, "not a tested pair")
    jobs = [
        dict(j, seed=RECHECK[i], train=TRAIN, helperMode="declared")
        for i, j in enumerate(j for j in spec["jobs"] if j["task"] == day and j["team"] == team)
    ]
    require(
        len(jobs) == 2 and not set((*RECHECK, TRAIN)) & {r[k] for r in before for k in ("seed", "train")},
        "reused selection seeds",
    )
    args = {**spec, "jobs": jobs}
    measured = {}
    for label, path in [("standard", program), ("noList", disabled(program))]:
        measured[label] = [
            days.extract(j, r, N, SCREEN) for j, r in zip(jobs, days.invoke(path, args), strict=True)
        ]
    if day in signals.WATCHED:
        extra = signals.decorate(program)
        audited = [days.extract(j, r, N, SCREEN) for j, r in zip(jobs, days.invoke(extra, args), strict=True)]
        measured["signals"] = signals.check_pair(measured["standard"], audited, N)
        measured["sensorProgram"] = extra.name
    info = dict(
        task=key,
        source=sha(days.packed(args).encode()),
        program=program.name,
        without=disabled(program).name,
        initial=[score(z["declared"]) for z in before],
        **measured,
    )
    return info


def means(seq):
    require(len(seq) == 2, "need both confirmations")
    return [(x + y) / 2 for x, y in zip(*seq, strict=True)]


def export(probes, measurements, out, work):
    stats = defaultdict(list)
    b = io.StringIO(newline="")
    wr = csv.writer(b, lineterminator="\n")
    wr.writerow(
        [
            "任务",
            "队伍",
            "身份",
            "成长路线",
            "等级",
            "抽取依据",
            "筛查完成度",
            "新样本完成度",
            "新样本普通替补",
            "新样本净增",
            "停用按天选法后完成度",
            "停用后替补",
            "停用后净增",
            "净增变化",
            "战斗",
            "非战斗",
            "第一目标",
            "第二目标",
            "两者",
        ]
    )
    for k, labels in probes.items():
        row = measurements[k]
        key, variant, lv, d, t = k
        init = means(row["initial"])
        new, none = (means([score(x) for x in row[q]]) for q in ("standard", "noList"))
        vals = [init[0], *new[:3], *none[:3], none[2] - new[2], *new[3:]]
        wr.writerow(
            [
                summary.day_code(d),
                "固定诗人队" if t == "bard" else "混合队",
                key,
                variant,
                lv,
                "+".join(labels),
                *[f"{x * 100:.5f}" for x in vals],
            ]
        )
        for label in labels:
            stats[label].append(vals)
    write(out / "probes.csv", b.getvalue().encode("utf-8-sig"))
    counts = {
        k: dict(
            cases=len(items),
            initialHigh=sum(v[0] >= 0.95 for v in items),
            newHigh=sum(v[1] >= 0.95 for v in items),
            allPassed=sum(v[1] == 1 for v in items),
            change=sum(abs(v[7]) > 1e-10 for v in items),
            atLeastPoint=sum(abs(v[7]) >= 0.01 - 1e-12 for v in items),
            maxAbsolute=max(abs(v[7]) for v in items),
        )
        for k, items in stats.items()
    }
    require(
        all(counts[k]["cases"] == 40 for k in ("high", "low", "median")) and counts["fixed"]["cases"] == 120,
        "day or team omitted",
    )
    evidence = []
    for k, labels in probes.items():
        if k[-2] in signals.WATCHED:
            values = measurements[k]
            evidence.append(
                dict(
                    case=k,
                    day=summary.day_code(k[-2]),
                    selection=labels,
                    samplesPerSeat=N * 2,
                    events=values["signals"],
                    engine=values["sensorProgram"],
                )
            )
    write(
        out / "observations.json",
        encode(dict(cases=evidence, program=sha(Path(signals.__file__).read_bytes()), rankingEligible=False)),
    )
    hashes = [sha(encode(measurements[k])) for k in probes]
    write(
        out / "rechecks.json",
        encode(
            dict(
                producer=sha(Path(__file__).read_bytes()),
                source=sha((work / "receipt.json").read_bytes()),
                unique=len(measurements),
                selection=sha(encode(list(probes.items()))),
                tests=counts,
                inputSeeds=RECHECK,
                screenSeed=TRAIN,
                samples=N,
                screen=SCREEN,
                receipts=sha(encode(hashes)),
                rankingEligible=False,
            )
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for f in ("work", "cards", "output"):
        p.add_argument("--" + f, required=True, type=Path)
    p.add_argument("--workers", type=int, default=1)
    opt = p.parse_args()
    out = opt.output.resolve()
    require(not out.exists() and not out.is_relative_to(ROOT), "use a fresh external directory")
    probes = select(opt.work)
    cpus = physical_set(opt.workers)
    out.mkdir(parents=True)
    results = {}
    with ProcessPoolExecutor(
        opt.workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=days.worker,
        initargs=(out, cpus),
    ) as pool:
        pending = {pool.submit(execute, k, opt.cards, opt.work): k for k in probes}
        for n, f in enumerate(as_completed(pending), 1):
            k = pending[f]
            results[k] = f.result()
            write(out / "raw" / (sha(encode(k)) + ".json"), encode(results[k]))
            if n % 20 == 0:
                print(n, len(probes), flush=True)
    export(probes, results, out, opt.work)


if __name__ == "__main__":
    main()
