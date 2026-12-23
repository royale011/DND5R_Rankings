"""Preserve the old response. Also call the existing post-fight medic when the
crossing-turn attacks cleared the room without entering the combat loop."""

import json
import sys
from pathlib import Path

from . import handoff_door, roving, roving_front
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "f985113c3bdf6fba87f35bc17efb47c062ace3169761767f7c3a342a6ef2079d"


def eligible(v):
    t = v["boundary"][0]["at"] + 6
    # A conservative superset. No second volley if combat was already over.
    # A dead/unconscious cleric cannot use Healing Word on herself.
    return any(
        e["kind"] == "fallen" and e["at"] == t and e["actor"] in ("warlock", "rogue")
        for e in v["care"]
    ) and not any(e[0] > t for e in v["salvos"])


def build(root):
    parent = roving_front.build(root)
    require(parent.name == PARENT, "wrong response")
    f = opened(parent)
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                """    if(!fight(p,{rounds:16,returning:true}))return false;
  }""",
                """    if(!fight(p,{rounds:16,returning:true}))return false;
  }else regroup(p);""",
            )
        ],
    )
    return seal(root / "vault", f)


def plans(get):
    for q in roving_front.cases(roving.sources()):
        row = get(q)
        require(
            row["code"] == PARENT
            and row["driver"] == digest(roving_front.driver())
            and row["q"] == q,
            "response",
        )
        if eligible(row):
            yield q


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, flush=True)

    def get(q):
        return json.loads((root / "response" / (digest(q) + ".json")).read_bytes())

    handoff_door.execute(
        root, int(sys.argv[2]), code, roving_front.driver(), "triage", plans(get)
    )
