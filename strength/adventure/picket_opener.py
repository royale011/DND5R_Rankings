"""At the ford the lookouts are visible. Restore the original first-volley
event keys even when the party can counterattack before the volley ends."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import picket_redirect as fix
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

p = fix.p
LOCATIONS = ("scout", "wade")
# anchor reproduces the prior first round with the common action engine.
PLANS = ("anchor", "defendLight", "answer", "answerLight", "stairs", "stairsLight", "letGo", "standFast")


def programs(prior, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    dest = out / "programs"
    dest.mkdir(parents=True, exist_ok=True)

    def build(old):
        verify_bundle(prior / "programs" / old, old)
        m = opened(prior / "programs" / old)
        p.I.trial.ed.change(
            m,
            "adventure/ambush_turns.mjs",
            [
                (
                    "let person=peer(r.id,rd,'picket-target',",
                    """let person=rd===1?peer(r.id,1,'H2-first-target',targets,id=>id,id=>dist(here(),spot(id))):
          peer(r.id,rd,'picket-target',""",
                ),
                (
                    "const draw=(size,...bits)=>dice(size,'second',rd,r.id,weapon,person,j,...bits);",
                    """const draw=(size,...bits)=>rd===1&&!melee?
            (bits[0]==='hurt'?dice(size,'harm',r.id,person,bits[1]):dice(size,'hit',r.id,person,bits[0])):
            dice(size,'second',rd,r.id,weapon,person,j,...bits);""",
                ),
                (
                    "const best=list=>peer(id,rd,'post-casualty',",
                    "const best=list=>peer(id,rd,rd===1?'H2-aid':'post-casualty',",
                ),
                (
                    "const n=dice(4,'word',id,rd,target,0)+dice(4,'word',id,rd,target,1)+a.p.prime;",
                    """const n=(rd===1?dice(4,'restore',id,target,0)+dice(4,'restore',id,target,1):
              dice(4,'word',id,rd,target,0)+dice(4,'word',id,rd,target,1))+a.p.prime;""",
                ),
                (
                    "const test=kit?null:dice(20,'aid',id,rd,target);",
                    "const test=kit?null:rd===1?dice(20,'stabilize',id,target):dice(20,'aid',id,rd,target);",
                ),
                (
                    "      if(triage(i,rd))return true;",
                    """      if(triage(i,rd))return true;
      if(rd===1){
        need(mode==='wade'||mode==='scout','not a visible approach');
        if(i===1&&deal.entry.endsWith('Light')&&held('cleric-pouch')===id&&cast(i,'Light',0)!==null){
          lamp=id;own(i,id,'Light',ref('Light'),()=>{log('lit',{id,point:spot(id),item:'cleric-pouch'});return {};});
          return true;
        }
        if(deal.entry==='anchor'||deal.entry==='defendLight'){dodge(i);return true;}
      }""",
                ),
                (
                    "const action=decision.intention(request);",
                    """const modeOfPursuit=({letGo:'none',standFast:'stand',stairs:'press',stairsLight:'press'})[deal.entry];
      const action=decision.intention((hasTrail||marked.length)&&modeOfPursuit?
        {...request,style:modeOfPursuit}:request);""",
                ),
            ],
        )
        return seal(dest, m).name

    codes = {k: build(code) for k, code in load(prior, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different first turn")
    return codes


def batches():
    return product(PLANS, LOCATIONS, p.I.SIDES)


def select(name, location, team):
    require(name in PLANS and location in LOCATIONS, "not an exposed encounter")
    return [dict(q, entry=name) for q in p.queries(team, location, "straight")]


def run(prior, out, n, plans):
    require(1 <= n <= 16, "physical cores")
    codes = programs(prior, out)
    for name, location, team in batches():
        if plans and name not in plans:
            continue
        qs = select(name, location, team)
        key = f"{name}-{location}-{team}"
        if not (out / (key + ".gz")).exists():
            replay = p.I.j.stage.ed.ed.grid.play(out, codes, qs, team, n)
            record(out, key, replay)
        rows = load(out, key)
        require([r["q"] for r in rows] == qs, "missing case")
        print(
            key,
            len(rows),
            sum(x["contact"]["operation"]["stop"] == "controlled" for x in rows),
            digest(rows),
            flush=True,
        )
    for v in codes.values():
        verify_bundle(out / "programs" / v, v)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
