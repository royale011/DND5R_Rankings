"""Create separate JS references with a different, public test seed per request."""

import sys, json
from pathlib import Path
from unittest.mock import patch
from strength.storage import checksum
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require
from dice_stage import JS, official


def export(folder, work):
    require(
        not work.exists()
        and work.resolve().is_relative_to("/tmp")
        and not (folder / "seeds.json").exists(),
        "new scratch only",
    )
    require(
        checksum(folder / "cases.json")
        == "fb6600f08dc1715102c742a4a74a3d70bec6f329cae69d39a54f9afb52154ce2",
        "case change",
    )
    data = json.loads((folder / "cases.json").read_bytes())
    outputs = {}
    with patch.object(official, "SCRATCH", work):
        path, physics = official.program()
        require(
            physics
            == json.loads((folder / "prior.json").read_bytes())["kernel"]["official"],
            "wrong program",
        )
        engine = JS(path)
        try:
            for j, label in enumerate(("real-256", "extra0", "extra1")):
                q = data[label]
                rows = []
                for i, job in enumerate(q["jobs"]):
                    seed = 3019301 + j * 94313 + i * 113
                    values = engine([job], q["trials"], seed)
                    require(len(values) == 1, "partial JS")
                    rows.append([seed, values[0]])
                outputs[label] = rows
        finally:
            engine.close()
    out = folder / "seeds.json"
    out.write_bytes(encode(outputs))
    print(checksum(out))


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:3]))
