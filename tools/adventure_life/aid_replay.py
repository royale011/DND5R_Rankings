"""Repeat only the road and first possible signature, against an existing signed roster."""

import os
import shutil
import sys
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest, verify_bundle
from strength.physical_workers import physical_cpus

from replay import run

if __name__ == "__main__":
    trial = sys.argv[1]
    require(
        __debug__ and trial in ("historical", "nearby", "next", "reach"),
        "unknown action",
    )
    rule = read(
        "book/book-xphb.json",
        "/bookData/0/data/1/entries/17/entries/9/entries/3/entries/1",
    )
    require(
        digest(rule)
        == "6d5eb9fc8692d240074c6301ec430a82028bf4d40c4dd203f0bc1bc9acf55425"
        and rule["name"] == "Knocking Out a Creature"
        and rule["page"] == 28,
        "recheck first aid",
    )
    current = Path(os.environ["LC"])
    out = Path(sys.argv[2])
    require(
        not out.exists()
        and out.is_absolute()
        and not out.resolve().is_relative_to(Path.cwd().resolve()),
        "fresh isolated path",
    )
    addr = (current / "level-one/address").read_text()
    verify_bundle(current / "level-one" / addr, addr)
    out.mkdir()
    shutil.copytree(current / "level-one", out / "level-one")
    shutil.copyfile(current / "full-queue.json", out / "full-queue.json")
    os.environ.update(LC=str(out), LIFE_ROAD_AID=trial, LIFE_FORK="ranged")
    run(out, physical_cpus(), road_only=True)
