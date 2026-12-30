"""Build isolated reference programs in a bounded lab, without altering the packaged programs."""

import json
import sys
from pathlib import Path

from strength.adventure import (
    allies_fleet_edition,
    avernus_edition,
    machines_edition,
    plague_cavern_edition,
    reseal_edition,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, verify_bundle
from strength.storage import ROOT

BUILDERS = {
    "2B": machines_edition,
    "3B": plague_cavern_edition,
    "3C": allies_fleet_edition,
    "4E@17": avernus_edition,
    "4E@19": reseal_edition,
}


def prepare(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "outside")
    root.mkdir(parents=True, exist_ok=True)
    ledger = root / "programs.json"
    inventory = json.loads(ledger.read_bytes()) if ledger.exists() else {}
    result = {}
    for key, unit in BUILDERS.items():
        folder = root / key
        folder.mkdir(exist_ok=True)
        path = folder / inventory[key] if key in inventory else unit.build(folder)
        verify_bundle(path, path.name)
        result[key] = path
        inventory[key] = path.name
        ledger.write_bytes(encode(inventory))
        print(key, path.name, flush=True)
    return result


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
