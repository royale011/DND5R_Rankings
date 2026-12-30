"""An actual extra Investigation during slack time before the same locked door."""

import argparse
import json
import subprocess
from pathlib import Path

from . import aftermath_edition as edition
from . import museum_watch_edition as museum
from .cove_eye_edition import install
from .draw_controls import die
from .draw_trials import keep
from .field_profiles import require
from .live_pilot import HERE, ROOT
from .validation import digest, encode, verify_bundle

SEEDS = tuple(start + i for start in (39251001, 39971321) for i in range(32))


def run(root):
    require(not root.is_relative_to(ROOT), "external directory required")
    root.mkdir(parents=True, exist_ok=True)
    folder = museum.build(root)
    body = edition.files(folder)
    edition.add(body, "draw_jobs.mjs", "")
    body["museum.mjs"] = (
        b"import {jobs as independent} from './draw_jobs.mjs';\n" + body["museum.mjs"]
    )
    install(
        body,
        "museum.mjs",
        [
            (
                "dice=new Dice(seed),ids=",
                "dice=new Dice(seed),byJob=independent('1C',seed),ids=",
            ),
            (
                "checked,checkedMove,walkOptions,move,onMove,offered,yes,no,apply,identity,dice,",
                "checked,checkedMove,walkOptions,move,onMove,offered,yes,no,apply,identity,dice,byJob,",
            ),
            ("roll=dice.sum(1,20)", "roll=byJob('check',method,at(actor))(20)"),
        ],
    )
    install(
        body,
        "museum_watch.mjs",
        [
            ("identity,dice,setAlarm", "identity,dice,byJob,setAlarm"),
            (
                "const roll=ward?dice.die(3):null;",
                "const roll=ward?byJob('ward',zone)(3):null;",
            ),
        ],
    )
    child = edition.seal(root, body)
    hashes = []
    for name, p in zip(("shared", "separate"), (folder, child), strict=True):
        path = root / (name + ".json")
        if not path.exists():
            subprocess.run(
                [
                    "node",
                    "--v8-pool-size=1",
                    str(HERE / "draw_watch.mjs"),
                    str(p),
                    json.dumps(SEEDS),
                    str(path),
                ],
                check=True,
                timeout=240,
            )
        verify_bundle(p, p.name)
        hashes.append([p.name, digest(json.loads(path.read_bytes()))])
    keep(root / "proof.json", encode(hashes))


def raw(root):
    proofs = json.loads((root / "proof.json").read_bytes())
    result = {}
    for name, (version, pin) in zip(("shared", "separate"), proofs, strict=True):
        verify_bundle(root / version, version)
        rows = json.loads((root / (name + ".json")).read_bytes())
        require(digest(rows) == pin, "changed watch")
        result[name] = [version, rows]
    return result


def verify(raw):
    require(set(raw) == {"shared", "separate"}, "missing watch")
    summaries = {}
    for arm, (address, rows) in raw.items():
        require(len(address) == 64, "no address")
        count = 0
        for seed, (n, a, b) in zip(SEEDS, rows, strict=True):
            require(
                seed == n
                and a["checks"] == b["checks"]
                and b["arrival"] - a["arrival"] == 300
                and a["at"] == b["at"] == 7212
                and a["positions"] == b["positions"]
                and a["zone"] == b["zone"] == "predators"
                and a["nearby"] == b["nearby"],
                "not the same alarm",
            )
            for z in (a, b):
                require(
                    1 <= z["roll"] <= 3
                    and len(z["dispatched"]) == len(z["nearby"]) + z["roll"],
                    "bad response",
                )
                if arm == "separate":
                    require(
                        z["roll"] == die("1C", seed, ["ward", "predators"], sides=3),
                        "wrong ward roll",
                    )
            count += a["dispatched"] != b["dispatched"]
        require(arm == "shared" or not count, "unrelated dispatch changed")
        summaries[arm] = count
    return summaries


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    args = p.parse_args()
    run(args.work.resolve())
    print(verify(raw(args.work)))
