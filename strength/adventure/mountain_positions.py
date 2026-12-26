"""Correct PC transfer generation once for all current entrance and retreat variants."""

import tempfile
from pathlib import Path
from .field_profiles import require
from .live_pilot import HERE, ROOT, write, sha
from .validation import verify_bundle, encode
from .cove_eye_edition import install

MODULE = HERE / "doorway_steps.mjs"


def revise(base, output, expected):
    require(not output.resolve().is_relative_to(ROOT), "use an external build location")
    require(base.name == expected, "wrong active Mountain Door parent")
    entries = verify_bundle(base, expected)
    files = {n: (base / n).read_bytes() for n in entries}
    name = "adventure/mountain_turns.mjs"
    start = "  function relocate(i,from,dest){"
    stop = "    pc[i]=dest;rescue.sync(i);"
    old = files[name].decode()
    require(
        old.count(start) == old.count(stop) == 1 and old.index(stop) > old.index(start),
        "changed PC movement",
    )
    seam = old[old.index(start) : old.index(stop)]
    require(
        "const sign=Math.sign(dest-from),route=" in seam and "migrate(ids[i]" in seam,
        "wrong transfer",
    )
    install(
        files,
        name,
        [
            (
                "const zone=x=>",
                """import {doorwaySteps} from './doorway_steps.mjs';
const zone=x=>""",
            ),
            (
                seam,
                """  function relocate(i,from,dest){
    let at=from,current=zone(from);
    for(const [mark,source,target] of doorwaySteps(from,dest)){
      need(current===source,'disconnected door movement');
      migrate(ids[i],source,target,{action:'move-zone',id:ids[i],from:at,to:mark,sourceRef:REF});
      at=mark;current=target;
    }
    need(current===zone(dest),'door endpoint not reached');
""",
            ),
        ],
    )
    files["adventure/doorway_steps.mjs"] = MODULE.read_bytes()
    manifest = encode({n: sha(data) for n, data in files.items()})
    output.mkdir(parents=True, exist_ok=True)
    child = output / sha(manifest)
    if not child.exists():
        with tempfile.TemporaryDirectory(dir=output) as tmp:
            folder = Path(tmp) / "edition"
            for n, data in files.items():
                write(folder / n, data)
            write(folder / "manifest.json", manifest)
            folder.rename(child)
    verify_bundle(child, child.name)
    verify_bundle(base, expected)
    return child
