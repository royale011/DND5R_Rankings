"""Hold the wizard and warlock fixed. Test priority before Aid on the actual first legal turn."""

import sys
from pathlib import Path

import batch
import exercise
import fire
import play

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode


def start(cache, root):
    base = root / "controls/fire-code"
    record = play.read(base / "setup.json")
    dest = root / "early-gear"
    batch.check(dest)
    dest.mkdir()
    require(not record["pouch"] and record["grants"] == fire.pin(), "different source")
    for k, code in list(record["units"].items()):
        data = opened(base / code)
        key = "adventure/giants_turns.mjs"
        js = data[key].decode()
        a = js.index("  if((i===1||i===2)&&!choice.bonus&&")
        b = js.index("  if(choice.bonus?.name==='Healing Word'&&a.bonus){", a)
        clause = js[a:b]
        hook = "  if(tryAid(pc,v,choice)){"
        js = exercise.edit(js[:a] + js[b:], hook, clause + hook)
        data[key] = js.encode()
        record["units"][k] = seal(dest, data).name
    (dest / "setup.json").write_bytes(encode(record | {"priority": "fire"}))
    (dest / "2A.mjs").write_bytes((base / "2A.mjs").read_bytes())
    jobs = [(a, (0, 1, 0, 0)) for a in batch.cases("2A") if a[0] >= 96]
    batch.execute(cache, dest, root / "earlier", "2A", "brief", jobs, 6)
    print("complete")


if __name__ == "__main__":
    start(*map(Path, sys.argv[1:]))
