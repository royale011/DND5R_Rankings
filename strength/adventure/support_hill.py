"""3A: treat the received directions, checks, spell costs and receipt as distinct."""

import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import handoff_cask as prior
from . import road_drivers as driver
from . import road_focus
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PLANS = ("none", "remote", "stealth", "local", "trade", "both")


def build(root):
    old = prior.build(root, "probe")
    files = opened(old)
    key = "adventure/steading_turns.mjs"
    raw = files[key].decode()
    a = raw.index("    if(r.directions && process.env.STEADING_GUIDE")
    b = raw.index("    own(r,'Study barrel image'", a)
    c = raw.index("const q=check(r,'Investigation',15);", b)
    d = raw.index("      if(q.passed){mapUnveiled", c)
    change(
        files,
        key,
        [
            (
                "import {readFileSync}",
                "import {createHash as makeHash} from 'node:crypto';\nimport {readFileSync}",
            ),
            (
                " function check(r,skill,dc){",
                (HERE / "support_hill.js.inc").read_text()
                + "\n function check(r,skill,dc){",
            ),
            (raw[a:b], "    if(offerSupport(r,'barrel'))return true;\n"),
            (raw[c:d], "const q=backed(r,'Investigation',15);\n"),
            (
                "     own(r,'Hide',ref('Hide'),()=>{\n       const d=check(r,'Stealth',15);",
                """     if(boulder&&r.area==='camp'&&offerSupport(r,'camp'))return true;
     own(r,'Hide',ref('Hide'),()=>{
       const d=backed(r,'Stealth',15);""",
            ),
        ],
    )
    return seal(root / "units", files)


def schedule():
    for spec in road_focus.subjects():
        for arm in PLANS:
            yield spec, arm


def run(root, n, small=False, reverse=False):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    home = build(root)
    p = driver.materialize(root, "field")
    dest = root / "window"
    dest.mkdir(exist_ok=True)
    jobs = []
    specs = {}
    for spec, arm in schedule():
        stamp = digest([home.name, digest(p.read_text()), spec, arm])
        specs[stamp] = spec
        if not (dest / (stamp + ".json")).exists():
            jobs.append(
                Job(
                    stamp,
                    ["node", "--v8-pool-size=1", str(p), str(home), json.dumps(spec)],
                    env={
                        "D33_LATCH": "ordinary",
                        "SUPPORT_SEED": str(spec["q"]["seed"]),
                        "SUPPORT_WINDOW": arm,
                        "UV_THREADPOOL_SIZE": "1",
                        "CONTACT_CONTROL": "continue",
                    },
                    timeout=540,
                )
            )
    print(home.name, len(jobs), flush=True)
    if small:
        jobs = jobs[:6]
    if reverse:
        jobs.reverse()
    for i in range(0, len(jobs), n):
        pending = [
            j for j in jobs[i : i + n] if not (dest / (j.key + ".json")).exists()
        ]
        if not pending:
            continue
        for r in run_jobs(pending, n):
            require(
                not r.exitcode
                and not r.error
                and not r.timed_out
                and not r.stdout_truncated,
                r.stderr[:650],
            )
            v = json.loads(r.stdout)
            require(
                v["spec"] == specs[r.key] and not v["rankEligible"],
                "wrong initial state",
            )
            target = dest / (r.key + ".json")
            if target.exists():
                require(target.read_bytes() == encode(v), "different rerun")
            else:
                with target.open("xb") as f:
                    f.write(encode(v))
        print(i + len(jobs[i : i + n]), flush=True)
