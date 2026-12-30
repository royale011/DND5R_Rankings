"""Two actual trips with independent skills. The caster follows the returned scout."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_limits, road_rejoin, road_relief, road_search
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
SCRIPT = "team"


def build(root, parent):
    files = opened(parent)
    road_limits.install(files)
    files["adventure/road_pair.mjs"] = (HERE / "road_pair.mjs").read_bytes()
    change(
        files,
        "adventure/road_meet.mjs",
        [
            ("r.id!=='warlock'", "r.id!=='rogue'"),
            (
                "return v.spells.includes('Mage Hand') ? 'succeed' : 'no-tool';",
                "return 'succeed';",
            ),
        ],
    )
    change(
        files,
        "adventure/road_signal.mjs",
        [
            ("const [wizard,priest,scout]=pcs;", "const [wizard,priest,,scout]=pcs;"),
            ("if(!dead||!v.spells.includes('Mage Hand'))", "if(!dead)"),
        ],
    )
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {joint} from './road_pair.mjs';\nimport {readFileSync}",
            ),
            (
                " const corridor=['gateIn'",
                """ const tandem=joint({pcs,orders,clock,moveBody,navigate,note,missing,own,silenceAt,
    blockedSound,stock,knowledge,geometry});
 const corridor=['gateIn'""",
            ),
            (
                "if(relay.turn(r,v,budget)||relief(r,v,budget))",
                "if(tandem.move(r,v,budget)||relay.turn(r,v,budget)||relief(r,v,budget))",
            ),
            (
                "const boulder=r.area==='outside'&&distance(r.xy,[585,-35,0])<EPS;",
                """const boulder=r.area==='outside'&&distance(r.xy,[585,-35,0])<EPS ||
        r.directions&&r.area==='camp'&&distance(r.xy,[590,-900,0])<EPS;""",
            ),
            (
                "      if(r.unproductive){",
                """      if(r.hasDirections){tandem.report(r);return true;}
      if(r.unproductive){""",
            ),
            (
                "  if(choice.kind==='hand-open'||choice.kind==='hand-retrieve'){",
                """  if(choice.kind==='hand-open'&&r.id==='rogue'){
      tandem.collect(r);return true;
  }
  if(choice.kind==='hand-open'||choice.kind==='hand-retrieve'){""",
            ),
            (
                "if(choice.kind==='study-barrel'){own(r,'Study barrel image'",
                """if(choice.kind==='study-barrel'){
    if(r.directions && process.env.STEADING_GUIDE==='use' && !r.usedSupport &&
       !r.actor.con && spellReady(r.pc,'Guidance')){
      const rank=cast(r,'Guidance');
      if(rank!==null){
        own(r,'Guidance',data.spells.Guidance.sourceRef,()=>{
          r.usedSupport=true;
          effects.add('Guidance',r,clock()+60,{concentration:true,target:r.id,skill:'Investigation'});
          return {target:r.id,rank,skill:'Investigation',until:clock()+60};});
        return true;
      }
    }
    own(r,'Study barrel image'""",
            ),
            (
                "const q=check(r,'Investigation',15);if(q.passed)",
                """const q=check(r,'Investigation',15);
      const active=effects.current('Guidance').find(e=>e.caster===r&&e.target===r.id&&e.skill===q.skill);
      if(active){
        q.unassisted=q.total;q.guidance=day.rd[r.pc].die(4);q.total+=q.guidance;q.passed=q.total>=q.dc;
      }
      if(q.passed)""",
            ),
        ],
    )
    return seal(root / "units", files)


def subjects():
    for s in road_relief.subjects():
        if s["latch"] == "quiet":
            for skill in ["none", "use"]:
                yield s | {"guidance": skill}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    parent = road_search.build(
        root, road_rejoin.build(root, ed.program(root, ed.source(root)))
    )
    code = build(root, parent)
    trials.execute(root, int(sys.argv[2]), code, SCRIPT, "team", subjects())
