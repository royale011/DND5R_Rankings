"""Separate the effect of leaving a hostile action unspent from a successful banishment."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_kas as episode
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import encode, verify_bundle


def edition(root, parent, capture):
    src = episode.edition(root, parent, capture)
    files = opened(src)
    install(
        files,
        episode.TACTIC,
        [
            ("  for(let n=0;n<seconds;n++){", "  let skipped=null;\n  for(let n=0;n<seconds;n++){"),
            (
                "      if(weak && actor.visible.canRing && (strategy==='signal'||strategy!=='save'&&!press)){\n        perform(scene,id,'sound-chime');",
                """      if(weak&&actor.visible.canRing&&strategy==='signal'&&skipped===null){
        // Forgo the same main action, without a charge or forced success.
        skipped=scene.now();
        scene.passOnce(id);""",
            ),
        ],
    )
    install(
        files,
        episode.SCENE,
        [
            (
                "  return Object.freeze({party,available:()=>uses,changes,",
                """  const passOnce=id=>{
    need(kas.current(id)&&heldChime(id)&&kas.saw(id),'not this actor');
    note('voluntary-pause',{id});
  };
  return Object.freeze({passOnce,party,available:()=>uses,changes,""",
            )
        ],
    )
    install(
        files,
        episode.DRIVER,
        [("  return {", "  return {paused:r.notes.find(x=>x.kind==='voluntary-pause')?.at??null,")],
    )
    return seal(root, files)


def run(root, previous, out, n):
    require(
        1 <= n <= 16 and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, previous, out)),
        "outside only",
    )
    out.mkdir()
    base = episode.build.inputs(root)["reseal"]
    for label, mercy in (("direct", False), ("capture", True)):
        p = edition(root, base, mercy)
        qs = [v for v in episode.scenarios(previous, mercy) if v["policy"] != "save"]
        for i in range(0, len(qs), 192):
            items = qs[i : i + 192]
            rows = jobs([*NODE, str(p / episode.DRIVER)], items, n, 2)
            require([r["key"] for r in rows] == [v["key"] for v in items], "missing paired action")
            (out / f"{label}-{i}.gz").write_bytes(
                gzip.compress(encode({"program": p.name, "rows": rows}), mtime=0)
            )
            print(label, i, len(rows), sum(bool(v["paused"]) for v in rows), flush=True)
        verify_bundle(p, p.name)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
