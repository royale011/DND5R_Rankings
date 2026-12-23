"""Postponing the first offer. The party sees injuries, never how long the foe will stay."""

import sys
from pathlib import Path

from . import handoff_door, terms
from . import truce_relief as relief
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

PARENT = "1eb75d441aab960a873a4885ad363161a6931eda1780ad7749e290ad65c8ae6d"
OPTIONS = {
    "wait-brief": ("assured", "first"),
    "wait": ("assured", "second"),
    "wait-half": ("half", "second"),
}


def files_at(parent):
    require(parent.name == PARENT, "different speaker")
    files = opened(parent)
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "  function propose(id,v){",
                """  // Decide on the public Bloodied condition on arrival, never on exact HP.
  let holdOffer=p.view('wizard').visible.enemies.some(e=>e.id==='phaia'&&!e.down&&!e.bloodied);
  function propose(id,v){
    if(holdOffer)return null;""",
            ),
            (
                "  // If neither could speak on arrival,",
                """  if(arrived&&holdOffer){
    holdOffer=false;
    p.turn('wizard',v=>{
      const d=help('wizard',v);if(d)return d;
      if(!v.visible.enemies.some(e=>e.id==='phaia'&&!e.bloodied&&!e.down))return null;
      return missiles(v,4)??missiles(v,3)??missiles(v,2)??missiles(v,1)??missiles(v,5)??
        v.attempts.find(is('cast-fire-bolt',{target:'phaia'}))??null;
    });
    if(!p.view('wizard').visible.laboratoryCeasefire)p.turn('cleric',v=>help('cleric',v)??propose('cleric',v));
  }
  // If neither could speak on arrival,""",
            ),
            (
                "p.turn(id,v=>propose(id,v));",
                "p.turn(id,v=>help(id,v)??propose(id,v));",
            ),
        ],
    )
    return files


def build(root):
    return seal(root / "vault", files_at(relief.build(root)))


def cases(label):
    policy, period = OPTIONS[label]
    for q in terms.registered(policy):
        yield q | dict(response=period, pace=label)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        build(root),
        relief.driver(),
        "pressure",
        [q for k in OPTIONS for q in cases(k)],
    )
