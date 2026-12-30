"""2E controlled insertion on the original 9th-level Wizard seat.
Keep the exact program for the rest of the encounter. This probes one resource,
not a complete Wizard re-evaluation or campaign policy.
"""

import json
import sys
import time
from dataclasses import replace as change
from pathlib import Path

import cases
from milestones import replace
from strength.adventure.aid_edition import seal
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum

from strength.adventure.verified_bytes import read_edition as opened

HERE = Path(__file__).parent
FEATURES = {
    "Unlight Invigoration": "bf94b41163a91b5ec3c02d93bf829250ec71cd3405a9c4e071cc7a2711218e48",
    "Irradiance Invigoration": "f41cf9fa206f5e10ba6752a707ad19e834de310d15dbb6a28cbb1ceca00f1271",
}


def build(src, out, proposal):
    cases.restrict(out)
    data = json.loads((src / "index.json").read_bytes())
    require(
        "0a46c657174e27bfe99a20cb73e4e0457faad0f4f2c86d4cd8374025fe0fa65d"
        in data.values(),
        "unexpected program",
    )
    files = opened(
        src
        / "programs"
        / "0a46c657174e27bfe99a20cb73e4e0457faad0f4f2c86d4cd8374025fe0fa65d"
    )
    fixed = json.loads(files["doomvault.json"])["native"]
    require(
        checksum(src / "2E.mjs")
        == "cf1e6b46c81e64439a5d3657df6afcc03cf8d85f626dbb4192827c6f86381ec5",
        "changed driver",
    )
    proposals = proposal / "5etools-unearthed-arcana"
    for n, (key, expected) in enumerate(FEATURES.items()):
        name = "Underdark Options" + (" 3" if n else "")
        (doc,) = proposals.glob("*/*2026*" + name + ".json")
        (item,) = [
            v
            for v in json.loads(doc.read_bytes())["subclassFeature"]
            if v["name"] == key
        ]
        require(digest(item) == expected, "changed effect")
    out.mkdir()
    dest = out / "programs"
    dest.mkdir()
    require(seal(dest, opened(src / "programs" / fixed)).name == fixed, "changed actor")
    files["irradiance.mjs"] = (
        HERE.parents[1] / "strength/adventure/irradiance.mjs"
    ).read_bytes()
    files["imaskar.json"] = encode(FEATURES)
    body = files["doomvault.mjs"].decode()
    body = replace(
        body,
        "  const pcTurns=registerOwnTurns(party);",
        (HERE / "imbue.inc").read_text() + "\n  const pcTurns=registerOwnTurns(party);",
    )
    body = replace(
        body,
        "  return Object.freeze({player,party,session,continueTurn,",
        "  return Object.freeze({prelude,player,party,session,continueTurn,",
    )
    files["doomvault.mjs"] = (
        "import {invigorate,oldSource,newSource} from './irradiance.mjs';\n" + body
    ).encode()
    addr = seal(dest, files).name
    (out / "index.json").write_bytes(
        encode({k: addr for k, v in data.items() if v.startswith("0a46c657")})
    )
    source = (src / "2E.mjs").read_text()
    source = replace(
        source,
        "return {q,relief,stored,",
        'return {probe:{opening:day.prelude,remaining:day.party.actors.find(a=>a.id==="wizard").actor.temp,hd:day.party.actors.find(a=>a.id==="wizard").actor.hd},q,relief,stored,',
    )
    (out / "2E.mjs").write_text(source)


def run(home, cache, arm, method, n):
    require(
        arm in ("none", "old", "new") and method in ("fast", "map", "reverse"),
        "invalid case",
    )
    cases.restrict(home)
    rows, _index = cases.library.validate(cache, "2E", cases.branch.CACHE)
    scope = [i for i, x in enumerate(rows) if x["day"] == "2E"][:n]
    folder = home / f"{arm}-{method}-{n}"
    folder.mkdir()
    jobs, _ = cases.build_jobs(cache, home, folder, scope, method)
    tasks = [change(j, env={**j.env, "PRELUDE": arm}) for j in jobs]
    now = time.perf_counter()
    runs = cases.run_jobs(tasks, min(n, 16))
    for r in runs:
        require(
            not r.error and not r.timed_out and not r.exitcode,
            (r.key, r.stderr.decode(errors="replace")[-1250:]),
        )
    seconds = time.perf_counter() - now
    require(len(list(folder.glob("*/*.gz"))) == 2 * n, "missing arm")
    (folder / "time.json").write_bytes(
        encode(
            {
                "rankEligible": False,
                "seconds": seconds,
                "positions": n,
                "arm": arm,
                "method": method,
            }
        )
    )
    print(arm, method, n, seconds, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(*map(Path, sys.argv[2:5]))
    else:
        run(*map(Path, sys.argv[1:3]), sys.argv[3], sys.argv[4], int(sys.argv[5]))
