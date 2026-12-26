"""Recover the posts at the exact break in contact. No facts flow back to a controller."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import mouth_runs as base
from .chain_catalog import require
from .ritual_trials import load
from .validation import verify_bundle

ARMS = base.CORE


def version(parent, root):
    verify_bundle(parent, parent.name)
    tool = base.base.cap.old.road.old
    files = tool.opened(parent)
    change = base.base.cap.change
    change(
        files,
        base.base.cap.COMBAT,
        [
            (
                "    let ordinal=0;",
                "    o.lastOrder?.(r,order.map(u=>u[0]));\n    let ordinal=0;",
            )
        ],
    )
    change(
        files,
        base.base.ARENA,
        [
            (
                "dispatch:{deathRoll,sceneInitiative:true,onTurn:hero,",
                "dispatch:{lastOrder:(r,ids)=>{observed.departureOrder={r,ids};},deathRoll,sceneInitiative:true,onTurn:hero,",
            ),
            (
                "      roomState.exit={at:frame?.now??null,order:",
                """      observed.lastLook={
        ord:frame.boundary.ordinal??-1,rd:frame.boundary.round,phase:frame.boundary.kind,sequence:observed.departureOrder??null,
        clock:frame.now,light:lightUntil(),
        upper:line.filter(t=>arrived.has(t)).map(t=>({id:t,xy:pc[indexOf(t)].slice(),dead:!!sheet(t).dead})),
        guards:activeEnemies().map(t=>({id:t.id,seat:16+room.indexOf(t),kind:t.name,
           hp:t.e.hp,speed:t.e.m.speed-(t.speedUntil===null?0:10),xy:t.xy.slice(),seenAttack:attacks.has(t.id)}))
      };
      roomState.exit={at:frame?.now??null,order:""",
            ),
        ],
    )
    change(
        files,
        base.base.cap.LOG,
        [
            (
                "return {q,turnLedger:turnLedger(t.day),",
                "return {q,lastLook:state.lastLook,turnLedger:turnLedger(t.day),",
            )
        ],
    )
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(root / "programs", files)


def cases(home, root):
    header = load(home, "verified")
    known = {}
    for item in header["records"]:
        if int(item["returner"]) and item["mode"] in ARMS:
            known.setdefault((item["group"], item["leaf"]), []).append(item["mode"])
    codes = {}
    for case in header["cases"]:
        g, k, h = case["group"], case["leaf"], case["version"]
        arms = known.pop((g, k), [])
        if not arms:
            continue
        if h not in codes:
            codes[h] = version(home / "programs" / h, root)
        folder = codes[h]
        dest = base.filename(root, g, folder, k)
        original = base.filename(home, g, home / "programs" / h, k)
        yield case, folder, original, dest, arms
    require(not known, "orphaned branch")


def run(home, root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    jobs = []
    for c, folder, path, dest, arms in cases(home, root):
        if dest.exists():
            continue
        dest.parent.mkdir(exist_ok=True, parents=True)
        original = json.loads(gzip.decompress(path.read_bytes()))
        q = {k: v for k, v in original[arms[0]]["q"].items() if k != "handcall"}
        args = {"file": str(dest), "q": q, "arms": arms}
        cmd = [
            *base.base.cap.runner.source.stone_days.NODE,
            str(folder / base.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([args]),
        ]
        jobs.append(
            Job(
                c["group"] + c["leaf"],
                cmd,
                timeout=420,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    print(len(jobs), "departures", flush=True)
    for i in range(0, len(jobs), 48):
        for job in run_jobs(jobs[i : i + 48], n):
            require(
                not job.error
                and not job.timed_out
                and job.exitcode == 0
                and not job.stdout_truncated,
                f"{job.key} {job.error} {job.stderr.decode(errors='replace')[:1450]}",
            )
        print(min(len(jobs), i + 48), len(jobs), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
