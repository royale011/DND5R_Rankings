"""Separate contact points for opposing combatants at the same court landmark."""

import sys
from pathlib import Path

from . import rejoin, sentinel_rules
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "acb207ebd0992a86ee8a45436e9c91583bdf6f9c6a84cf777d92631fa0eab10f"


def amend(root, source):
    files = opened(source)
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "  const pointDist=",
                """  const closeLanes=['near-centre','near-left','near-right'];
  const pointDist=""",
            ),
            (
                "Math.max(a===b?0:5,pointDist(coords(a),coords(b)))",
                "Math.max(a===b?0:5,closeLanes.includes(at(a))||closeLanes.includes(at(b))?rule.distance(coords(a),coords(b)):pointDist(coords(a),coords(b)))",
            ),
            (
                "  link(stage,threshold,30);link(threshold,'area32',30);",
                """  link(stage,threshold,30);link(threshold,'area32',30);
  for(const [i,k] of closeLanes.entries()){
    loc(k,'32',B,[-5,[0,-5,5][i],0]);link(threshold,k,25);
  }""",
            ),
            (
                "if(at(id)===threshold&&empty(id)&&intruders.some(g=>able(g)&&visible(id,g)))return 'area32';",
                """if(at(id)===threshold&&empty(id)&&intruders.some(g=>able(g)&&visible(id,g))){
        const lane=closeLanes.find(k=>!incoming.some(other=>at(other)===k&&able(other)));
        if(!lane)throw Error('no free approach square');
        return lane;
      }""",
            ),
            (
                "      if(armedCells.has(ctx.actorId)){",
                """      if(closeLanes.includes(payload.to)){
        const from=place(payload.from).xyz,to=place(payload.to).xyz;
        note('close-step',{actor:ctx.actorId,lane:payload.to,from,to,feet:rule.distance(from,to),speed:body(ctx.actorId).speed});
      }
      if(armedCells.has(ctx.actorId)){""",
            ),
        ],
    )
    return seal(root / "vault", files)


def driver(text=None):
    return (text or sentinel_rules.driver()).replace(
        " return {q,",
        """ const approachMoves=r.history.filter(e=>e.kind==='close-step');
 return {q,approachMoves,""",
    )


def build(root):
    base = sentinel_rules.build(root)
    require(base.name == PARENT, "changed order")
    return amend(root, base)


def cases(inputs):
    return (q for q in sentinel_rules.variations(inputs) if q["proxy"] == "one")


if __name__ == "__main__":
    work = Path(sys.argv[1])
    path = build(work)
    print(path.name, digest(driver()), flush=True)
    rejoin.execute(
        work, int(sys.argv[2]), path, driver(), "contact", list(cases(rejoin.frozen()))
    )
