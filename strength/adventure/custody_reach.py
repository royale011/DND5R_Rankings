"""Approach only a visible fallen enemy, then reassess the available action."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_run as core
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = core.f
c = core.c
MODES = ("approach", "call")


def walk(files):
    f.change(
        files,
        "adventure/custody_rules.mjs",
        [
            (
                "const choices = {",
                """const choices = {
  approach: {snap:true, cost:true, dice:1, approach:true},
  call: {snap:true, cue:true, approach:true},""",
            )
        ],
    )
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    function recallPack(r,immediate){",
                (f.HERE / "custody_walk.js.inc").read_text()
                + "    function recallPack(r,immediate){",
            ),
            (
                "      const start=pos(r);\n      const open=wave.",
                "      let start=pos(r);\n      const open=wave.",
            ),
            (
                """      const seen=kennelResponse.observable(start,open,dist,seeFrom);
      wave.guards.push({...atTurn(),start,immediate,seen:seen.map(w=>w.id)});
      if(!seen.length)return false;""",
                """      let seen=custodySight(start,open);
      let move=null;
      if(rule.approach&&!immediate&&!seen.length){
        move=crossWatch(r,open);
        start=pos(r);
        seen=custodySight(start,open);
      }
      wave.guards.push({...atTurn(),start,immediate,seen:seen.map(w=>w.id),move});
      if(!seen.length)return !!move;""",
            ),
            ("      return !!rule.cost;", "      return !!rule.cost||!!move;"),
        ],
    )


def bind(home, dest):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "external")
    target = dest / "programs"
    target.mkdir(parents=True, exist_ok=True)
    codes = {}
    for tag, h in load(home / "care", "links").items():
        loc = home / "care" / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        core.patch(files)
        walk(files)
        codes[tag] = seal(target, files).name
    if not (dest / "links.gz").exists():
        record(dest, "links", codes)
    require(load(dest, "links") == codes, "changed code")
    return codes


def cases(quiet):
    return [
        dict(x["q"], custody=mode)
        for x in quiet
        if c.v.op(x)["interruptions"]
        for mode in MODES
    ]


def run(home, root, n):
    require(1 <= n <= 16, "physical")
    out = root / "reach"
    codes = bind(home, out)
    for tag, g, key, rows in core.batches(home, ["split"]):
        quiet = load(root / "watch", tag + "-quiet")
        require(
            [dict(x["q"], custody="quiet") for x in rows] == [x["q"] for x in quiet],
            "missing prior",
        )
        qs = cases(quiet)
        if qs:
            c.launch(out, tag, codes[key], qs, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
