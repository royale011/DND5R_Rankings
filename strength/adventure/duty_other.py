"""An opposing hearing result is an alternative, not a new observation."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_sound as trial
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle


def binding(parent, out):
    root = out / "programs"
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(parent, "links").items():
        loc = parent / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        trial.f.change(
            files,
            "adventure/ambush_turns.mjs",
            [("const heard=Math.max(...rolls)+3>=15;", "const heard=Math.max(...rolls)+3<15;")],
        )
        codes[k] = seal(root, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "earlier probe")
    return codes


def cues(x):
    return [e for e in trial.c.v.op(x)["log"] if e["type"] == "hear-aid"]


def run(home, root, n):
    require(1 <= n <= 16, "budget")
    out = root / "other"
    codes = binding(root / "sound", out)
    for name, g, code, baseline in trial.tasks(home):
        rows = [x for x in load(root / "sound", name) if cues(x)]
        data = trial.c.launch(out, name, codes[code], [x["q"] for x in rows], n)
        for x, y in zip(rows, data, strict=True):
            (e,) = cues(x)
            (f,) = cues(y)
            require(f == dict(e, heard=not e["heard"]), "different trigger")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
