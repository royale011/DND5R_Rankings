"""Store pointers and fingerprints for the next fixed-evidence review, never raw books."""

import json
import subprocess
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

MODULES = (
    "5etools-src",
    "5etools-cn",
    "DND5e_chm",
    "5etools-unearthed-arcana",
    "5etools-homebrew",
)


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()


def inventory(new, dest):
    scope = {}
    for name in MODULES:
        old = git(ROOT / name, "rev-parse", "HEAD")
        after = git(new / name, "rev-parse", "HEAD")
        files = (
            git(new / name, "diff", "--name-only", old, after).splitlines()
            if old != after
            else []
        )
        scope[name] = {
            "previous": old,
            "head": after,
            "files": len(files),
            "commits": int(git(new / name, "rev-list", "--count", old + ".." + after)),
        }
    groups = {}
    for key, source in [("prior", ROOT), ("candidate", new)]:
        records = {}
        for src in sorted(
            (source / "5etools-unearthed-arcana").glob(
                "*/*2026*Underdark Options*.json"
            )
        ):
            doc = json.loads(src.read_bytes())
            for prop in ("subclass", "subclassFeature"):
                for i, row in enumerate(doc.get(prop, ())):
                    if row["className"] not in (
                        "Wizard",
                        "Cleric",
                        "Druid",
                        "Barbarian",
                    ):
                        continue
                    if (
                        key == "candidate"
                        and row["source"] != "XUA2026UnderdarkOptions3"
                    ):
                        continue
                    k = "/".join(
                        (
                            row["className"],
                            row["name"],
                            row["source"],
                            str(row.get("level", 0)),
                        )
                    )
                    require(k not in records, "ambiguous resource")
                    records[k] = {
                        "file": src.relative_to(source).as_posix(),
                        "pointer": f"/{prop}/{i}",
                        "sha": digest(row),
                    }
        require(sum(k.endswith("/0") for k in records) == 4, "unexpected roster")
        groups[key] = records
    drop = new / "5etools-homebrew/collection/D&D Beyond; D&D Beyond Drops.json"
    a = json.loads((ROOT / drop.relative_to(new)).read_bytes())
    b = json.loads(drop.read_bytes())
    diff = {}
    for prop in (
        "subclass",
        "subclassFeature",
        "background",
        "spell",
        "feat",
        "item",
        "race",
        "monster",
    ):
        old = {(v.get("subclassShortName"), v["name"]): digest(v) for v in a[prop]}
        revised = {(v.get("subclassShortName"), v["name"]): digest(v) for v in b[prop]}
        require(
            len(a[prop]) == len(old) and len(b[prop]) == len(revised),
            "ambiguous Drops object",
        )
        diff[prop] = {
            "added": sorted(k[1] for k in revised if k not in old),
            "changed": sorted(
                k[1] for k in revised if k in old and old[k] != revised[k]
            ),
            "removed": sorted(k[1] for k in old.keys() - revised.keys()),
        }
    dest.write_bytes(
        encode(
            {"rankEligible": False, "sources": scope, "versions": groups, "drops": diff}
        )
    )


if __name__ == "__main__":
    inventory(Path(sys.argv[1]), Path(sys.argv[2]))
