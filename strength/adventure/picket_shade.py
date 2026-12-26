"""Pay for Light on real equipment before contact. Retain a western-bank interruption."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import picket_opener as early
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

p = early.p


def build(root, source):
    files = opened(source)
    change = p.I.trial.ed.change
    change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "permissions.accepted&&held(striker)==='cleric'?striker:",
                "(permissions.accepted||deal.shaded)&&held(striker)==='cleric'?striker:",
            ),
            (
                "litSteel=permissions.accepted&&held(striker)==='cleric'",
                "litSteel=(permissions.accepted||deal.shaded)&&held(striker)==='cleric'",
            ),
            (
                "  localTask('pass-light',",
                """  localTask('close-tinder','Light',id=>id==='cleric'&&!!deal.shaded&&litSteel&&light>s.now&&
    here(id,'threshold')&&held(striker)===id&&held(id+'-tinderbox')===id&&!trip.look,()=>apply(),
    ctx=>{trip.caveLamp.covered=ctx.now;});
  localTask('pass-light',""",
            ),
            (
                "    paidRoad('look-outside');",
                """    const before=s.now;
    need(driver!=='cleric'&&held(striker)==='cleric'&&held('cleric-tinderbox')==='cleric','absent gear');
    const paid=key=>{
      const who='cleric',d=view(who).attempts.find(x=>x.adapterId===key);
      need(d,'unavailable '+key);
      const span=start(who,d);wait(s.now+span);
      const r=lastAction(who);
      need(span===6&&r?.status==='completion'&&r.adapterId===key,'unpaid '+key);
      return r.at;
    };
    const castAt=paid('light');
    need(litSteel&&light===castAt+H,'wrong object');
    trip.caveLamp={who:'cleric',before,castAt,item:striker,expires:light,covered:null};
    if(deal.shaded==='alarm'){
      const sight=perimeter({post:true,noise:true,cross:'none'});
      trip.look={who:'cleric',at:s.now,start:before,crew:atWork(),sight,body:body(),light,stock:{...stock}};
    }else{
      paid('close-tinder');paidRoad('look-outside');
    }
    trip.look.preparation=trip.caveLamp;""",
            ),
        ],
    )
    change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "let lamp=null,continuing=false,recall=false;",
                """let lamp=deal.shaded==='alarm'?'cleric':null,continuing=false,recall=false;
    need(lightUntil()>now+6*limit,'light will not last');
    function uncover(i){
      if(i!==1||lamp)return;
      need(held('priest-fire-steel')==='cleric'&&held('cleric-tinderbox')==='cleric'&&lightUntil()>frame.now,'no lantern');
      lamp='cleric';
      log('uncover',{id:lamp,item:'priest-fire-steel',interaction:1});
    }""",
            ),
            ("      if(triage(i,rd))return true;", "      uncover(i);\n      if(triage(i,rd))return true;"),
        ],
    )
    return seal(root, files).name


def programs(old, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    folder = out / "programs"
    folder.mkdir(parents=True, exist_ok=True)
    codes = {k: build(folder, old / "programs" / h) for k, h in load(old, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different equipment")
    return codes


def batches():
    yield from product(("covered", "coveredSteps"), early.LOCATIONS, p.I.SIDES)
    yield from product(("alarm",), ("camp",), p.I.SIDES)


def select(name, place, team):
    require((name, place, team) in batches(), "not reviewed")
    if name == "alarm":
        return [dict(q, shaded=name) for q in p.queries(team, place, "routine")]
    return [
        dict(q, shaded=name) for q in early.select("answer" if name == "covered" else "stairs", place, team)
    ]


def run(old, out, n):
    require(1 <= n <= 16, "physical")
    codes = programs(old, out)
    for plan, case, team in batches():
        qs = select(plan, case, team)
        key = f"{plan}-{case}-{team}"
        if not (out / (key + ".gz")).exists():
            rows = p.I.j.stage.ed.ed.grid.play(out, codes, qs, team, n)
            record(out, key, rows)
        data = load(out, key)
        require([x["q"] for x in data] == qs, "incomplete approaches")
        print(
            key,
            len(qs),
            sum(x["contact"]["operation"]["stop"] == "controlled" for x in data),
            digest(data),
            flush=True,
        )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
