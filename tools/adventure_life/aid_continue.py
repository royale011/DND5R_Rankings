"""Carry a verified first-aid scenario into the existing observation chain."""

import json
import os
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.physical_workers import physical_cpus

from replay import run

if __name__ == "__main__":
    folder = Path(os.environ["LC"])
    action = os.environ["LIFE_ROAD_AID"]

    def read(p):
        return json.loads(p.read_bytes())

    summary = read(folder.parent / ("road-care-" + action + ".json"))
    require(
        __debug__
        and summary["case"] == action
        and summary["primary"] == "square"
        and not summary["quarantined"]
        and summary["observed"] == read(folder / "road.json")["receipts"]
        and not summary["eligible"],
        "prior resolution",
    )
    run(folder, physical_cpus(), after_payment=True)
