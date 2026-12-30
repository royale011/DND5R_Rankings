"""A second, signed continuation: recorded action order or public turn order, never totals."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import lane_edition as core
from . import lane_runs as sim
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

SCENARIOS = {
    "base": ("old", "omit"),
    "cover": ("normal", "retain"),
    "sign": ("normal", "observed"),
    "turn": ("normal", "public"),
    "sign-early": ("second", "observed"),
    "sign-late": ("last", "observed"),
}


def variant(dir, original):
    files = opened(original)
    install(
        files,
        core.ROOM,
        [
            (
                "    const atReveal=new Set",
                """    const declared=[], witnessed=[];
    const orderKey=i=>i<4?ids[i]:room[i-16].id;
    const atReveal=new Set""",
            ),
            (
                "          witness('inner-initiative',",
                """          declared.push({id:who,index:member?i:16+i,score:r.value+(member?day.party[i].p.stat[1]:room[i].e.m.init)});
          witness('inner-initiative',""",
            ),
            (
                "        if(boundary.kind==='encounter')events({action:'inner-entry',...startInfo});",
                """        if(boundary.kind==='encounter')events({action:'inner-entry',...startInfo});
        if(boundary.kind==='turn'){
          const order=declared.slice().sort((a,b)=>b.score-a.score||a.index-b.index).map(t=>t.id);
          need(order.length===boundary.count&&order[boundary.ordinal]===orderKey(boundary.index),'incorrect projection');
          if(!boundary.ordinal)witness('sequence',{order});
        }""",
            ),
            (
                "        const j=frame.boundary.index;",
                """        if(frame.boundary.kind==='turn'&&frame.boundary.round===1){
          const index=frame.boundary.index;
          const tap=index<4&&atReveal.has(ids[index])&&!arrived.has(ids[index])&&able(day.party[index]);
          if(tap)witness('relay-turn',{id:ids[index]});
          const noticed=index<4?(arrived.has(ids[index])||tap):frame.events.some(e=>['inner-move','Scimitar','Bite','Javelin','Morningstar','reach-shaft'].includes(e.detail?.action));
          if(noticed){witnessed.push(orderKey(index));witness('turn-seen',{id:orderKey(index)});}
        }
        const j=frame.boundary.index;""",
            ),
            (
                "      const heldCells=units(i),seen=",
                """      if(!distCell(from,summit)){
        const sequence=deal.window==='public'?declared.slice().sort((a,b)=>b.score-a.score||a.index-b.index).map(t=>t.id):witnessed.slice();
        // A signal makes timing visible to the team only when it belongs to
        // the established order. No use of an unseen actor's rolled number.
        const rivals=activeEnemies().filter(r=>lit(r.xy)&&range(r.xy,summit)<=(r.name==='Wolf'?40:30)).map(r=>r.id);
        const prior=sequence.indexOf(id);
        const precedes=who=>sequence.includes(who)?(sequence.indexOf(who)-prior+sequence.length)%sequence.length:0;
        const canPass=prior>=0&&precedes(next)>0&&rivals.every(r=>precedes(r)>precedes(next));
        const hold=deal.window==='retain'||(rivals.length&&!canPass);
        witness('gate-order',{id,next,sequence,rivals,canPass,hold:!!hold});
        if(hold)return;
      }
      const heldCells=units(i),seen=""",
            ),
            (
                "    function dangerStep(i,from,to,withdraw,why){",
                "    function dangerStep(i,from,to,withdraw,why){\n      if(deal.window==='omit')return true;",
            ),
            (
                "    function answerParty(r,from,to){",
                "    function answerParty(r,from,to){\n      if(deal.window==='omit')return;",
            ),
        ],
    )
    dir.mkdir(exist_ok=True)
    return seal(dir, files)


def cases(tag, side):
    basis, watch = SCENARIOS[tag]
    return [dict(x, window=watch) for x in sim.questions(basis, side)]


def run(work, n, keys):
    require(
        1 <= n <= 16 and set(keys) <= SCENARIOS.keys() and not work.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    if not (work / "clock.gz").exists():
        record(
            work,
            "clock",
            {
                k: variant(work / "clock", work / "stage" / name).name
                for k, name in load(work, "programs").items()
            },
        )
    programs = load(work, "clock")
    for tag in keys or SCENARIOS:
        for side in ("full", "ref"):
            rows = {}
            qs = cases(tag, side)
            for lvl in (0,) if side == "full" else (1, 2):
                key = ("order" + str(lvl or "")) if tag.startswith("sign-") else str(lvl or "main")
                p = work / "clock" / programs[key]
                verify_bundle(p, p.name)
                for x in sim.engine.work(p, [q for q in qs if not lvl or q["level"] == lvl], n):
                    v = x["q"]
                    rows[v["level"], v["seed"], v["grid"]] = x
                verify_bundle(p, p.name)
            seq = [rows[q["level"], q["seed"], q["grid"]] for q in qs]
            record(work, side + "-" + tag, seq)
            print(side, tag, len(seq), sum(x["delivered"] for x in seq), digest(seq), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
