"""Give owners in a cleared room time for a second legitimate pickup."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_move as group
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = group.f


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dst = out / "programs"
    dst.mkdir(parents=True, exist_ok=True)
    codes = {}
    for label in ("times", "relay"):
        for key, h in load(root / label, "links").items():
            prev = root / label / "programs" / h
            verify_bundle(prev, h)
            files = opened(prev)
            f.change(
                files,
                "adventure/ambush.mjs",
                [("    retrieve(false);\n    if(p.", "    retrieve(true);\n    if(p.")],
            )
            f.change(
                files,
                "adventure/well_practice.mjs",
                [
                    (
                        "return {q,",
                        """const pickups=log.filter(e=>e.adapterId==='retrieve-weapon'&&e.type==='completion').map(e=>[e.actorId,e.at]);
  return {q,pickups,""",
                    )
                ],
            )
            codes[label + "-" + key] = seal(dst, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed receipts")
    return codes


def tasks(home):
    for tag, s, l, kind, key, mode, source in group.tasks(home):
        for label in ("times", "relay"):
            if mode == "quarter" and label == "times":
                continue
            yield label + "-" + tag, s, l, kind, label + "-" + key, mode, source


def run(home, root, n):
    dest = root / "pick"
    codes = bind(root, dest)
    require(1 <= n <= 16, "physical")
    for tag, s, l, k, key, mode, source in tasks(home):
        f0 = dest / "programs" / codes[key]
        verify_bundle(f0, codes[key])
        qs = [dict(x["q"], duty=mode) for x in source]
        if not (dest / (tag + ".gz")).exists():
            record(dest, tag, f.engine.run_block(f0, qs, n) if qs else [])
        rows = load(dest, tag)
        require([r["q"] for r in rows] == qs and all("open" not in r for r in rows), "missing pickup")
        if rows:
            print(tag, len(rows), sum(x["delivered"] for x in rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
