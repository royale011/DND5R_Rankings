"""Prepare the full 2E approach and bound independent attempts at each gate."""

from pathlib import Path

from strength.storage import ROOT

from . import doomvault_approach_edition
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

BASE = "d9885052b30ebbe383c7df5c8566c62f2982a035ee53e357e7d0acb476dc665c"


def build(work):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external")
    base = doomvault_approach_edition.build(work)
    require(base.name == BASE, "wrong approach")
    files = opened(base)
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  function arcana(ctx,details,advantage=false){",
                """  const attempts=new Map();
  function shot(gate,stage,n,faces){
    for(let i=0;i<64;i++){
      const address=['vault/transfer/v1',seed,level,gate,attempts.get(gate),stage,n,i];
      const z=createHash('sha256').update(JSON.stringify(address)).digest().readUInt32LE();
      if(z<2**32-2**32%faces)return z%faces+1;
    }
    throw Error('bad gate roll');
  }
  function arcana(ctx,details,advantage=false){""",
            ),
            (
                "const floor=m?m.actor.p.floor.Arcana:1,faces=[dice.die(20),...(advantage?[dice.die(20)]:[])],face=",
                """if(details.operation==='disrupt')attempts.set(details.gate,(attempts.get(details.gate)??0)+1);
    const d=i=>details.operation==='disrupt'?shot(details.gate,'arcana',i,20):dice.die(20);
    const floor=m?m.actor.p.floor.Arcana:1,faces=[d(0),...(advantage?[d(1)]:[])],face=""",
            ),
            (
                "amount:dice.sum(2,6),type:'force',sourceRef:ref('black-gates')",
                "amount:shot(ctx.attempt.gate,'force',0,6)+shot(ctx.attempt.gate,'force',1,6),type:'force',sourceRef:ref('black-gates')",
            ),
        ],
    )
    return seal(work, files)


if __name__ == "__main__":
    import sys

    print(build(Path(sys.argv[1])))
