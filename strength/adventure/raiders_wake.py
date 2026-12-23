"""Observe the actual last turn again, without allowing the controller to see future recovery."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import raiders_duty as duty
from . import raiders_groups as groups
from .chain_catalog import require

POLICY = "pass/same"


def observer():
    marker = "    unitRolls:h.referee.registry.unitRolls(),"
    text = groups.driver()
    require(text.count(marker) == 1, "different watch")
    return text.replace(
        marker,
        """    last:{
      hp:h.referee.registry.pcs.map(t=>[t.id,t.actor.hp,t.actor.p.speed,t.actor.stable,!!t.actor.prone,!!t.burning,t.actor.dead]),
      next:h.referee.registry.recoveryDue(),loads:r.loans.carried,
      bodies:h.referee.registry.rows.filter(t=>!t.departed).map(t=>[t.id,t.xy,t.width,t.actor.hp,t.actor.dead,!!t.burning,t.actor.stable]),
      tents:r.state.buildings,
      recovery:log.filter(t=>t.action==='stable-recovery-scheduled'),
      exits:log.filter(t=>t.action==='raider-left').map(t=>[t.id,t.at])
    },
"""
        + marker,
    )


def cases(source, base, root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "outside project")
    root.mkdir(parents=True, exist_ok=True)
    watch = root / "raid.mjs"
    if not watch.exists():
        watch.write_text(observer())
    require(watch.read_text() == observer(), "changed observer")
    for q, program, _, prev in groups.cases(source, base, root.parent / "s1"):
        packet = json.loads(gzip.decompress(prev.read_bytes()))
        require(
            packet["input"] == q and packet["rankEligible"] is False, "missing input"
        )
        x = packet["choices"][POLICY]
        crew = any(
            s[4] and not s[3] and not s[2] and p[3] == "town"
            for s, p in zip(x["end"], x["loc"], strict=True)
        )
        residents = any(
            not dead and not hp and place == "town" and state[1]
            for (_, _, place, hp, dead), state in zip(
                x["arriving"], x["localVitals"], strict=True
            )
        )
        if (crew or residents) and not x["alive"]:
            yield q, program, prev, root / "results" / program.name / prev.name


if __name__ == "__main__":
    duty.run(
        *map(Path, sys.argv[1:4]),
        int(sys.argv[4]),
        int(sys.argv[5]) if len(sys.argv) > 5 else 0,
        (POLICY,),
        cases,
    )
