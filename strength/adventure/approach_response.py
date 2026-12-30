"""At first contact compare aid with defense in place. Do not infer escape."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import approach_post as post
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
I = post.I
CASES = ("camp", "wade", "scout")
ACTIONS = ("hold", "aid")


def build(work, parent):
    files = opened(parent)
    post.main.ed.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    function shoot(_,e,rd){",
                (HERE / "approach_response.js.inc").read_text() + "    function shoot(_,e,rd){",
            ),
            ("actors:[],shots:[],first:null", "actors:[],shots:[],replies:[],first:null"),
            (
                "edge=Number(hidden)-Number(far);",
                "edge=Number(hidden)-Number(far||defending.has(id)||prone.has(id));",
            ),
            (
                "if(amount)harm(i,amount,crit);",
                "if(amount)harm(i,amount,crit);if(!able(a))defending.delete(id);",
            ),
            ("onTurn:()=>{throw Error('passed first response')}", "onTurn:respond"),
            ("finished:()=>observedPost.first!==null", "finished:()=>false"),
            (
                "if(boundary.index<4)observedPost.first=who;",
                """if(boundary.index===0)shieldOn=false;
          if(boundary.index<4&&observedPost.first===null)observedPost.first=who;""",
            ),
            (
                "},after(){const log=frame.events;frame=null;return log;}",
                """},after(){
        observedPost.end=ids.map((id,i)=>[id,day.party[i].hp,!!day.party[i].dead,!!day.party[i].stable,
          day.party[i].successes,day.party[i].failures]);
        observedPost.kits=stock.kit;
        const log=frame.events;frame=null;return log;}""",
            ),
        ],
    )
    return seal(work, files)


def programs(source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external program")
    root = out / "programs"
    root.mkdir(exist_ok=True, parents=True)
    versions = {k: build(root, source / "programs" / v).name for k, v in load(source, "links").items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == versions, "wrong program")
    else:
        record(out, "links", versions)
    return versions


def run(source, out, n, amount):
    require(1 <= n <= 16 and 1 <= amount <= post.N, "physical cores")
    codes = programs(source, out)
    for arm in CASES:
        for side in I.SIDES:
            for mode in ACTIONS:
                qs = [dict(q, response=mode) for q in post.queries(side, arm, amount)]
                k = f"{arm}-{side}-{mode}"
                if not (out / (k + ".gz")).exists():
                    rows = I.j.stage.ed.ed.grid.play(out, codes, qs, side, n)
                    record(out, k, rows)
                rows = load(out, k)
                require([x["q"] for x in rows] == qs, "wrong first response")
                print(
                    k, len(rows), sum(bool(r["contact"]["replies"]) for r in rows), digest(rows), flush=True
                )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
