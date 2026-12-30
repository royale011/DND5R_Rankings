"""Test the other outcome of every paid calming attempt, on the unaltered turn."""

import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import kennel_exact as ex
from .chain_catalog import require
from .continuity_edition import opened, seal
from .cordon_grants import roll
from .ritual_trials import load, record


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)

    def make(code):
        files = opened(root / "programs" / code)
        ex.scene.p.I.trial.ed.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "const d=dice(20,'H3','soothe',id,'first'),e=dice(20,'H3','soothe',id,'second');",
                    """const d=deal.calmingFace,e=d;
        need(d===1||d===20,'invalid check band');""",
                )
            ],
        )
        return seal(folder, files).name

    return {k: make(code) for k, code in load(root, "links").items()}


def candidates(base):
    return [x for x in base if ex.pack(x)["brave"]]


def branch(x):
    return dict(x["q"], calmingFace=1 if ex.pack(x)["quell"] else 20)


def verify(old, x, side):
    a = ex.pack(old)
    b = ex.pack(x)
    w = a["brave"]
    t = b["brave"]
    seed = old["q"]["seed"]
    require(
        w
        and t
        and x["q"] == branch(old)
        and a["quell"] != b["quell"]
        and [w["d"], w["e"]]
        == [roll(seed, 20, "post-entry", "H3", "soothe", w["id"], tag) for tag in ("first", "second")]
        and t == dict(w, d=x["q"]["calmingFace"], e=x["q"]["calmingFace"]),
        "wrong alternate",
    )
    l = ex.op(old)["log"]
    r = ex.op(x)["log"]
    idx = next(j for j, e in enumerate(l) if e["type"] == "soothe")
    require(
        l[:idx] == r[:idx] and r[idx]["type"] == "soothe" and x["look"] == old["look"], "postselected timing"
    )
    bonus = 3 if w["id"] == "cleric" else 2 if side == "ref" and w["id"] == "wizard" else 1
    require(bonus == w["mod"], "unknown profile")
    return F(6 + bonus, 20) ** 2


def run(root, out, n):
    codes = binding(root, out)
    require(1 <= n <= 16, "workers")
    for c in ex.scene.before.earlier.early.LOCATIONS:
        for s in ex.scene.p.I.SIDES:
            name = f"placate-{c}-{s}"
            rows = candidates(load(root, name))
            qs = [branch(x) for x in rows]
            if not (out / (name + ".gz")).exists():
                record(out, name, ex.play(out, codes, qs, s, n))
            for a, b in zip(rows, load(out, name), strict=True):
                verify(a, b, s)
            print(name, len(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
