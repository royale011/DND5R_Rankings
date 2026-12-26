"""Replay only distinct terminal situations in the sealed Triboar packet."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import (
    raiders_aid_move,
    raiders_duty,
    raiders_groups,
    raiders_report,
    raiders_wake,
    raiders_walk,
    slot_trials,
)
from .chain_catalog import require
from .validation import digest, verify_bundle

DRIVERS = {
    "s0": raiders_duty,
    "s1": raiders_groups,
    "s2": raiders_groups,
    "s3": raiders_walk,
    "s5": raiders_aid_move,
}
TRIALS = {
    name: (key, tag)
    for key, (_, tags, names) in raiders_report.LAYOUT.items()
    for name, tag in zip(names, tags, strict=True)
}


def task_id(row):
    return row["grid"], row["side"], int(row["seed"])


def reference(row):
    arm = row["trial"]
    if row["side"] == "ref":
        arm = {
            "advance": "orders",
            "advance_chase": "chase_units",
            "advance_line": "line",
        }.get(arm, arm)
    return TRIALS[arm]


def eligible(row):
    return (
        row["trial"] != "previous"
        and not row["standing"]
        and (
            "S" in row["partyStatus"]
            or "H" in row["partyStatus"]
            or int(row["residentOpen"]) > 0
        )
    )


def key(row):
    return digest([*task_id(row), row["actionStamp"]])


def observed_driver(stage):
    original = DRIVERS[stage].driver()
    require(stage != "s5", "s5 already includes patients")
    fields = (
        raiders_wake.observer().split("    last:{", 1)[1].split("    unitRolls:", 1)[0]
    )
    anchor = "    extended, decisions:"
    require(original.count(anchor) == 1, "observer changed")
    return original.replace(anchor, "    last:{" + fields + anchor)


def population(raw):
    require(not raw.resolve().is_relative_to(ROOT.resolve()), "external input")
    raiders_report.verify()
    byid = {
        (q["mode"], "ref" if q["control"] else "party", q["seed"]): q
        for q in slot_trials.queries("2A")
    }
    table = raiders_report.rows("battles")
    checked = set()
    seen = {}
    for stage, lib in DRIVERS.items():
        require(
            (raw / stage / "raid.mjs").read_text() == lib.driver(),
            "stale capture script",
        )
    require(
        (raw / "s4/raid.mjs").read_text() == raiders_wake.observer(),
        "different recovery observer",
    )
    for t in table:
        if not eligible(t):
            continue
        stage, tag = reference(t)
        q = byid[task_id(t)]
        program = raw / stage / "programs" / t["program"]
        if program not in checked:
            verify_bundle(program, program.name)
            checked.add(program)
        existing = "s5" if stage == "s5" else ""
        if (
            stage == "s1"
            and tag == "pass/same"
            and (raw / "s4/results" / t["program"] / (digest(q) + ".gz")).is_file()
        ):
            existing = "s4"
        stamp = key(t)
        item = (q, t, stage, tag, program, existing)
        if stamp not in seen or existing:
            seen[stamp] = item
    return table, byid, seen


def path(raw, out, name, item):
    q, t, _stage, _tag, _, origin = item
    if origin:
        return raw / origin / "results" / t["program"] / (digest(q) + ".gz")
    return out / (name + ".gz")


def readout(raw, out, name, item):
    q, t, stage, tag, _, origin = item
    data = json.loads(gzip.decompress(path(raw, out, name, item).read_bytes()))
    require(
        data["input"] == q and data["rankEligible"] is False, "different deployment"
    )
    if not origin:
        require(list(data["choices"]) == [tag], "unexpected profile")
    x = data["choices"][tag]
    require(x["tape"] == t["actionStamp"], "early difference")
    if stage == "s5":
        require(digest(x) == t["trace"], "different last turn")
    last = x.pop("last")
    if stage != "s5":
        require(digest(x) == t["trace"], "different last turn")
    return x, last


def run(raw, out, n, limit=0):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workers",
    )
    out.mkdir(parents=True, exist_ok=True)
    table, _, seen = population(raw)
    jobs = []
    for name, item in sorted(seen.items()):
        q, _t, stage, tag, program, origin = item
        dest = path(raw, out, name, item)
        if origin:
            continue
        file = out / (stage + ".mjs")
        if not file.exists():
            file.write_text(observed_driver(stage))
        require(file.read_text() == observed_driver(stage), "changed observer")
        if dest.exists():
            readout(raw, out, name, item)
            continue
        args = {"input": q, "where": str(dest), "policies": [tag]}
        jobs.append(
            Job(
                name,
                [
                    "node",
                    "--v8-pool-size=1",
                    str(file),
                    str(program),
                    "2A",
                    json.dumps([args]),
                ],
                timeout=360,
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                },
            )
        )
    print(
        "eligible, distinct, to run",
        sum(eligible(r) for r in table),
        len(seen),
        len(jobs),
        flush=True,
    )
    if limit:
        jobs = jobs[:limit]
    for i in range(0, len(jobs), 64):
        for v in run_jobs(jobs[i : i + 64], n):
            require(
                not v.error
                and not v.exitcode
                and not v.timed_out
                and not v.stdout_truncated,
                str((v.key, v.stderr.decode(errors="replace")[:1320])),
            )
            readout(raw, out, v.key, seen[v.key])
        print(min(i + 64, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        *(map(int, sys.argv[4:])),
    )
