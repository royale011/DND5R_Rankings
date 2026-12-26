"""A trial limit or an interrupted death-save sequence is not an outcome."""

import json
import sys
from pathlib import Path

from . import rejoin, sentinel_last
from . import sentinel_channel as channel
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root):
    p = root / "vault" / sentinel_last.LIVE
    if not p.exists():
        p = channel.build(root)
    require(p.name == sentinel_last.LIVE, "different caster")
    f = opened(p)
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "  for(let i=0;i<12;i++){\n    const live=party.filter(k=>p.view(k).own.state.hp);",
                """  for(let i=0;i<32;i++){
    const live=party.filter(k=>p.view(k).own.state.hp);""",
            ),
            (
                "    if(!live.length){p.lastChance();return 'alarm casualties';}",
                """    if(!live.length){
      p.lastChance();
      live.push(...party.filter(k=>p.view(k).own.state.hp));
      if(!live.length)return 'alarm casualties';
    }""",
            ),
        ],
    )
    # Separate seeing an ally fall from the actual effects of a natural 20.
    return seal(root / "vault", f)


def driver():
    return channel.driver()


def pick(v):
    return v["stop"] == "alarm active" or (
        v["stop"] == "alarm casualties" and any(h["hp"] for h in v["final"])
    )


def run(work, n, source):
    path = build(work)
    requests = []
    for f in sorted((work / source).glob("*.json")):
        v = json.loads(f.read_bytes())
        if pick(v):
            requests.append(v["q"])
    print(path.name, digest(driver()), len(requests), flush=True)
    rejoin.execute(work, n, path, driver(), source + "_later", requests)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for family in sys.argv[3:]:
        require(family in ("channel", "rulings"), "wrong input")
        run(folder, int(sys.argv[2]), family)
