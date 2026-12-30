"""Reconstruct the two older controls only from their exact known parents."""

import json
import os
import shutil
import sys
from hashlib import sha256
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode, verify_bundle
from strength.storage import ROOT


def convert(raw, change):
    def check(text, key):
        stamp = sha256(text.replace(ROOT.as_uri(), "[project]").encode()).hexdigest()
        require(change[key] == stamp, "control parent changed")

    text = raw.decode()
    check(text, "origin")
    parts = text.splitlines(keepends=True)
    for a, b, replacement in reversed(change["changes"]):
        parts[a:b] = [replacement]
    result = "".join(parts)
    check(result, "target")
    return result.encode()


def build(src, dest):
    changes = json.loads(Path(__file__).with_name("control-patches.json").read_bytes())
    require(
        not dest.resolve().is_relative_to(ROOT) and dest.parent == src,
        "use a separate scratch root",
    )
    dest.mkdir()
    previous = src / "check-e"
    versions = {}
    for mode, addr in json.loads((previous / "made.json").read_bytes()).items():
        verify_bundle(previous / addr, addr)
        files = opened(previous / addr)
        require(
            set(changes["bell"])
            == {"adventure/field_run.mjs", "adventure/dismantle.mjs"},
            "unexpected controller",
        )
        for name, entry in changes["bell"].items():
            files[name] = convert(files[name], entry)
        version = seal(dest, files)
        verify_bundle(version, version.name)
        versions[mode] = version.name
    (dest / "made.json").write_bytes(encode(versions))
    ruler = dest / "throne"
    ruler.mkdir()
    for name in ("hands.json", "permissions.json"):
        shutil.copyfile(src / name, ruler / name)
    for file in ("king.mjs", "divine_plan.mjs"):
        (ruler / file).write_bytes(
            convert((src / file).read_bytes(), changes["throne"][file])
        )
    print(versions)


if __name__ == "__main__":
    path = Path(os.environ["PHASE"])
    build(path, path / sys.argv[1])
