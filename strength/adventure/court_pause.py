"""One declared hour. Keep the encounter clock, a possible short rest and research distinct."""

import json
import sys
from pathlib import Path

from . import court_inquiry, handoff_door
from . import court_patrol as base
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "96056f39cbce9cf3754e456bac52fd7d87c44bcdfd2687537c72b2e39c54faa9"
OPTIONS = ("delay", "waiting", "light")


def files_at(parent):
    require(parent.name == PARENT, "different deployment")
    files = opened(parent)
    rule = read("variantrules.json", "/variantrule/195")
    require(rule["name"] == "Short Rest" and rule["source"] == "XPHB", "short rest")
    files["interruption.json"] = encode(rule)
    f = "doomvault.mjs"
    raw = files[f].decode()
    begin = raw.index("  adapters.push(mutation('read-quarter'")
    end = raw.index("  ordinary('walk',REF", begin)
    old = raw[begin:end]
    newer = old.replace(
        "  adapters.push(mutation('read-quarter'",
        """  let pauseUsed=false;
  const readerRest=()=>!pauseUsed&&proposal.pause==='light';
  function chargeHour(){
    const id=clock()+':'+(clock()+3600);
    if(!chargedRestGroups.has(id)){chargedRestGroups.add(id);projectAlert++;}
  }
  function parallelHour(id){
    restCall('begin',[id,'short']);
    restPeriods.set(id,{start:clock(),end:clock()+3600});chargeHour();
  }
  adapters.push(mutation('read-quarter'""",
    )
    newer = newer.replace(
        "occupancy:3600,payment:null,onInterrupt:true",
        "occupancy:3600,payment:null,onInterrupt:true,...(readerRest()?{rest:'short'}:{})",
    )
    newer = newer.replace(
        "      return yes();",
        "      return restPeriods.has(ctx.actorId)?{ok:true}:yes();",
    )
    newer = newer.replace(
        "        spent.set(id,",
        """        if(!pauseUsed){
          if(readerRest())parallelHour(id);
          if(proposal.pause==='delay')chargeHour();
          pauseUsed=true;
        }
        spent.set(id,""",
    )
    newer = newer.replace(
        "      const start=spent.get(id);spent.delete(id);",
        """      finishReading(ctx);
    }
  }));
  function finishReading(ctx){
      const id=ctx.actorId,k=ctx.attempt.door;
      const start=spent.get(id);spent.delete(id);""",
    )
    newer = (
        newer[: newer.index("    }\n  }));", newer.index("  function finishReading"))]
        + "  }\n"
    )
    newer = newer.replace(
        "        notes('reading-broken',",
        """        if(restPeriods.has(id)){restCall('abandon',[id]);restPeriods.delete(id);}
        notes('reading-broken',""",
    )
    newer = newer.replace(
        "  function finishReading(ctx){",
        """  function study(id,request){
    if(!pauseUsed){
      advance(Math.max(clock(),...pcIds.map(a=>turns.nextOwnTurnAt(a))));
      need(quiet(id)&&pcIds.every(a=>able(a)&&!current(a)),'not clear for declared interval');
      notes('pause-before',{actor:id,values:holdings(),alert:projectAlert});
      if(proposal.pause!=='delay'){
        for(const other of pcIds.filter(a=>a!==id)){
          const declaration=session.view(other).attempts.find(s=>s.adapterId==='short-rest');
          need(declaration&&area(other)==='31','no quiet room');
          const [quote]=session.quotes(other,declaration);session.start(quote);
        }
      }
      execute(id,request);
      notes('pause-after',{actor:id,values:holdings(),alert:projectAlert});
    }else execute(id,request);
  }
  function finishReading(ctx){""",
    )
    change(
        files,
        f,
        [
            (old, newer),
            (
                "['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))",
                """((at(o.actorId)==='area31'&&full.view(o.actorId).laboratoryCeasefire&&!full.view(o.actorId).enemies.some(g=>!g.down))
         ||(['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))))""",
            ),
            (
                "      if(d.event==='shift'){full.muster();return;}",
                """      if(d.event==='reading-credit'){
        finishReading({actorId:d.actor,attempt:{door:d.door},actionId:d.action,phase:'resolve'});return;
      }
      if(d.event==='shift'){full.muster();return;}""",
            ),
            (
                "      restReceipts.push(r.event);",
                """      if(spent.has(req.actorId)){
         const state=spent.get(req.actorId);need(clock()===state.at+3600,'premature credit');
         queue.push({event:'reading-credit',actor:req.actorId,door:roomOf(req.actorId),action:state.action});
      }
      restReceipts.push(r.event);""",
            ),
            (
                "const player=Object.freeze({listen,view:",
                "const player=Object.freeze({study,listen,view:",
            ),
        ],
    )
    change(
        files, base.POLICY, [("      p.execute(id,read);", "      p.study(id,read);")]
    )
    return files


def driver():
    raw = base.driver()
    require(
        raw.count("proposal:{lag:") == raw.count("return {q,patrol,") == 1, "bad base"
    )
    return raw.replace("proposal:{lag:", "proposal:{pause:q.pause,lag:").replace(
        "return {q,patrol,",
        """const recovery=audit.filter(e=>e.type==='rest-recovery').map(e=>[e.at,e.actorId,e.adapterId]);
 const hours=r.history.filter(e=>['pause-before','pause-after'].includes(e.kind));
 return {q,hours,recovery,patrol,""",
    )


def build(root):
    return seal(root / "vault", files_at(base.build(root)))


def probes(t):
    if t["q"]["policy"] != "assured" or not any(
        e["kind"] == "reading-start" for e in t["research"]
    ):
        return
    for k in OPTIONS:
        yield t["q"] | dict(lag=3600, dispatch="column", pause=k)


def cases(root):
    for q in court_inquiry.approaches("assured"):
        old = json.loads((root / "inquiry" / (digest(q) + ".json")).read_bytes())
        require(old["q"] == q and old["code"] == base.PARENT, "wrong input")
        yield from probes(old)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root, int(sys.argv[2]), build(root), driver(), "pause", cases(root)
    )
