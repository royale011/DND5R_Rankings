"""Continue the same 2A street with the repository's reviewed rider option."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import lane_field as base
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def child(work, parent, mode):
    old = base.edition(parent, work, "2A", mode)
    files = opened(old)
    install(
        files,
        "adventure/lane_field.mjs",
        [
            (
                "const instance=create?create(params)",
                "const instance=create?create({...params,riderRules:'continue'})",
            )
        ],
    )
    source = "adventure/giants_riders.mjs"
    install(
        files,
        source,
        [
            (
                "  note({id:r.id,mount:m.id,point:[...r.xy],...detail});",
                """  notice({kind:detail.action,id:r.id,mount:m.id,point:[...r.xy],centre:m.xy,prone:detail.prone,
            remaining:detail.remaining,cost:detail.cost,budget:detail.budget});
  note({id:r.id,mount:m.id,point:[...r.xy],...detail});""",
            )
        ],
    )
    files[source] = b"import {record as notice} from './lane_road.mjs';\n" + files[source]
    if mode == "alternating":
        install(
            files,
            source,
            [
                (
                    "return Math.max(gridRange(a,b),Math.abs((a.z??0)-(b.z??0)));",
                    """const dz=Math.abs((a.z??0)-(b.z??0));
 if(!dz)return gridRange(a,b);
 const d=[0,1].map(i=>5+Math.max(0,Math.abs(a.xy[i]-b.xy[i])-(a.width+b.width)/2));
 const delta=[...d,dz].sort((x,y)=>y-x);
 return delta[0]+5*Math.floor(delta[1]/10);""",
                )
            ],
        )
    return seal(work, files)


def run(out, source, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir(exist_ok=True)
    info = load(source, "2A")
    p = source / "giants" / info["program"]
    verify_bundle(p, p.name)
    qs = list(base.field_window.cases("2A"))
    for ruler in base.GRIDS["2A"]:
        root = child(out / "fields", p, ruler)
        for arm in ("preserve", "choice"):
            home = root / "adventure"
            data = base.jobs([*base.NODE, str(home / "lane_field.mjs"), "2A", arm, str(home)], qs, n, 1)
            rows = [json.loads(gzip.decompress(base64.b64decode(v, validate=True))) for v in data]
            tag = "2A-" + ruler + "-" + arm
            record(out, tag, {"program": root.name, "rows": rows})
            print(tag, len(rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
