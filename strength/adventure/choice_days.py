"""Replay complete original day cards with paired replacements, separately from new adventures."""

import gzip
import json
import subprocess
import sys
from pathlib import Path

from ..physical_workers import Job, run_jobs
from ..storage import ROOT
from . import career_replay as old
from . import choice_catalog as routes
from .chain_catalog import require
from .live_pilot import sha

ENGINE = "30df4a90abcadb68d7663441b1a72ffca35b4201a888e21d1c4d84c616bfd5d6"
N = 256
HOLD = (78839039, 82455341)
FRESH = 1024


def driver(parent):
    # Add event receipts, leaving selection and settlement in the signed engine.
    root = parent / "engines" / ENGINE
    content = (root / "function_vector_driver.mjs").read_text()
    marker = "const value=old.apply(this,args);"
    require(content.count(marker) == 1, "payment hook moved")
    hook = """
    if(method==='pay' && value && this.vectorActor==='candidate'){
      world.sceneCount?.('observed/'+args[0]+'/'+args[1][0]);
    }"""
    path = root / "choices.mjs"
    path.write_text(content.replace(marker, marker + hook))
    return sha(path.read_bytes())


def base(parent, level, n, days):
    data = json.loads(gzip.decompress((parent / f"{level}.gz").read_bytes()))
    env = data["base"]
    require(data["engines"]["named"] == ENGINE, "reprice runtime")
    jobs = old.jobs(env, True)[:20]
    require(n in (N, FRESH), "unplanned number of openings")
    if n == FRESH:
        for j, job in enumerate(jobs):
            job["seed"] = HOLD[j % 2]
    if days:
        jobs = [j for j in jobs if j["task"] in days]
    require(jobs and all(j["days"] == [j["task"]] for j in jobs), "incorrect card boundaries")
    env.update(samples=n, jobs=jobs)
    return env


def solve(parent, env, who, p, world):
    profile = dict(p)
    relevant = set().union(
        *(profile[k] for k in ("known", "shortBook", "longBook", "ritual", "mastery", "free"))
    )
    for name in relevant - set(env["world"]["spells"]):
        env["world"]["spells"][name] = world["spells"][name]
    env["profiles"].append(profile)
    env["identities"]["candidate"] = who
    runner = parent / "engines" / ENGINE / "choices.mjs"
    try:
        proc = subprocess.run(
            ["node", "--v8-pool-size=1", str(runner)],
            input=old.encode(env),
            check=False,
            capture_output=True,
            timeout=600,
        )
    finally:
        env["profiles"].pop()
    require(not proc.returncode, proc.stderr.decode(errors="replace")[-900:])
    rows = []
    for j, r in zip(env["jobs"], json.loads(proc.stdout), strict=True):
        require(
            r["adventure_edition"] == old.revision.EDITION
            and r["samples"] == env["samples"]
            and r["seed"] == j["seed"]
            and not r["coverage_complete"],
            "unsupported measurement",
        )
        actors = r["seats"]
        mark = [j["task"], j["team"], j["seed"]]
        for k in j["seats"]:
            a = actors[k]
            require(
                a["policy"] == 0
                and len(a["metric_layout"]) == 1
                and a["metric_layout"][0] == {"day": j["task"], "offset": 0, "length": len(a["mean"])}
                and all(0 <= v <= 1 + 1e-8 for v in a["mean"][:6]),
                "wrong endpoint",
            )
            mark.append(a["mean"][:6])
        costs = {k: v for k, v in actors["candidate"]["costs"].items() if k.startswith("observed/")}
        require(not any(k.startswith("observed/Forcecage/") for k in costs), "check consumed dust")
        rows.append([*mark, costs])
    return rows


def level_run(parent, books, level, n=N, days=()):
    env = base(parent, level, n, days)
    cards = json.loads((books / f"{level}.json").read_bytes())
    require(set(cards) == {"/".join(k) for k in routes.careers()}, "wrong catalogue")
    world = routes.inputs.produce("Bard", level)["world"]
    cache = {}
    results = {}
    ref = None
    for name, r in sorted(cards.items()):
        k = tuple(name.split("/"))
        require(
            r["request"] == routes.request(k, level) and r["active"] == routes.digest(r["profile"]),
            "history drift",
        )
        address = k[0], r["active"]
        if address not in cache:
            cache[address] = solve(parent, env, k[0], r["profile"], world)
        rows = cache[address]
        peers = [x[4] for x in rows]
        if ref is None:
            ref = peers
        require(ref == peers, "different ordinary substitutes")
        results[name] = rows
    return {"level": level, "samples": n, "measured": len(cache), "evidence": results}


def build(parent, books, dest, workers, samples=N):
    require(
        not dest.resolve().is_relative_to(ROOT.resolve())
        and not parent.resolve().is_relative_to(ROOT.resolve())
        and 1 <= workers <= 16,
        "work outside project",
    )
    dest.mkdir()
    print(driver(parent), flush=True)
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.choice_days",
                "part",
                str(parent),
                str(books),
                str(dest),
                str(i),
                str(samples),
            ),
            timeout=1800,
        )
        for i in range(20, 0, -1)
    ]
    for r in run_jobs(jobs, workers):
        require(r.exitcode == 0 and not r.error and not r.timed_out, str(r.stderr[-880:]))
        print(r.key, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        parent, books, dest = map(Path, sys.argv[2:5])
        lv = int(sys.argv[5])
        (dest / f"{lv}.json").write_bytes(old.encode(level_run(parent, books, lv, int(sys.argv[6]))))
    else:
        build(*map(Path, sys.argv[1:4]), int(sys.argv[4]), *(int(i) for i in sys.argv[5:]))
