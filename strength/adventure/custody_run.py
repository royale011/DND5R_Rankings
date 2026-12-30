"""Replay an observed collapse without selecting on later death saves."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_follow as c
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = c.f
POLICIES = ("quiet", "loose", "attempt", "trust", "willing", "signal", "delayed")


def patch(files):
    name = "adventure/ambush_turns.mjs"
    files["adventure/custody_rules.mjs"] = (f.HERE / "custody_rules.mjs").read_bytes()
    files[name] = (
        b"import * as kennelResponse from './custody_rules.mjs';\n" + files[name]
    )
    f.change(
        files,
        name,
        [
            (
                "    function assess(){",
                (f.HERE / "custody_turn.js.inc").read_text()
                + "    function assess(){\n      lastThreat();",
            ),
            (
                "if(crew.every(k=>hero(k).dead||hero(k).stable))endNow('down');",
                "if(!wave&&crew.every(k=>hero(k).dead||hero(k).stable))endNow('down');",
            ),
            (
                "          const who=tag(boundary.index);",
                "          serial++;const who=tag(boundary.index);",
            ),
            (
                "      const h=foes.indexOf(e);\n      if(h>=6)return observeGuard(orderSeats[h],rd);",
                """      const h=foes.indexOf(e);
      if(wave&&recallPack(orderSeats[h],false))return true;
      if(h>=6)return observeGuard(orderSeats[h],rd);""",
            ),
            (
                "        lunge(wolves[h-3],rd);",
                "        if(!holdBite(wolves[h-3]))lunge(wolves[h-3],rd);",
            ),
        ],
    )


def install(home, dest):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "outside only")
    out = dest / "programs"
    out.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(home, "links").items():
        root = home / "programs" / h
        verify_bundle(root, h)
        files = opened(root)
        patch(files)
        codes[k] = seal(out, files).name
    if not (dest / "links.gz").exists():
        record(dest, "links", codes)
    require(load(dest, "links") == codes, "changed response")
    return codes


def batches(home, arms):
    # Before any of the new interventions, all of the wolves are chained.
    for g in f.groups():
        if arms and g[0] not in arms:
            continue
        near = [
            x
            for x in c.events(home, g)
            if x["contact"] and c.v.op(x)["pack"]["released"]
        ]
        for phase in ("aid", "faces"):
            scope = [x for x in near if ("d4" in x["q"]) == (phase == "faces")]
            if scope:
                key = phase + "-" + ("main" if g[2] == "full" else str(g[3]))
                yield c.name(g) + "-" + phase, g, key, scope


def run(home, out, n, arms, limit=0):
    require(1 <= n <= 16 and set(arms) <= set(f.ROUTES) and limit >= 0, "limits")
    codes = install(home / "care", out)
    for tag, g, key, rows in batches(home, arms):
        if limit:
            rows = rows[:limit]
        quiet = c.launch(
            out,
            tag + "-quiet",
            codes[key],
            [dict(x["q"], custody="quiet") for x in rows],
            n,
        )
        changed = []
        for x, y in zip(rows, quiet, strict=True):
            op = c.v.op(y)
            if op["interruptions"]:
                changed.append(x)
            old = op.pop("interruptions")
            require(
                c.v.op(x) == op
                and x["crew"] == y["crew"]
                and x["cargo"] == y["cargo"]
                and x["delivered"] == y["delivered"],
                "replay differed before intervention",
            )
            op["interruptions"] = old
        print("at risk", tag, len(changed), len(rows), flush=True)
        if changed:
            qs = [dict(x["q"], custody=mode) for x in changed for mode in POLICIES[1:]]
            c.launch(out, tag + "-cases", codes[key], qs, n)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        sys.argv[5:],
        int(sys.argv[4]),
    )
