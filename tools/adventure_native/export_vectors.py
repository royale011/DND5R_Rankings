"""Export once on the origin. Only numeric level vectors and exact alias indices."""

import array, json, sys, sqlite3, shutil
from contextlib import closing
from pathlib import Path
from strength.storage import ROOT, checksum
from strength.adventure.chain_catalog import require


def export(folder, target):
    require(
        sys.byteorder == "little"
        and target.resolve().is_relative_to("/tmp")
        and not target.exists(),
        "new local stage",
    )
    ref = json.loads(
        (ROOT / "docs/work-notes/structures-20261229/storage.json").read_bytes()
    )
    path = folder / "score-basis.sqlite3"
    require(checksum(path) == ref["versions"][1]["source"], "changed vectors")
    with closing(
        sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        db.execute("pragma query_only=ON")
        rows = [
            v
            for (v,) in db.execute(
                "select values_f64le from level_basis order by subject,level,environment,team"
            )
        ]
    unique = {}
    index = array.array("I", (unique.setdefault(v, len(unique)) for v in rows))
    require(
        len(rows) == 48800
        and len(unique) == 19299
        and index.itemsize == 4
        and all(len(v) == 1032 for v in rows),
        "changed layout",
    )
    target.mkdir()
    body = target / "volume.bin"
    with body.open("xb") as f:
        index.tofile(f)
        for v in rows:
            f.write(v)
    for name in ("memory.cpp", "native_time.hpp", "memory.py", "placement.py"):
        shutil.copyfile(Path(__file__).with_name(name), target / name)
    for name in (
        "strength/physical_workers.py",
        "tools/adventure_structures/host_compare.py",
    ):
        shutil.copyfile(ROOT / name, target / Path(name).name)
    print(checksum(body))


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:3]))
