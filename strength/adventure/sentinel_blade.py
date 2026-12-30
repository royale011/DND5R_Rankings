"""A real short sword is in the same starting kit as the bow. No extra purchase."""

import sys
from pathlib import Path

from . import burden_sheets, rejoin, sentinel_channel, sentinel_follow, sentinel_space
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "86d53aca3665945269556315d05201f9c4e9585226b426e0d70341ef2cad2027"


def kit():
    active = burden_sheets.kit("Rogue", 9)
    require(
        ["Shortsword", 1, 200] in active["items"]
        and ["Arrows (20)", 1, 100] in active["items"]
        and active["load100"] <= active["normal100"],
        "not a carried weapon",
    )
    return [
        active,
        read("actions.json", "/action/2"),
        read("items-base.json", "/baseitem/179"),
        *[read("class/class-rogue.json", "/classFeature/" + str(i)) for i in (24, 29)],
    ]


def build(root):
    p = sentinel_follow.build(root)
    require(p.name == PARENT, "unmatched patrol")
    f = opened(p)
    f["blade.json"] = encode(kit())
    change(
        f,
        "doomvault.mjs",
        [
            (
                "for(const id of ['shortbow','quiver','arrows'])",
                "for(const id of ['shortbow','quiver','arrows','shortsword'])",
            ),
            (
                "    unmoved:id=>",
                """    sheath:id=>{need(held.get(id).delete('shortsword'),'missing blade');inventoryRevision++;},
    unmoved:id=>""",
            ),
        ],
    )
    source = Path(__file__).with_suffix(".js.inc").read_text()
    mark = "    const bowReady=id=>"
    change(
        f,
        "doomvault_approach.mjs",
        [
            (mark, source + "\n" + mark),
            (
                "    prevent:aware(id),",
                "    drawSword:id==='rogue'&&ready(id)&&incoming.some(g=>able(g)&&visible(id,g)&&dist(id,g)<=5)&& (ammo===0||opt.close&&incoming.every(g=>!able(g)||!visible(id,g)||dist(id,g)<=5)),\n    prevent:aware(id),",
            ),
        ],
    )
    mark = "      if(a.some(is('fire-shortbow'))"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                """      if(id==='rogue'&&v.visible.drawSword){
        const draw=a.find(is('draw',{item:'shortsword',channel:'free'}));if(draw)return draw;
        const aim=a.find(is('blade-aim'));if(aim)return aim;
        for(const monster of focus){
          const attack=a.find(is('blade-strike',{target:monster.id}));if(attack)return attack;
        }
      }
"""
                + mark,
            )
        ],
    )
    return sentinel_space.amend(root, seal(root / "vault", f))


def driver():
    return sentinel_space.driver(
        sentinel_follow.driver()
        .replace("proposal:{proxy:q.proxy", "proposal:{close:q.close,proxy:q.proxy")
        .replace(
            " return {q,contest,",
            """ const edges=r.history.filter(e=>e.kind==='blade' || e.kind==='blade-aim');
 return {q,edges,contest,""",
        )
    )


def cases(records):
    for q in sentinel_channel.cases(records):
        if q["retry"] == 24:
            for flag in (False, True):
                yield q | {"close": flag}


if __name__ == "__main__":
    work = Path(sys.argv[1])
    code = build(work)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        work, int(sys.argv[2]), code, driver(), "sword", list(cases(rejoin.frozen()))
    )
