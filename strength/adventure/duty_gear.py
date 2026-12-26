"""Keep the H2 clock until known, reachable gear is recovered. H4 remains separate."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_run as base
from . import fork_follow as follow
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = base.f


def build(files):
    f.change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "onApply:(ctx,{payload})=>{objectUse.set(ctx.actorId,payload.turn);}",
                """onApply:(ctx,{payload})=>{
       objectUse.set(ctx.actorId,payload.turn);
       (trip.picked??=[]).push({who:ctx.actorId,at:ctx.now,turn:payload.turn,zone:at(ctx.actorId),weapon:ctx.attempt.weapon});
     }""",
            )
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [("return {q,pickups,", "return {q,gears:trip.picked??[],pickups,")],
    )


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    target = out / "programs"
    target.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, k in load(root / "pick", "links").items():
        if not key.startswith("times-"):
            continue
        folder = root / "pick" / "programs" / k
        verify_bundle(folder, k)
        files = opened(folder)
        build(files)
        codes[key] = seal(target, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "new gear")
    return codes


def tasks(home):
    for g in f.groups():
        _arm, _case, s, l = g
        cohort = [x for x in follow.events(home, g) if x.get("west")]
        for phase in ("aid", "faces"):
            tag = follow.name(g) + "-" + phase
            key = "times-split-" + phase + "-" + ("main" if s == "full" else str(l))
            yield tag, g, key, [x for x in cohort if ("d4" in x["q"]) == (phase == "faces")]
    for tag, s, l, plan, key, cohort in base.old.tasks(home):
        if plan == "night":
            yield tag, ("night", "scout", s, l), "times-" + key, cohort


def during(x):
    at = x["exit"]["at"]
    return [
        r
        for r in x["gears"]
        if r["zone"] == "threshold" and at <= r["at"] <= (x.get("firstWest") or x["west"])["at"]
    ]


def double(x):
    items = during(x)
    return len({e["who"] for e in items}) < len(items)


def run(home, root, n, limit):
    require(1 <= n <= 16, "physical")
    dest = root / ("gear" if not limit else "gear-test")
    codes = binding(root, dest)
    for tag, g, key, rows in tasks(home):
        if limit and g[1] == "wade":
            continue
        source = rows if not limit else rows[:limit]
        if not source:
            if not (dest / (tag + ".gz")).exists():
                record(dest, tag, [])
            continue
        data = follow.launch(dest, tag, codes[key], [dict(x["q"], duty="plain") for x in source], n)
        print("gear", tag, len(data), sum(double(x) for x in data), flush=True)
        if limit and (dest / "split-scout-full-1-aid.gz").exists():
            return


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
