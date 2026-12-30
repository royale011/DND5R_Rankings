"""Check every still-active 2A party at 144 s, plus the same openings on the other grid."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_trials as trials
from .aftermath_scores import key
from .field_profiles import require
from .live_pilot import ROOT, encode, sha, write
from .validation import digest, verify_bundle

LIMIT = 480


def active(r):
    return (
        not r["finished"]
        and not r["gap"]
        and any(p[2] > 0 or not (p[3] or p[4]) for p in r["end"])
    )


def extend():
    s = trials.NODE.read_text()
    old = "  const r = playGiants(h, { until: q.until });"
    require(s.count(old) == 1, "changed 2A observer")
    return (
        s.replace(
            old,
            """  const early=playGiants(h,{until:q.until});
  const prior={at:early.at,tape:digest(h.referee.registry.history),team:state(h),
      here:early.state.pcs.map(p=>[p.id,...p.point,p.zone]),stop:early.state.stopReason};
  const follow=!early.state.done&&!early.coverage.material.length&&prior.team.some(t=>t[2]||!(t[3]||t[4]));
  while(follow&&h.player.inCombat()&&h.player.now()<480)h.player.wait(h.player.now()+1);
  const r=h.result();""",
        )
        .replace("    begin,", "    begin, prior,")
        .encode()
    )


def check(r, s):
    require(
        s["prior"]
        == {
            "at": r["now"],
            "tape": r["tape"],
            "team": r["end"],
            "here": r["loc"],
            "stop": r["stop"],
        }
        and r["begin"] == s["begin"]
        and 0 <= r["now"] <= s["now"] <= LIMIT,
        "different first session",
    )
    for k in ("events", "orders", "paid", "down"):
        require(s[k][: len(r[k])] == r[k], "prefix changed")
    require(active(r) or s["tape"] == r["tape"], "changed inactive match")


def run(root, workers):
    require(not root.resolve().is_relative_to(ROOT), "external run required")
    main = root / "2A"
    selected = set()
    for q in trials.plans("2A", False):
        row = trials.load(main / (digest(q) + ".json.gz"))
        if active(row["observation"]):
            selected.add(key(q))
    out = root / "follow"
    out.mkdir(exist_ok=True)
    script = out / "follow.mjs"
    if not script.exists():
        write(script, extend())
    require(script.read_bytes() == extend(), "different observer")
    jobs = []
    pending = []
    for q in trials.plans("2A", False):
        if key(q) not in selected:
            continue
        name = digest(q) + ".json.gz"
        original = trials.load(main / name)
        folder = root / "bases" / "giants" / original["edition"]
        verify_bundle(folder, folder.name)
        dest = out / name
        pending.append((q, original, dest))
        if not dest.exists():
            jobs.append(
                Job(
                    name,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(script),
                        str(folder),
                        "2A",
                        json.dumps([{**q, "where": str(dest)}]),
                    ],
                    timeout=240,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
    if jobs:
        for r in run_jobs(jobs, workers):
            require(
                not r.error and r.exitcode == 0 and not r.timed_out,
                "continuation failed " + r.stderr.decode(errors="replace")[-840:],
            )
    labels = {}
    for q, original, dest in pending:
        s = trials.load(dest)
        check(original["observation"], s["observation"])
        require(
            s["input"] == q and s["edition"] == original["edition"], "different run"
        )
        labels[digest(q)] = digest(s)
    if not (out / "checks.json").exists():
        write(out / "checks.json", encode({"cases": labels, "observer": sha(extend())}))
    print("matched", len(labels))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.root.resolve(), args.workers)
