"""Compare the same known party before and after the missing level-specific resources."""

import json
import sys
from pathlib import Path

from . import handoff_characters as ready
from . import handoff_door as door
from . import handoff_follow as follow
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent

SOURCES = {
    "Shortbow": (
        "items-base.json",
        "/baseitem/177",
        "b24452deecf7c5a3da9d44e1fc16a4e6f76f749ee33ded7861871ecb3496dd4b",
    ),
    "Arrows": (
        "items-base.json",
        "/baseitem/7",
        "f6cc8fa608fd86b395a82e44239d6404db41786297f39879c54155984c830857",
    ),
    "Quiver": (
        "items.json",
        "/item/1786",
        "bc8ff60934b73132968d68d9d6baf3b79ad4740c7fc50664047d92ee2201cb49",
    ),
    "Rogue": (
        "class/class-rogue.json",
        "/class/1",
        "7694ca88a1c2c71c9bbcb3c79b1a96d266765cb4a2229fd07aa2df6a76d5a078",
    ),
    "Sneak Attack": (
        "class/class-rogue.json",
        "/classFeature/24",
        "409139985f008cc1dfc0ad9dbc8f567eb6b473742085035e8906313f54f33ff7",
    ),
    "Steady Aim": (
        "class/class-rogue.json",
        "/classFeature/29",
        "333ce603ff07f93b5ca911d297be4f56f7444a3788877f6ad6355ccd8118d047",
    ),
}


def gear(files):
    b = json.loads(files["doomvault.json"])
    for k, (file, ptr, stamp) in SOURCES.items():
        v = read(file, ptr)
        require(digest(v) == stamp, "old equipment " + k)
        b["rules"][k] = dict(
            ref="5etools-src/data/" + file + "#" + ptr, sha256=stamp, row=v
        )
    require(
        all(
            row[0]["toRoll"] == [{"number": 5, "faces": 6}]
            for row in b["rules"]["Rogue"]["row"]["classTableGroups"][0]["rows"][8:10]
        ),
        "wrong dice",
    )
    files["doomvault.json"] = encode(b)
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  held.get('phaia').add('phaia-key');",
                """  for(const id of ['shortbow','quiver','arrows'])initialItems.push({id,kind:'item',holder:'rogue'});
  held.get('rogue').add('shortbow');
  held.get('phaia').add('phaia-key');""",
            ),
            (
                "    gateState:()=>gates,",
                """    unmoved:id=>turnLease?.actorId===id&&!turnLease.moved,
    stopMovement:id=>{need(turnLease?.actorId===id&&!turnLease.moved,'aim after movement');turnLease.movement=0;},
    gateState:()=>gates,""",
            ),
        ],
    )
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "  const intruders=",
                "  let ammo=20,aimed=null,fired=null;\n  const intruders=",
            ),
            (
                "    ordinary('2e-dodge',",
                (HERE / "barracks_attack.js.inc").read_text()
                + "    ordinary('2e-dodge',",
            ),
            (
                "return {sourceRef:ref('Attack'),actor,target,distance,faces,mod,ac,hit,critical:",
                "return {sourceRef:ref('Attack'),actor,target,distance,faces,mod,ac,hit,edge:adv===dis?0:adv?1:-1,critical:",
            ),
            (
                "    hazard:area(id)",
                """    // Fixed zone firing lanes, populated only from visible allies.
    unsafe:[...new Set(visibleTargets(id).map(at))].filter(point=>
      pcIds.some(g=>(id===g||visible(id,g))&&area(id)===area(g)&&pointDist(coords(g),place(point).xyz)<=20)),
    hazard:area(id)""",
            ),
        ],
    )


def policy(files):
    f = "doomvault_approach_policy.mjs"
    change(
        files,
        f,
        [
            (
                "const fire=posts[0]&&a.filter",
                "const fire=posts[0]&&!v.visible.unsafe.includes(posts[0])&&a.filter",
            ),
            (
                "      for(const op of ['cast-eldritch-blast','cast-sacred-flame','cast-magic-missile','2e-unarmed']){",
                """      const focus=seen.slice().sort((a,b)=>Number(b.id==='troll35')-Number(a.id==='troll35'));
      if(a.some(is('fire-shortbow'))&&a.some(is('aim-bow')))return a.find(is('aim-bow'));
      for(const op of ['fire-shortbow','cast-eldritch-blast','cast-sacred-flame','cast-fire-bolt','cast-magic-missile','2e-unarmed']){""",
            ),
            (
                "for(const t of seen){const d=a.find",
                "for(const t of focus){const d=a.find",
            ),
            (
                "if(!fight(p,{evade:['troll35']}))",
                "if(!fight(p,{rounds:12,evade:process.env.VAULT_POLICY==='hold'?[]:['troll35']}))",
            ),
            ("if(!fight(p,{rounds:4,evade:", "if(!fight(p,{rounds:10,evade:"),
        ],
    )


def build(root, tactic):
    # The observer does not set target priorities from local results.
    guard = follow.build(root) if tactic != "post" else door.build(root)
    upgraded = ready.bind(guard, ready.caster(root / "vault"), root / "vault")
    files = opened(upgraded)
    gear(files)
    policy(files)
    return seal(root / "vault", files)


def driver(tactic):
    text = follow.driver() if tactic != "post" else door.driver()
    text = text.replace(
        "const day=openDoomvault",
        """process.env.VAULT_POLICY=q.tactic;
 const day=openDoomvault""",
    )
    return text.replace(
        "return {q,start,phases,stop,line,earlier,foe,problem,",
        """const shots=r.history.filter(e=>e.kind==='shoot').map(e=>[e.at,e.actor,e.target,e.ammo,e.advantage,e.threat,e.roll.edge,e.assist,e.ambush,e.damage,e.roll.hit]);
 const spells=audit.filter(e=>e.type==='completion'&&e.adapterId.startsWith('cast-')).map(e=>[e.at,e.actorId,e.adapterId,e.declaration?.rank,e.declaration?.route,e.declaration?.target]);
 const troll=r.history.filter(e=>e.kind==='troll-regeneration').map(e=>[e.at,e.before,e.after,e.dead]);
 const last=r.positions.find(e=>e.id==='troll35');
 return {q,start,phases,stop,line,earlier,foe,problem,shots,spells,troll,last,""",
    )


def plans(tactic):
    for q in door.plans():
        if q["post"] == "far":
            yield q | {"tactic": tactic}


def run(root, n, tactic, limit):
    require(tactic in ("post", "chase", "hold"), "unreviewed")
    c = build(root, tactic)
    door.execute(
        root, n, c, driver(tactic), "equipped-" + tactic, list(plans(tactic))[:limit]
    )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        sys.argv[3],
        int(sys.argv[4]) if len(sys.argv) > 4 else None,
    )
