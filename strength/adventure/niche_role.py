"""Try the trained scout before the first climb, including every failed approach."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import niche_play as entry
from .chain_catalog import require
from .ritual_trials import load
from .validation import verify_bundle

PLANS = (("listen", "regular"), ("embers", "regular"), ("embers", "press"))


def line(x):
    return next((v for v in x["trace"] if v["type"] == "lineup"), None)


def eligible(x):
    start = line(x)
    return bool(
        start
        and start["kind"] == "Light"
        and start["head"] != "rogue"
        and "rogue" in start["order"]
    )


def choose(home):
    sample = entry.panel()
    for label, path, phase, group in entry.prior.original(home):
        items = {
            k: x for k, x in group.items() if x["q"]["seed"] in sample and eligible(x)
        }
        if items:
            yield label, path, phase, items


def assemble(path, phase, root):
    old = entry.cap.old.road.old
    h = load(path, "links")[phase]
    base = path / "programs" / h
    verify_bundle(base, h)
    files = old.opened(base)
    entry.inject(files)
    # Move only one member, before the lamp is handed over. Leave the
    # members behind them in their established relative order. No change
    # to the return line, H2, H4 or the earlier H6 negotiation.
    entry.cap.change(
        files,
        entry.BOOK,
        [
            (
                "      const order=npc.marchOrder();",
                """      const order=npc.marchOrder();
      if(deal.nicheLead==='rogue'&&order.includes('rogue')&&held('rogue-tinderbox')==='rogue'){
        order.splice(order.indexOf('rogue'),1);order.unshift('rogue');
      }""",
            )
        ],
    )
    entry.cap.change(
        files,
        entry.cap.LOG,
        [
            (
                "    for(const [mode,policy] of arms){",
                """    // A different plan is unreachable when the approach stopped.
    const reached=result.trace.some(t=>t.type==='breach');
    for(const [mode,policy] of (reached?arms:[])){""",
            )
        ],
    )
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return old.seal(root / "programs", files)


def run(home, root, workers):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= workers <= 16,
        "external only",
    )
    jobs = []
    for label, path, phase, people in choose(home):
        program = assemble(path, phase, root)
        args = [
            *entry.cap.runner.source.stone_days.NODE,
            str(program / entry.cap.runner.source.HARNESS),
            str(program),
            "event",
        ]
        for k, x in people.items():
            file = entry.address(root, program, k)
            file.parent.mkdir(exist_ok=True, parents=True)
            if file.exists():
                continue
            spec = {
                "q": dict(x["q"], nicheLead="rogue"),
                "file": str(file),
                "baseline": True,
                "arms": PLANS,
            }
            jobs.append(
                Job(
                    k,
                    [*args, json.dumps([spec])],
                    timeout=360,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        print(label, len(people), len(jobs), flush=True)
    for i in range(0, len(jobs), 144):
        for j in run_jobs(jobs[i : i + 144], workers):
            require(
                j.exitcode == 0
                and not j.timed_out
                and not j.error
                and not j.stdout_truncated,
                f"{j.key} {j.error} {j.stderr.decode(errors='replace')[:1700]}",
            )
        print("rotation", min(len(jobs), i + 144), "/", len(jobs), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
