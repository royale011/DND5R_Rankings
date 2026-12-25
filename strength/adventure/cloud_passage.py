"""Actual return gate, old occupant. Test two local readings without duplicating a portal."""

import sys
from pathlib import Path

from . import cloud_brief as brief
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "744fc73589ed34dfbe35feebae62047da077e81d5ab086d7709694c3655a817b"


def build(root):
    parent = root / "vault" / PARENT
    if not parent.exists():
        parent = brief.build(root)
    require(parent.name == PARENT, "wrong basis")
    f = opened(parent)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "position,onPerson,held:heldBy,able,livingCreature,currentTurn:",
                "position,onPerson,held:heldBy,able,livingCreature,closeOnDeath:proposal.closeOnDeath,currentTurn:",
            )
        ],
    )
    change(
        f,
        "keyed_gates.mjs",
        [
            (
                "return !p.closed&&(portalReading",
                "return !p.closed&&(!world.closeOnDeath||world.livingCreature(p.creator))&&(portalReading",
            )
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "  const portal=newConnection(p,'follow-lead','g33','g31');",
                """  const old=p.view('follow-lead').visible.gates.find(g=>g.id==='g33')?.portals
       .find(g=>g.active&&g.to==='g33'&&g.from==='g31');
  const portal=old?.id??newConnection(p,'follow-lead','g33','g31');""",
            ),
            (
                "for(const id of ['follow-partner','follow-lead'])if(!moved(p,id,'cross-black'",
                "for(const id of (old?['follow-lead','follow-partner']:['follow-partner','follow-lead']))if(!moved(p,id,'cross-black'",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "    const key=portal&&routePackage(portal.creator);",
                """    const bearer=portal?.from==='g31'?'follow-lead':portal?.creator;
    const key=portal&&routePackage(bearer);
    note('last-cross',{id,bearer,portal:route.portal,key:key||null,apply:route.applyOnArrival??null,creator:portal?.creator??null});""",
            ),
            ("custodian:portal?.creator??null", "custodian:bearer??null"),
            ("custodian:portal.creator", "custodian:bearer", 2),
            ("same new forward connection", "same active connection"),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        brief.driver()
        .replace(
            "proposal:{fireOnly:q.fireOnly",
            "proposal:{closeOnDeath:q.closeOnDeath,fireOnly:q.fireOnly",
        )
        .replace(
            " return {q,option,",
            """
 const transition=r.gateEvents.filter(t=>t.at>=start.at);
 const transfers=r.history.filter(e=>e.kind==='last-cross');
 return {q,transition,transfers,option,""",
        )
    )


def cases(root, inputs):
    for q in brief.cases(root, inputs):
        for closes in (True, False):
            yield q | {"closeOnDeath": closes}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    qs = list(cases(root, rejoin.frozen()))
    require(len(qs) == 48, "different transfer sample")
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), b, driver(), "passage", qs)
