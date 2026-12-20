"""Compare the actual 3E selector with a matched exposure experiment."""

import gzip
import sys
import tempfile
from pathlib import Path

from strength.storage import ROOT

from . import ritual_edition
from .chain_catalog import require
from .continuity_edition import install, opened
from .live_pilot import refresh_runtime_manifests, sha, tree, write
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PARENT = "a5222a9ecdb4a6118a56a850bcf9f75f2cfeb331d45812bfd51e69a7ec8cf887"


def edition(work, base):
    require(base.name == PARENT and not work.resolve().is_relative_to(ROOT.resolve()), "different temple")
    files = opened(base)
    (path,) = [f for f in files if f.endswith("/trial/combat.mjs")]
    install(
        files,
        path,
        [
            (
                "const attack=()=>hostileTurn(day,e,o.ids.filter(i=>!day.party[i].away),r,o);",
                "const attack=id=>hostileTurn(day,e,o.ids.filter(i=>!day.party[i].away),r,{...o,attackerId:id});",
            ),
            (
                "let i=living[Math.floor(d.uniform()*living.length)];\n  if(living.includes(1)&&d.uniform()<.38)i=1;",
                "let i=day.selectDefender(opt.attackerId,round,living,d);",
            ),
        ],
    )
    install(
        files,
        "adventure/ritual_turns.mjs",
        [("combatReach=gap(r);attack();", "combatReach=gap(r);attack(r.id);")],
    )
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        d = Path(tmp) / "bundle"
        for f, body in files.items():
            write(d / f, body)
        refresh_runtime_manifests(d)
        index = encode(tree(d))
        write(d / "manifest.json", index)
        dest = work / sha(index)
        if not dest.exists():
            d.rename(dest)
    verify_bundle(dest, dest.name)
    return dest


def questions():
    return [
        {"seed": start + i, "variant": variant}
        for variant in ("assault", "halt")
        for start in (108650001, 109490001)
        for i in range(64)
    ]


def run(work, n):
    require(
        1 <= n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external work and physical CPUs"
    )
    work.mkdir()
    base = ritual_edition.build(work)
    child = edition(work, base)
    qs = questions()
    data = jobs([*NODE, str(HERE / "temple_order.mjs"), str(base), str(child)], qs, n, 2)
    require([x["q"] for x in data] == qs, "changed cases")
    (work / "replays.gz").write_bytes(gzip.compress(encode({"program": child.name, "rows": data}), mtime=0))
    print(len(data), digest(data))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
