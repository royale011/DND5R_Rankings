"""H3 attitude and locally available Guidance. No free food or repeated requests."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import advance_after as seal_post
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

PLANS = ("hostile", "touched", "neutralHelp")
p = seal_post.p


def programmes(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(parents=True, exist_ok=True)

    def build(k):
        files = opened(parent / "programs" / k)
        host = "adventure/ambush.mjs"
        files[host] = b"import {range as cellRange} from './picket_board.mjs';\n" + files[host]
        change = p.I.trial.ed.change
        change(
            files,
            host,
            [
                (
                    "  localTask('settle-wolves',",
                    (p.HERE / "advance_guidance.js.inc").read_text() + "  localTask('settle-wolves',",
                ),
                ("deal.follow==='parley'&&v.choices.length", "v.choices.length"),
                (
                    "      attempt(best.id,'settle-wolves','calm');",
                    """      if(deal.follow!=='hostile'&&canGuideH3(best.id)){
        offerTo=best.id;
        attempt('cleric','encourage-handler','guidance');
        offerTo=null;
      }
      attempt(best.id,'settle-wolves','calm');""",
                ),
                (
                    "return apply([],{id,mod,die,dc:15,passed:die+mod>=15,at:ctx.now});",
                    """const downside=deal.follow!=='neutralHelp';
    const other=downside?face(seed,20,'H3','soothe',id,'second'):null;
    const help=watchLight.guidance;
    const extra=help&&help.target===id&&help.expires>ctx.now&&eligibleHere('cleric')?
      face(seed,4,'H3','Guidance',id):0;
    const total=Math.min(die,other??die)+mod+extra;
    return apply([],{id,mod,die,other,extra,dc:15,passed:total>=15,at:ctx.now});""",
                ),
            ],
        )
        return seal(dest, files).name

    codes = {k: build(v) for k, v in load(parent, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "source changed")
    return codes


def select(home, case, side, plan):
    return [dict(q, follow=plan) for q in seal_post.select(home, "parley", case, side)]


def run(home, parent, out, n):
    require(1 <= n <= 16, "physical")
    codes = programmes(parent, out)
    for plan in PLANS:
        for case in seal_post.pre.earlier.early.LOCATIONS:
            for side in p.I.SIDES:
                key = f"{plan}-{case}-{side}"
                qs = select(home, case, side, plan)
                if not (out / (key + ".gz")).exists():
                    record(out, key, p.I.j.stage.ed.ed.grid.play(out, codes, qs, side, n))
                rows = load(out, key)
                require([r["q"] for r in rows] == qs, "wrong candidates")
                print(key, len(qs), digest(rows), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(*(Path(t) for t in sys.argv[1:4]), int(sys.argv[4]))
