"""Generate independent reference outcomes for repeated queues with the same actions."""

import sys
from pathlib import Path
import json
from unittest.mock import patch
from strength.storage import checksum
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require
from dice_stage import JS, official


def export(folder, work):
    check = folder / "waves.json"
    require(
        not work.exists()
        and work.resolve().is_relative_to("/tmp")
        and not check.exists(),
        "new work area",
    )
    require(
        checksum(folder / "cases.json")
        == "fb6600f08dc1715102c742a4a74a3d70bec6f329cae69d39a54f9afb52154ce2",
        "new cases",
    )
    data = json.loads((folder / "cases.json").read_bytes())["extra1"]
    records = []
    with patch.object(official, "SCRATCH", work):
        path, physics = official.program()
        require(
            physics
            == json.loads((folder / "prior.json").read_bytes())["kernel"]["official"],
            "new reference",
        )
        js = JS(path)
        try:
            for num in range(4):
                records.append([])
                for i, job in enumerate(data["jobs"]):
                    seed = 8721231 + 31 * i + 17011 * num
                    records[-1].append([seed, js([job], data["trials"], seed)[0]])
        finally:
            js.close()
    check.write_bytes(encode(records))
    print(checksum(check))


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:3]))
