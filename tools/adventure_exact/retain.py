"""Make an explicitly separate, restorable local archive of the reconstructed databases.

The outgoing directory is never a project publication root. Identical reruns are idempotent.
"""

import json
import shutil
import sys
from pathlib import Path

from vault import GIB, RESERVE, SLACK, Store, check, sha

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT, checksum

NAMES = (
    "rebuilt/baseline.sqlite3",
    "rebuilt/score-basis.sqlite3",
    "named/build-roster.sqlite3",
    "named/build-score-basis.sqlite3",
    "named/build-score-ready.json",
    "measured.json",
    "builds.json",
)


def export(folder, store, *, temporary=False):
    require(not store.resolve().is_relative_to(ROOT.resolve()), "never a published root")
    primary = json.loads((folder / "measured.json").read_bytes())
    builds = json.loads((folder / "builds.json").read_bytes())
    require(
        primary["comparison"]["maximum_difference_pp"] == 0
        and primary["compile"]["complete"]
        and not primary["compile"]["prior_scores_used"]
        and builds["positions"] > 0,
        "incomplete reconstruction",
    )
    require(checksum(folder / NAMES[1]) == primary["compile"]["matrix_sha256"], "different matrix")
    named = json.loads((folder / NAMES[4]).read_bytes())
    require(
        checksum(folder / NAMES[3]) == named["matrix_sha256"]
        and checksum(folder / NAMES[2]) == named["roster_sha256"],
        "altered build data",
    )
    binding = {
        "epoch": primary["version"],
        "purpose": "reproduction-only",
        "legacy": True,
        "rankEligible": False,
    }
    items = []
    with Store(store, temporary=temporary) as target:
        for name in NAMES:
            source = folder / name
            context = {**binding, "name": name}
            with source.open("rb") as f:
                key, info = target.save(f, context, 9)
            require(info["digest"] == checksum(source), "changed file during packing")
            items.append(
                {"context": context, "tag": key, "sha256": info["digest"], "size": info["size"]}
            )
        receipt = encode({"binding": binding, "members": items})
        name = sha(receipt)
        target._install("edition", name, receipt)
        before = target.used
    archive = Store(store, temporary=temporary)
    for item in verify(archive, name):
        with (folder / item["context"]["name"]).open("rb") as original:
            for part in archive.read(item["tag"], item["context"]):
                require(part == original.read(len(part)), "not the original input")
            require(not original.read(1), "short recovery")
    return {
        "tag": name,
        "members": len(items),
        "content": sum(r["size"] for r in items),
        "stored": before,
        "writes": target.installed,
        "hits": target.hit,
        "rankEligible": False,
    }


def verify(store, key):
    from vault import require_key

    require_key(key)
    path = store.root / "edition" / key[:2] / key
    require(path.resolve() == path and path.stat().st_size < 65536, "invalid receipt")
    doc = path.read_bytes()
    require(sha(doc) == key, "wrong edition")
    table = json.loads(doc)
    require(
        table["binding"]["rankEligible"] is False and table["binding"]["legacy"] is True,
        "not a historical control",
    )
    items = table["members"]
    require([r["context"]["name"] for r in items] == list(NAMES), "incomplete set")
    for row in items:
        require(
            row["context"] == {**table["binding"], "name": row["context"]["name"]},
            "crossed source edition",
        )
    return items


def recover(store, key, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external readback",
    )
    with Store(store, temporary=True) as archive:
        entries = verify(archive, key)
        check(
            shutil.disk_usage(out.parent).free,
            sum(r["size"] for r in entries) + (1 << 20),
            RESERVE + SLACK if out.parent.stat().st_dev == Path.home().stat().st_dev else 8 * GIB,
        )
        out.mkdir(mode=0o700)
        for row in entries:
            dest = out / Path(row["context"]["name"]).name
            dest.parent.mkdir(exist_ok=True)
            archive.restore(row["tag"], row["context"], dest)
            require(checksum(dest) == row["sha256"], "bad vector")
        archive.space(16384)
        with (out / "verified.json").open("xb") as f:
            f.write(encode({"key": key, "rankEligible": False}))


if __name__ == "__main__":
    if sys.argv[1] == "pack":
        print(json.dumps(export(Path(sys.argv[2]), Path(sys.argv[3]))))
    elif sys.argv[1] == "read":
        recover(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
    else:
        raise ValueError("pack or read")
