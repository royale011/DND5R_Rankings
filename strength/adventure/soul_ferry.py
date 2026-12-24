"""One key leaves with the escort. Compare a real second key at the receiving gate."""

import sys
from pathlib import Path

from . import handoff_door
from . import soul_journey as road
from . import soul_site as altar
from . import soul_snapshot as start
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent
PARENT = "c963e1690cfe41c96fad874318fa978f43a0030ddb3034c30df0a27b83bd95a5"


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = altar.build(root)
    require(path.name == PARENT, "changed laboratory")
    f = opened(path)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  ordinary('present-remains',",
                """  let warned=false;
  ordinary('arrange-pickup',REF,o=>appeal&&!warned&&o.actorId===rescuer&&at(rescuer)==='area31'&&at('rogue')==='area31'&&
    able('rogue')&&able(rescuer)?[{}]:[],()=>yes(),()=>{warned=true;notes('arranged',{receiver:'rogue'});},{kind:'exclusive',duration:6});
  ordinary('present-remains',""",
            ),
            (
                "    full?.reconcile();",
                """    full?.reconcile();
    if(!ticket&&armed&&clock()<armed.at+6&&at(funeral)==='g33-rim'&&at(rescuer)==='g33-rim'&&
        full.visible(funeral,rescuer)&&body(funeral).react&&current(funeral)?.id===armed.turn){
      const g=gates.portals().find(p=>p.active&&p.from==='g33'&&p.to==='g31'&&p.creator===rescuer&&p.createdAt===clock());
      if(g){
        ticket='on-open-'+g.id;
        session.declareOpportunity({actorId:funeral,id:ticket,sourceRef:'5etools-src/data/actions.json#/action/35',at:clock(),until:armed.at+6});
      }
    }""",
            ),
            (
                "  const ledger=()=>",
                (HERE / "soul_step.js.inc").read_text() + "  const ledger=()=>",
            ),
            (
                "proposal.onSite&&!full.view(o.actorId).enemies.some(e=>!e.down)",
                "proposal.onSite&&!full.view(o.actorId).enemies.some(e=>!e.down&&!(cleared&&e.id==='phaia'))",
            ),
            (
                "!bound&&presentBody(o.actorId)&&proposal.accepts",
                "!bound&&paid&&at(rescuer)==='gatehouse'&&presentBody(o.actorId)&&proposal.accepts",
            ),
            (
                "  const ledger=()=>({bound,",
                "  const ledger=()=>({permission:warned,bound,",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    script = road.driver()
    offer = """    select(p,id,'offer-load');"""
    begin = "    touch('stow',{item:'rebel-key'});"
    require(script.count(offer) == script.count(begin) == 1, "changed load")
    return (
        script.replace(
            "proposal:{load:",
            "proposal:{confirmed:q.confirmed,accepts:q.willing,onSite:q.admission,load:",
        )
        .replace(
            begin,
            """    const R='rogue',relay=['partner','no-confirmation'].includes(q.formation);
    if(relay){
      go('area31');
      touch('arrange-pickup');
      go('area32');
      assert.ok(walkTo(p,R,'area32'));
      // Search for an available key in this zone. No lookup of hidden attunements.
      const found=chooseOne(p,R,d=>d.adapterId==='take'&&d.item.startsWith('key-'));
      assert.ok(found);
      assert.ok(walkTo(p,R,'area31'));
      assert.ok(walkTo(p,R,'g31-rim'));
    }
"""
            + begin,
        )
        .replace(offer, (HERE / "soul_ferry.js.inc").read_text())
        .replace(
            "transfer={when,moves,",
            """transfer={when,moves,
     evidence:rr.gateEvents.filter(e=>e.at>when),
     log:day.session.audit().slice(mark).filter(e=>e.type==='completion'&&[W,C,'rogue'].includes(e.actorId))
       .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.to??e.declaration?.target??e.declaration?.item??null]),
     states:rr.positions.filter(x=>[W,C,'rogue'].includes(x.id)),keys:rr.keys.filter(x=>['rebel-key','key-troll'].includes(x.id)),
     returnEvent:rr.history.filter(e=>['conditional-return','shelter','step-ready','step-used'].includes(e.kind)),""",
        )
    )


def cases(calls):
    for q, _ in calls.values():
        for name in ("alone", "partner", "ready", "no-confirmation"):
            yield road.request(q, "lift") | {
                "formation": name,
                "admission": True,
                "willing": True,
                "confirmed": name != "no-confirmation",
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        code,
        driver(),
        sys.argv[3] if len(sys.argv) > 3 else "ferry",
        cases(start.calls()),
    )
