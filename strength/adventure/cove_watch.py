"""Run the approach on the paid fire-and-rest engine, stopping at contact."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import backup_paths as source
from . import backup_scout as scout
from . import stone_days as driver
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NAMES = (
    "cove_attention.mjs",
    "cove_west.mjs",
    "cove_west_run.mjs",
    "cove_routes.mjs",
    "cove_routes.json",
)


def build(base, work, uid, native):
    clone(base, work, native)
    files = {n: (base / uid / n).read_bytes() for n in verify_bundle(base / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in NAMES})
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "import {layout,checkpoint",
                "import {westMap} from './cove_west.mjs';\nimport {layout,checkpoint",
            ),
            (
                "paths.push(...passages);layout(coords,paths);",
                "paths.push(...passages);westMap(coords,paths);",
            ),
        ],
    )
    text = files["storm_cove_policy.mjs"]
    seam = b"  if(!travel('cove'))return end();"
    require(text.count(seam) == 1, "changed approach")
    files["storm_cove_policy.mjs"] = (
        text.split(seam)[0] + seam + b"\n  return end();\n}\n"
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "import {bindContest}",
                "import {westRoom,westCost,lane as westLane} from './cove_west.mjs';\nimport {bindContest}",
            ),
            (
                "const fare=(from,to,t)=>",
                "const fare=(from,to,t)=>westCost(from,to,t.diagonal??0)??",
            ),
            ("(!day||day.edge(e))", "(!day||day.edge(e))&&west.valid(e)"),
            (
                "'install','open-door','open-passage'",
                "'install','open-door','open-passage','west-open'",
            ),
            (
                "  function notice(id,zone){",
                "  function notice(id,zone){\n    if(westLane.includes(zone))return;",
            ),
            (
                "  const entities=[piece",
                """  let cause=null;
  const west=westRoom({seed,mode:situation.west,member,at,able,clock,action,operation,channelFree,leaseFor,objectChannels,clean,hidden,
    guards:b6Guards.map(g=>({...g,passive:rules[g.kind].row.passive})),alarm:()=>cause,
    stop:zone=>{cause=zone;alarm=true;missing('Contact at '+zone+'; continuation unknown');},opened:()=>doorOpen});
  const entities=[piece""",
            ),
            (
                "adapters:[...league.adapters,walk",
                "adapters:[...west.adapters,...league.adapters,walk",
            ),
            (
                "day?.reach.after(session);notice(id,at(id));",
                "day?.reach.after(session);west.commit(id,d,actionId);notice(id,at(id));",
            ),
            (
                "      if(able(id)){\n        const budget",
                "      west.begin(id);\n      if(able(id)&&!alarm){\n        const budget",
            ),
            (
                "Object.freeze({party,session,league,pauseAttempts",
                "Object.freeze({party,session,league,west,pauseAttempts",
            ),
        ],
    )
    return seal(work, files)


def parents():
    versions = json.loads((source.PUBLIC / "casts.json").read_bytes())
    for (mode, ref, _, native, jobs), (uid, files, _) in zip(
        scout.groups(), versions, strict=True
    ):
        require(uid == digest(files), "parent files")
        yield mode, ref, uid, native, jobs[0]


def query(
    template,
    seed,
    table,
    veil=False,
    dash=False,
    screen=False,
    pause=False,
    hide=2,
    picks=32,
):
    q = deepcopy(template)
    w = q["world"]
    w["seed"] = seed
    w["situation"]["west"] = {"table": table, "veil": veil, "screen": screen}
    q["label"] = table
    q["policy"].pop("detour")
    q["policy"].update(
        veil=veil, dash=dash, pause=pause, hideLimit=hide, pickLimit=picks
    )
    return q


SAMPLES = (195731001, 195732001)
SIZE = 32
SUBSETS = [
    ("usual", False, False, False, False),
    ("usual", True, False, False, False),
    ("strict", False, False, False, False),
    ("strict", True, False, False, False),
    ("absorbed", False, False, False, False),
    ("absorbed", True, False, False, False),
    ("passive", False, False, False, False),
    ("usual", False, False, False, True),
    ("usual", False, True, False, False),
    ("usual", False, True, False, True),
    ("listen", False, False, False, False),
    ("wider", False, False, False, True),
    ("usual", True, False, False, True),
    ("usual", False, False, True, True),
]


def schedule(probe=False):
    for m, ref, uid, native, template in parents():
        jobs = []
        for start in ((89251101,) if probe else SAMPLES):
            for seed in range(start, start + (1 if probe else SIZE)):
                for v in SUBSETS:
                    jobs.append(query(template, seed, *v))
        yield m, ref, uid, native, jobs


def protocol(probe):
    return {
        "pilot": probe,
        "rankEligible": False,
        "source": sha((source.PUBLIC / "summary.json").read_bytes()),
        "programs": {
            n: sha((HERE / n).read_bytes()) for n in (*NAMES, "cove_watch.py")
        },
        "trials": [
            [m, ref, uid, native, digest(jobs)]
            for m, ref, uid, native, jobs in schedule(probe)
        ],
    }


def run(base, work, workers, probe=False):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(base)
        and not (work / "complete.json").exists(),
        "new outside location",
    )
    work.mkdir(parents=True, exist_ok=True)
    spec = protocol(probe)
    if not (work / "plan.json").exists():
        write(work / "plan.json", encode(spec))
    require((work / "plan.json").read_bytes() == encode(spec), "changed protocol")
    runs = []
    for m, ref, uid, native, jobs in schedule(probe):
        home = build(base, work, uid, native)
        pins = []
        for i in range(0, len(jobs), 56):
            batch = jobs[i : i + 56]
            path = work / f"{home.name}-{i}.json"
            if not path.exists():
                group = driver.jobs(
                    [*driver.NODE, str(home / "cove_west_run.mjs")], batch, workers, 1
                )
                write(path, encode([digest(batch), digest(group), group]))
            x, y, group = json.loads(path.read_bytes())
            require(
                len(group) == len(batch) and x == digest(batch) and y == digest(group),
                "different results",
            )
            pins.append([x, y])
            print(m, ref, i + len(batch), flush=True)
        verify_bundle(home, home.name)
        runs.append([m, ref, home.name, pins])
    write(work / "complete.json", encode([digest(spec), runs]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    o = p.parse_args()
    run(o.base.resolve(), o.work.resolve(), o.workers, o.pilot)
