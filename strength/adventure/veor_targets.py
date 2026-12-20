"""One sensitivity check. Reverse only the Wizard/Bard tie, keeping initiative fixed."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import veor_trials as trial
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

SAMPLE = ("plain", "change", "knock", "five", "warn", "parallel", "sight", "cover", "guarded")
TARGET = """    const nearest=ids.filter(id=>see(id)&&pc(id).hp>0).sort((a,b)=>range(a)-range(b));
    let target=nearest[0];
    if(target==='Wizard'&&nearest[1]==='Bard'&&range(target)===range('Bard')){
      note('equal-distance',{round,feet:range(target),formerly:target,now:'Bard'});
      target='Bard';
    }"""


def alternate(root, program):
    files = opened(root / program)
    before = "    const target=ids.filter(id=>see(id)&&pc(id).hp>0).sort((a,b)=>range(a)-range(b))[0];"
    install(files, trial.base.NPC, [(before, TARGET)])
    install(
        files,
        "adventure/chime_target.mjs",
        [
            ("      start:first.at,", "      ties:seen.filter(e=>e.kind==='equal-distance'),start:first.at,"),
        ],
    )
    return seal(root, files)


def public_rows(key, work):
    # Take only actual entrants, but replay their full itineraries.
    raw = json.loads(gzip.decompress((work / (key + ".gz")).read_bytes()))
    left, right = raw["runs"]
    require(
        [r["q"] for r in right] == trial.questions(key)
        and [(r["q"], r["entered"]) for r in right] == [(r["q"], r["entered"]) for r in left],
        "different starting point",
    )
    return raw["programs"][1], [r for r in right if r["entered"]]


def run(work, n):
    require(
        1 <= n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external work and physical cores"
    )
    root = work / "assembled"
    out = work / "sensitivity"
    out.mkdir()
    for key in SAMPLE:
        source, rows = public_rows(key, work)
        program = alternate(root, source)
        changed = trial.execute(program, [x["q"] for x in rows], n)
        payload = {"program": program.name, "pairedWith": digest(rows), "rows": changed}
        (out / (key + ".gz")).write_bytes(gzip.compress(encode(payload), compresslevel=3, mtime=0))
        print(key, len(rows), sum(bool(x["risk"]["ties"]) for x in changed), digest(payload), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
