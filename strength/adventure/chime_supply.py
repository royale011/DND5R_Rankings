"""Same four adventurers. No daybreak in the cave; vary only attested starting inventory or who pays."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_knock as trial
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

SETTINGS = {"one": (1, 1, False), "none": (0, 1, False), "share": (0, 1, True), "spent": (2, 0, False)}


def edition(root, base):
    files = opened(trial.edition(root, base, "strict"))
    install(
        files,
        trial.POLICY,
        [
            ("function play(s,{forecast,", "function play(s,{share,forecast,"),
            ("export function expedition({forecast=", "export function expedition({share=false,forecast="),
            ("play(scene.player,{forecast,", "play(scene.player,{share,forecast,"),
            (
                "const slot=()=>['Wizard','Bard'].some",
                "const slot=()=>(share?['Bard','Wizard']:['Wizard','Bard']).some",
            ),
        ],
    )
    install(
        files,
        "adventure/chime_target.mjs",
        [
            (
                "  b.ops=",
                """  b.expenses=r.report.notes.filter(e=>e.kind==='expended')
     .map(e=>[e.at,e.id,e.claim,e.cost.rank??0,e.before,e.remaining]);
  b.ops=""",
            )
        ],
    )
    return seal(root, files)


def questions(k):
    charges, ready, share = SETTINGS[k]
    return [dict(q, share=share, rodCharges=charges, chimeUses=ready) for q in trial.questions("guarded")]


def run(root, out, n):
    require(
        1 <= n <= 16 and all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (root, out)),
        "external folders",
    )
    out.mkdir()
    parent = trial.suite.original.dismantle_edition.build(root)
    p = edition(root, parent)
    for k in SETTINGS:
        qs = questions(k)
        lines = jobs([*NODE, str(p / "adventure/chime_target.mjs")], qs, n, 4)
        rows = [json.loads(gzip.decompress(base64.b64decode(a, validate=True))) for a in lines]
        require([v["q"] for v in rows] == qs, "unpaired")
        (out / (k + ".gz")).write_bytes(gzip.compress(encode({"program": p.name, "trials": rows}), mtime=0))
        print(k, len(rows), sum(v["won"] for v in rows), digest(rows), flush=True)
        verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
