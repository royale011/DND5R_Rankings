"""Replay the complete native timing panel locally and check sealed outputs.

The external directory holds transient editions only. No roster or score generator
consumes the throughput data. Use the reviewed 3A program and both departure paths.
"""

import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

from strength.adventure import capacity_report as report
from strength.adventure import cove_trials as cove
from strength.adventure import exit_trials as exit_day
from strength.adventure import formation_trials as ritual
from strength.adventure import gate_versions as gate
from strength.adventure import hearing_preparation as city
from strength.adventure import mission_replay as mission
from strength.adventure import road_reuse
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs


def packets(guided, root):
    def work(day):
        d = root / day
        d.mkdir()
        return d

    original = guided / "units" / road_reuse.parent.posts.PACKS["XMM"]
    requests = road_reuse.receipts(guided)
    base = work("road")
    fast = road_reuse.build(original, base)
    trial = base / road_reuse.checks.verify()[0]["trial"]
    driver = base / "control.mjs"
    driver.write_text(road_reuse.parent.posts.road_drivers.driver("field"))
    for k, folder in (("3A-first", trial), ("3A", fast)):
        yield (
            k,
            [([driver, folder, json.dumps(v["spec"])], None, None) for v in requests],
        )

    base = work("1E")
    editions = gate.issue(base)
    for arm in ("cleric", "reference"):
        path = gate.patch(editions[arm], base, arm, "XMM")
        yield (
            "1E-" + arm,
            [
                (
                    [
                        gate.SCRIPT,
                        path,
                        json.dumps(
                            [
                                {
                                    "seed": gate.CASES[n],
                                    "pace": p,
                                    "version": "XMM",
                                    "arm": arm,
                                }
                                for p in gate.PACES
                                for n in (2 * i, 2 * i + 1)
                            ]
                        ),
                    ],
                    None,
                    None,
                )
                for i in range(16)
            ],
        )

    path = city.hearing.build(work("2C"))
    verify_bundle(path, city.EDITION)
    yield "2C", [([city.SCRIPT, path, str(16 + i)], None, None) for i in range(16)]
    base = work("2D")
    path = cove.storm_cove_edition.build(base)
    verify_bundle(path, cove.ADDRESS)
    verify_bundle(base / cove.NATIVE, cove.NATIVE)
    cases = cove.cases()
    yield (
        "2D",
        [
            ([cove.NODE, path, encode(cases[4 * i : 4 * i + 4]).decode()], None, None)
            for i in range(16)
        ],
    )

    for day in ("3D", "4B"):
        path = mission.days.DAYS[day][0].build(work(day))
        verify_bundle(path, mission.plan.ADDRESSES[day])
        yield (
            day,
            [
                (
                    [mission.plan.PROGRAMS[day], day, path],
                    {
                        "day": day,
                        "cases": [
                            mission.plan.request(day, *z) for z in mission.batch(day, i)
                        ],
                    },
                    None,
                )
                for i in range(16)
            ],
        )
    bases = ritual.editions(work("3E"), "3E")
    yield (
        "3E",
        [
            ([ritual.CODE, "3E", *bases, json.dumps([req])], None, None)
            for req in list(ritual.inputs("3E"))[:16]
        ],
    )
    base = work("4D")
    workshop = exit_day.materialize(base)
    tasks = []
    for i, q in enumerate(list(exit_day.requests())[:16]):
        to = base / f"{i}.json.gz"
        path = workshop[exit_day.address(q)]
        tasks.append(
            (
                [
                    exit_day.SCRIPT,
                    path.as_posix(),
                    json.dumps([{**q, "where": to.as_posix()}]),
                ],
                None,
                to,
            )
        )
    yield "4D", tasks


def child(spec):
    argv, body, output = json.loads(spec)
    raw = subprocess.check_output(
        ["node", "--v8-pool-size=1", *argv],
        input=encode(body) if body else None,
        timeout=800,
    )
    v = (
        [json.loads(gzip.decompress(Path(output).read_bytes()))]
        if output
        else list(map(json.loads, raw.splitlines()))
    )
    print(digest(v))


def run(guided, root, n):
    require(
        not root.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16,
        "new external directory, physical workers only",
    )
    root = root.resolve()
    root.mkdir(parents=True)
    verified = json.loads(
        gzip.decompress((report.PUBLIC / "timing.json.gz").read_bytes())
    )["native"]["linux16"]
    for topic, tasks in packets(guided.resolve(), root):
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, "--child", json.dumps(t, default=str)],
                env={"CONTACT_CONTROL": "continue"},
                timeout=850,
            )
            for i, t in enumerate(tasks)
        ]
        t0 = time.perf_counter()
        checks = run_jobs(jobs, n)
        duration = time.perf_counter() - t0
        for r, x in zip(checks, verified[topic]["items"], strict=True):
            require(
                r.exitcode == 0
                and not r.timed_out
                and not r.error
                and r.stdout.decode().strip() == x["result"],
                "changed receipt "
                + topic
                + "/"
                + r.key
                + " "
                + r.stderr.decode(errors="replace")[-230:],
            )
        print(topic, len(checks), round(duration, 3), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        child(sys.argv[2])
    else:
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
