"""A safe location does not move an unconscious ally to it."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_run as visit
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = visit.f


def patch(files):
    book = "adventure/ambush.mjs"
    files["adventure/duty_pairs.mjs"] = (visit.HERE / "duty_pairs.mjs").read_bytes()
    files[book] = b"import {partners} from './duty_pairs.mjs';\n" + files[book]
    f.change(
        files,
        book,
        [
            (
                "  function checkMouth(){",
                (visit.HERE / "duty_move.js.inc").read_text() + "  function checkMouth(){",
            ),
            ("prepareTrail,checkMouth,meet", "prepareTrail,checkMouth,movePatients,meet"),
            (
                "      const knocked=new Set(all.filter(ableView)",
                """      if(p.movePatients?.())continue;
      const knocked=new Set(all.filter(ableView)""",
            ),
            ("  const edges=[", "  const edges=[['trail-camp','junction',5*5280-120],"),
            (
                "  function destinations(o){const z=o.visible.at;",
                """  function destinations(o){const z=o.visible.at;
    if(!travel&&!unresolvedPosition&&z==='trail-camp'&&trip.retiring?.at&&!trip.west)return [{to:'junction'}];""",
            ),
            (
                "    marchTime+=delta;",
                """    if(from==='trail-camp'&&to==='junction')delta=seconds+trip.retiring.cost;
    marchTime+=delta;""",
            ),
            (
                "const seconds=to==='village'||from==='village'?4*H:",
                "const seconds=from==='trail-camp'&&to==='junction'?Math.ceil(feet/4.4):to==='village'||from==='village'?4*H:",
            ),
        ],
    )
    f.change(
        files,
        "adventure/well_practice.mjs",
        [("return {q,checks:trip.duties,", "return {q,retiring:trip.retiring??null,checks:trip.duties,")],
    )


def binding(parent, dst):
    require(not dst.resolve().is_relative_to(ROOT.resolve()), "external only")
    out = dst / "programs"
    out.mkdir(exist_ok=True, parents=True)
    codes = {}
    for tag, h in load(parent, "links").items():
        path = parent / "programs" / h
        verify_bundle(path, h)
        files = opened(path)
        patch(files)
        codes[tag] = seal(out, files).name
    if not (dst / "links.gz").exists():
        record(dst, "links", codes)
    require(load(dst, "links") == codes, "new care")
    return codes


def tasks(home):
    for tag, s, l, kind, code, data in visit.old.tasks(home):
        for mode in ("plain", "quarter"):
            eligible = [
                x
                for x in (data if mode == "plain" else visit.choose(data, mode))
                if any(z["stable"] for z in visit.old.c.v.op(x)["end"]["players"])
            ]
            yield mode + "-" + tag, s, l, kind, code, mode, eligible


def run(home, root, n):
    dst = root / "care"
    codes = binding(root / "times", dst)
    require(1 <= n <= 16, "physical")
    for tag, s, l, kind, code, mode, rows in tasks(home):
        qs = [dict(x["q"], duty=mode) for x in rows]
        folder = dst / "programs" / codes[code]
        verify_bundle(folder, codes[code])
        if not (dst / (tag + ".gz")).exists():
            record(dst, tag, f.engine.run_block(folder, qs, n) if qs else [])
        outputs = load(dst, tag)
        require(qs == [x["q"] for x in outputs], "wrong assistance")
        if outputs:
            print(
                tag,
                len(outputs),
                sum(bool((x.get("retiring") or {}).get("at")) for x in outputs),
                sum("open" in x for x in outputs),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
