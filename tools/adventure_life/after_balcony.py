"""Limit the original outer-hour allowance to a real recovery opportunity.
No knowledge of the next destination is passed to the team.
"""

import json
import os
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.party_edition import read_ref
from strength.adventure.validation import encode


def derive(base, output):
    files = opened(base)
    actors = json.loads(files["packet.json"])["selections"]
    (pal,) = [a for a in actors.values() if a["identity"] == "Paladin"]
    (ability,) = [
        r for g, r in pal["rules"].items() if json.loads(g)[-1] == "Cure Wounds"
    ]
    require(
        "Cure Wounds" in pal["profile"]["known"] and "slot" in ability["families"],
        "no prepared touch option",
    )
    original = read_ref(ability["printRef"])
    require(
        original["source"] == "XPHB"
        and "2d8" in str(original["entries"])
        and original["level"] == 1
        and original["range"]["distance"]["type"] == "touch",
        "wrong healing version",
    )
    policy = "adventure/dismantle_policy.mjs"
    install(
        files,
        policy,
        [
            (
                "  const travel=adapter=>run(s,anchor,adapter);",
                """  const travel=adapter=>run(s,anchor,adapter);
  let usedHour=false;
  function restIfNeeded(){
    if(!rest||usedHour)return;
    // The one available hour is still in the hub, between expeditions.
    // Look at real health loss and spendable dice, not a future encounter.
    if(s.ids.some(id=>{
       const v=s.view(id).own.state;
       return v.hp>0&&!v.dead&&v.hd>0&&v.maxHp-v.hp>2;
    })){
      travel('short-rest');usedHour=true;
    }
  }""",
            ),
            (
                "             if(k===0&&rest)travel('short-rest');",
                "             restIfNeeded();",
            ),
            ("    if(k===0&&rest)travel('short-rest');", "    restIfNeeded();"),
        ],
    )
    here = Path(__file__).parent
    install(
        files,
        "adventure/dismantle.mjs",
        [
            (
                "        if(!pc(target).stable){",
                (here / "balcony_recovery.inc").read_text()
                + "\n        if(!pc(target).stable){",
            ),
        ],
    )
    return seal(output, files)


if __name__ == "__main__":
    folder = Path(os.environ["PHASE"])
    checkpoint = folder / "check-f"
    target = folder / sys.argv[1]
    target.mkdir()
    addresses = json.loads((checkpoint / "made.json").read_bytes())
    derived = {
        m: derive(checkpoint / address, target).name for m, address in addresses.items()
    }
    print(derived)
    (target / "made.json").write_bytes(encode(derived))
