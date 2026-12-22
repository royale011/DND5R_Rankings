"""Paired reserve controls. Seeds, conditions and budgets are declared before appraisal."""

from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import slot_edition as ed
from .chain_catalog import require
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PLANS = ("bare", "spend", "last", "two", "protect", "press")
SAMPLES = {
    "1B": (("A", 33122201, 64), ("B", 34122201, 64)),
    "2A": (("A", 35122201, 24), ("B", 36122201, 24)),
}
PILOT = {"1B": (("trial", 7051741, 2),), "2A": (("trial", 61099001, 2),)}


def policies(day):
    return PLANS + (("shelter", "screen") if day == "2A" else ())


def driver():
    street = (
        ed.town.script()
        .decode()
        .split("async function run(q)")[0]
        .replace(
            "    begin, initialHP,",
            "    budget:h.referee.registry.costs(), begin, initialHP,",
        )
    )
    first = (HERE / "seagrow_blackout.mjs").read_text()
    snippet = first[
        first.index("  const { key, seed, geometry, policy, armor }") : first.index(
            "  if (aftermath === 'archive')"
        )
    ]
    snippet = snippet.replace(
        "drivers[key];", "await load('adventure/fungi');"
    ).replace(
        "  const r = playFungi",
        """  const initial=t.day.party.map(a=>[a.p.cls,a.hp,a.slots.slice(),[...a.prepared].sort()]);
  const r = playFungi""",
    )
    return (
        street
        + """\nconst stamp=digest;
async function runCave(c){
  const aftermath=c.after,reroll=false;
"""
        + snippet
        + (HERE / "slot_cave_report.js.inc").read_text()
        + "\n}\n"
        + (HERE / "slot_driver.js.inc").read_text()
    ).encode()


def queries(day, pilot=False):
    for panel, start, count in (PILOT if pilot else SAMPLES)[day]:
        for seed in range(start, start + count):
            if day == "1B":
                for geometry, policy in product(("deep", "near"), ("rush", "sweep")):
                    for role, armor in (
                        ("reference", False),
                        ("regular", False),
                        ("regular", True),
                        ("translation", False),
                        ("translation", True),
                    ):
                        yield {
                            "day": day,
                            "block": panel,
                            "seed": seed,
                            "key": role,
                            "geometry": geometry,
                            "policy": policy,
                            "armor": armor,
                            "after": "fuel",
                        }
            elif day == "2A":
                for mode, ctrl in product(ed.town.MODES, (False, True)):
                    yield {
                        "day": day,
                        "block": panel,
                        "seed": seed,
                        "mode": mode,
                        "control": ctrl,
                        "style": "regular",
                        "plan": "aid",
                        "until": 144,
                        "priority": "reference" if ctrl else "party",
                    }
            else:
                raise ValueError(day)


def actor(q):
    return (
        q["key"]
        if q["day"] == "1B"
        else q["mode"] + "-" + ("ref" if q["control"] else "party")
    )


def workpath(base, day, pilot):
    return base / ("pilot" if pilot else "runs") / day


def readout(work, q):
    raw = json.loads(gzip.decompress((work / (digest(q) + ".gz")).read_bytes()))
    require(raw["input"] == q and raw["rankEligible"] is False, "changed request")
    return raw


def run(folder, day, n, pilot, *, historical=False):
    require(
        not folder.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "isolated physical workers",
    )
    dest = workpath(folder, day, pilot)
    dest.mkdir(exist_ok=True, parents=True)
    script = dest / "runner.mjs"
    programs = folder / "engines" / day
    require(not historical or day == "2A", "only Triboar has a retired batch")
    codes = ed.build(folder, day, historical=historical)
    if not script.exists():
        script.write_bytes(driver())
    require(script.read_bytes() == driver(), "different driver")
    for _, code in codes.values():
        verify_bundle(programs / code, code)
    inputs = list(queries(day, pilot))
    batches = []
    for key in codes:
        batch = [t for t in inputs if actor(t) == key]
        size = 1 if day == "2A" else 6
        for j in range(0, len(batch), size):
            batches.append((j, key, batch[j : j + size]))

    def launch(task):
        _, key, qs = task
        pid = codes[key][1]
        ask = []
        for t in qs:
            name = dest / (digest(t) + ".gz")
            if name.exists():
                require(readout(dest, t)["edition"] == pid, "obsolete output")
            else:
                ask.append(dict(t, where=str(name) + ".raw"))
        if ask:
            cmd = [
                "node",
                "--v8-pool-size=1",
                str(script),
                str(programs / pid),
                day,
                json.dumps(ask),
            ]
            env = dict(
                os.environ,
                DRAW_RULE="separate",
                DRAW_CHECK="clean",
                UV_THREADPOOL_SIZE="1",
            )
            done = subprocess.run(
                cmd, timeout=500, env=env, check=False, capture_output=True
            )
            if done.returncode:
                raise ValueError((qs[0], done.stderr.decode()[:1920]))
            for q in ask:
                src = Path(q["where"])
                src.rename(src.with_suffix(""))
        return len(qs)

    counter = 0
    with ThreadPoolExecutor(max_workers=n) as pool:
        jobs = [pool.submit(launch, b) for b in sorted(batches)]
        for f in as_completed(jobs):
            try:
                counter += f.result()
            except Exception:
                for job in jobs:
                    job.cancel()
                raise
            if counter % (12 if day == "2A" else 120) == 0:
                print(day, counter, len(inputs), flush=True)
    print("finished", day, counter, len(inputs), flush=True)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        sys.argv[2],
        int(sys.argv[3]),
        "pilot" in sys.argv,
        historical="historic" in sys.argv,
    )
