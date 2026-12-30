"""Paired changes to the same room search: escort, retained notes, earlier relief, return in force."""

import json
import sys
from pathlib import Path

from . import court_inquiry, handoff_door
from . import court_patrol as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "96056f39cbce9cf3754e456bac52fd7d87c44bcdfd2687537c72b2e39c54faa9"


def files_at(parent):
    require(parent.name == PARENT, "ward")
    files = opened(parent)
    f = base.POLICY
    change(
        files,
        f,
        [
            (
                "    if(lastCourtHostile)return 'occupied return';",
                """    // No reason to send one reader back into a known fight. This
    // control returns the actual four, pays for the fight and regroups.
    if(lastCourtHostile){
      if(options.company!=='return')return 'occupied return';
      const v=p.view('wizard').visible;
      if(!party.slice(1).every(i=>v.people.some(t=>t.id===i&&t.conscious)))return 'party not assembled';
      if(!march(p,['area31','area32']))return 'court reentry';
      if(!fight(p,{rounds:16}))return 'court still contested';
      if(!march(p,['area32','area31']))return 'wounded on return';
    }
    const escort=options.company==='pair'?[id,'cleric']:[id];""",
            ),
            ("['area31','survey-north'],[id]", "['area31','survey-north'],escort"),
            ("[visits[j-1],visits[j]],[id]", "[visits[j-1],visits[j]],escort"),
            ("[post,room],[id]", "[post,room],escort"),
            ("[room,post],[id]", "[room,post],escort"),
            ("['survey-north','area31'],[id]", "['survey-north','area31'],escort"),
        ],
    )
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  const roomOf=id=>",
                """  const progress=new Map();
  const credit=(id,door)=>proposal.notes?(progress.get(id+'/'+door)??0):0;
  const roomOf=id=>""",
            ),
            (
                "&&quiet(id)&&clock()+3600<horizon?",
                "&&quiet(id)&&clock()+3600-credit(id,door)<horizon?",
            ),
            (
                "      need(this.propose(o).some(s=>s.door===d.door),'not on site');\n      return {channel:'exclusive',duration:3600,occupancy:3600,",
                """      need(this.propose(o).some(s=>s.door===d.door),'not on site');
      const remaining=3600-credit(o.actorId,d.door);
      need(remaining>0&&remaining<=3600,'wrong reading time');
      return {channel:'exclusive',duration:remaining,occupancy:remaining,""",
            ),
            (
                "notes('reading-start',{actor:id,door:k,action:ctx.actionId});",
                """notes('reading-start',{actor:id,door:k,action:ctx.actionId,retained:credit(id,k),
           companions:pcIds.filter(g=>at(g)===at(id)&&able(g))});""",
            ),
            (
                "        notes('reading-broken',",
                "        if(proposal.notes)progress.set(id+'/'+k,credit(id,k)+clock()-start.at);\n        notes('reading-broken',",
            ),
            ("start.at+3600===clock()", "start.at+3600-credit(id,k)===clock()"),
        ],
    )
    return files


def driver():
    v = base.driver()
    require(
        v.count("proposal:{lag:q.lag,")
        == v.count("reachLaboratory(p,{clockwise:")
        == 1,
        "driver",
    )
    return v.replace(
        "proposal:{lag:q.lag,", "proposal:{notes:q.company==='resume',lag:q.lag,"
    ).replace(
        "reachLaboratory(p,{clockwise:",
        "reachLaboratory(p,{company:q.company,clockwise:",
    )


def probes(v):
    q = v["q"]
    if v["stop"] == "occupied return" and q["policy"] == "assured":
        yield q | dict(dispatch="post", company="return", lag=3600)
    if any(e["kind"] == "reading-start" for e in v["research"]):
        for company in ("resume", "pair", "early"):
            yield q | dict(
                dispatch="court",
                company=company,
                lag=1800 if company == "early" else 3600,
            )


def cases(root):
    for pol in ("assured", "clear"):
        for q in court_inquiry.approaches(pol):
            v = json.loads((root / "inquiry" / (digest(q) + ".json")).read_bytes())
            require(v["q"] == q and v["code"] == base.PARENT, "prior")
            yield from probes(v)


def build(root):
    return seal(root / "vault", files_at(base.build(root)))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root, int(sys.argv[2]), build(root), driver(), "company", cases(root)
    )
