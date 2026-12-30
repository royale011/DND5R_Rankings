"""Build a new 2D edition without modifying any signed predecessor or the installation pressure control."""

import json
import sys
from pathlib import Path

from strength.adventure import harbor_trials as source
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

HERE = Path(__file__).parent
CONTRACT = "f00f66cd217aba5bb682d1b361a45b61faaf2eb4403766fab183d5d361d86680"
REGISTRY = "faa7df57576f8d1c2d951fbc205d7d5b1b48bf33ab4d66cb88c5136e64fc4503"


def build(parent, folder):
    files = opened(parent)
    key = "card_contracts.mjs"
    require(sha(files[key]) == CONTRACT, "unverified harbor")
    name = "fire_rescue.mjs"
    require(name not in files, "duplicate card")
    files[name] = (HERE / name).read_bytes()
    prev = files[key].decode()
    token = "const reusable="
    require(
        prev.count(token) == 1
        and prev.index("export const pressure=") < prev.index(token),
        "missing pressure",
    )
    files[key] = (
        "import {fireRescue} from './fire_rescue.mjs';\n"
        + prev.replace(token, "cards['2D']=fireRescue(cards['2D']);\n" + token)
    ).encode()
    folder.mkdir(exist_ok=True, parents=True)
    return seal(folder, files)


def plans():
    table = json.loads((source.ledger.PUBLIC / "inputs.json").read_bytes())
    yield from ((n, source.individual()) for n in source.edition.PARENTS)
    for p in table["registry"]["packs"]:
        yield p["edition"], source.group(p["candidates"])


def conditions(base):
    raw = (base / "completed.json").read_bytes()
    require(sha(raw) == REGISTRY, "wrong batch")
    all_ids = json.loads(raw)["versions"]
    for name, jobs in plans():
        ref = all_ids.pop(name)
        require(ref["plan"] == digest(jobs), "changed jobs")
        yield ref, jobs
    require(not all_ids, "unused inputs")


def replay(base, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "work outside checkout",
    )
    summary = []
    for old, jobs in conditions(base):
        parent = base / old["edition"]
        edition = build(parent, out)
        source.clone(
            base, out, json.loads((parent / "storm.json").read_bytes())["native"]
        )
        value = source.execute(out, edition, jobs, n)
        require(
            value["plan"] == old["plan"] and value["records"] == old["records"],
            "check changed results " + edition.name,
        )
        print(edition.name, len(jobs), flush=True)
        summary.append([parent.name, edition.name, len(jobs), value["records"]])
    (out / "equivalent.json").write_bytes(encode(summary) + b"\n")


if __name__ == "__main__":
    replay(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
