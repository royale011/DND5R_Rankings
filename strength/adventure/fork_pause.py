"""An optional protected stop between the perimeter and western passage."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_follow as c
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = c.f


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    root = out / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in load(parent, "links").items():
        before = parent / "programs" / h
        verify_bundle(before, h)
        files = opened(before)
        f.change(
            files,
            "adventure/ambush.mjs",
            [
                ("  function goWest(){", (f.HERE / "fork_stop.js.inc").read_text() + "  function goWest(){"),
                ("beforeDen,goWest,takeCover", "beforeDen,beforeWest,goWest,takeCover"),
                (
                    "    p.mark('west');",
                    "    p.mark('west');\n    if(p.beforeWest()&&!act('light'))return stop('no-light-after-pause');",
                ),
            ],
        )
        f.change(
            files,
            "adventure/rest.mjs",
            [
                (
                    "['junction','pit','h6','village'].includes(site)",
                    "['junction','pit','h6','village','trail-camp'].includes(site)",
                )
            ],
        )
        f.change(
            files,
            "adventure/well_practice.mjs",
            [("return {q,firstWest:", "return {q,bend:trip.bend??null,firstWest:")],
        )
        codes[key] = seal(root, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "new camp")
    return codes


def tasks(root, g):
    if g[0] == "split":
        return []
    return [x for x in c.events(root, g) if x.get("west")]


def run(root, n, arms):
    require(1 <= n <= 16 and set(arms) <= set(f.ROUTES), "invalid run")
    codes = binding(root / "care", root / "rest")
    for g in f.groups():
        arm, _case, side, level = g
        if arm == "split" or (arms and arm not in arms):
            continue
        rows = tasks(root, g)
        for group in ("aid", "faces"):
            qs = [dict(x["q"], pauseAtBend=True) for x in rows if ("d4" in x["q"]) == (group == "faces")]
            code = codes[group + "-" + ("main" if side == "full" else str(level))]
            c.launch(root / "rest", c.name(g) + "-" + group, code, qs, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
