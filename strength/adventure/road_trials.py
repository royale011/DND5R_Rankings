"""Matched 3A trials. Different kinds of knowledge are conditions, not odds."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_report, road_edition
from .captive_report import data
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

SCRIPT = "run"
INFORMATION = {
    "briefed": {"map": False, "local": True, "ask": True},
    "unknown": {"map": False, "local": False, "ask": True},
    "map": {"map": True, "local": False, "ask": False},
    "silent": {"map": False, "local": True, "ask": False},
    "language": {"map": False, "local": True, "ask": True, "shared": False},
}


def originals():
    past = formation_report.PUBLIC
    return [
        json.loads(v["record"])
        for v in data(past / formation_report.FILES[0])
        if v["folder"] == "march"
    ]


def fresh(q, kind, plan=None):
    # No actual route in the player brief. Plan and geography do not depend
    # on whether the referee runs a split or a common departure.
    return dict(
        plan=plan or q.get("map", "posts"), case=kind, info=INFORMATION[kind], q=q
    )


def subjects():
    for old in originals():
        q = old["q"]
        yield fresh(q, "briefed" if "map" in q else "unknown")
        if q["seed"] in (27122304, 28122304):
            if "map" in q:
                yield fresh(q, "map")
            else:
                yield fresh(q, "silent")
                yield fresh(q, "language")


def compare(value, old):
    require(
        old["q"] == value["spec"]["q"]
        and value["rankEligible"] is False
        and old["prefix"] == value["prefix"],
        "changed first watch",
    )
    now = value["report"]
    ref = old["summary"]
    for name in ["history", "at", "forces", "actors", "receipt", "gaps"]:
        require(now[name] == ref[name], "changed " + name)
    require(
        [t["id"] for t in value["moves"]] == [z["id"] for z in ref["orders"]],
        "changed deployment",
    )


def execute(root, n, code, script, folder, conditions, limit=0):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external physical workers only",
    )
    verify_bundle(code, code.name)
    dest = root / folder
    dest.mkdir(parents=True, exist_ok=True)
    from .road_drivers import materialize

    script = materialize(root, script)
    runner = digest(script.read_text())
    keys = {}
    for spec in conditions:
        tag = digest(spec)
        require(tag not in keys, "duplicate")
        keys[tag] = spec
    jobs = []
    for tag, s in keys.items():
        path = dest / (tag + ".json")
        if path.exists():
            v = json.loads(path.read_bytes())
            require(
                v["spec"] == s
                and v["program"] == code.name
                and v["runner"] == runner
                and v["rankEligible"] is False,
                "old output",
            )
            continue
        jobs.append(
            Job(
                tag,
                ["node", "--v8-pool-size=1", str(script), str(code), json.dumps(s)],
                timeout=600,
                env={"CONTACT_CONTROL": "continue", "UV_THREADPOOL_SIZE": "1"},
            )
        )
    if limit:
        jobs = jobs[:limit]
    print(folder, len(jobs), "pending", code.name, flush=True)
    for i in range(0, len(jobs), n):
        failures = []
        for v in run_jobs(jobs[i : i + n], n):
            if v.error or v.exitcode or v.timed_out or v.stdout_truncated:
                failures.append(
                    [
                        v.key,
                        v.error,
                        v.exitcode,
                        v.timed_out,
                        v.stdout_truncated,
                        v.stderr.decode(errors="replace")[:740],
                    ]
                )
                continue
            packet = json.loads(v.stdout)
            require(
                packet["spec"] == keys[v.key] and packet["rankEligible"] is False,
                "wrong case",
            )
            with (dest / (v.key + ".json")).open("xb") as file:
                file.write(encode(packet | dict(program=code.name, runner=runner)))
        print(folder, i + n, "finished batch", failures[:1], flush=True)
        require(not failures, str(failures[:1]))


def run(root, n, limit):
    past = {digest(t["q"]): t for t in originals()}
    code = road_edition.program(root, road_edition.source(root))
    initial = list(subjects())
    initial.sort(
        key=lambda v: (
            bool(past[digest(v["q"])]["summary"]["receipt"]),
            v["case"] != "briefed",
        )
    )
    execute(root, n, code, SCRIPT, "roads", initial, limit)
    for s in initial:
        f = root / "roads" / (digest(s) + ".json")
        if limit and not f.exists():
            continue
        compare(json.loads(f.read_bytes()), past[digest(s["q"])])


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]) if len(sys.argv) > 3 else 0,
    )
