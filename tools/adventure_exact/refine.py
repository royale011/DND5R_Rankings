"""Faster reevaluation of unchanged decisions in the pinned encounter."""

from pathlib import Path

from strength.adventure.continuity_edition import install, opened, seal

HERE = Path(__file__).parent


def improve(old, out):
    blobs = opened(old)
    unit = "adventure/steading_turns.mjs"
    s = blobs[unit].decode()
    original = s[s.index(" const readCover=") : s.index(" function drop(")]
    install(
        blobs,
        unit,
        [
            (original, (HERE / "observe.inc").read_text()),
            ("  const quiet=internal", "  const travel=internal"),
            (
                "&& illuminated(p)\n      && !ally.some",
                "&& illuminated(p);\n  const quiet=travel && !ally.some",
            ),
            (
                "spells:quiet?unread:Object.keys(data.spells)",
                "spells:quiet?unread:travel?limited(i):Object.keys(data.spells)",
            ),
            (
                " function view(i,internal=false)",
                """ function limited(i){
   return Object.freeze(new Proxy([],{
     get(_,key){
       if(key!=='includes')throw Error('unregistered spell request');
       return name=>{need(name==='Healing Word','new transit option');return spellReady(i,name);};
     }
   }));
 }
 function view(i,internal=false)""",
            ),
        ],
    )
    install(
        blobs,
        "adventure/steading_geometry.mjs",
        [
            (
                "Math.hypot(...a.map((x,i)=>x-b[i]))",
                "a.length===3?Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]):Math.hypot(...a.map((x,i)=>x-b[i]))",
            ),
            (
                "const blocked=ends.filter(end=>rayBox(start,end,body)).length;",
                "let blocked=0;for(const end of ends)blocked+=Number(rayBox(start,end,body));",
            ),
            (
                "blocked>=4?1:0);}best=Math.min(best,degree);",
                "blocked>=4?1:0);if(degree>=best)break;}best=Math.min(best,degree);if(!best)break;",
            ),
        ],
    )
    # The current Session owns immutable positions, replacing the ledger on mutation.
    install(
        blobs,
        "adventure/session.mjs",
        [
            (
                "  position(id) { return data({...this.#ledger.get(id), at: this.#place(this.#ledger, id)}); }",
                """  #positionsByLedger = new WeakMap();
  position(id) {
    let cells=this.#positionsByLedger.get(this.#ledger);
    if(!cells){cells=new Map();this.#positionsByLedger.set(this.#ledger,cells);}
    if(!cells.has(id))cells.set(id,data({...this.#ledger.get(id),at:this.#place(this.#ledger,id)}));
    return cells.get(id);
  }""",
            )
        ],
    )
    # Only the reviewed Steading body provider can use this shortcut. An unchanged
    # empty grip cannot drop a second item. Equipped shields still take the full path.
    install(
        blobs,
        "adventure/casting_inventory.mjs",
        [
            (
                "identity();check(typeof assess==='function','private source custody assessment required');",
                """identity();check(typeof assess==='function','private source custody assessment required');
      let lastBare=null;
      recordBranch(()=>[],()=>{lastBare=null;});""",
            ),
            (
                "objects=held(id),life=lifeState();",
                """objects=held(id),life=lifeState();
        if(objects.length===0 && lastBare && lastBare.zone===zone &&
           lastBare.hands===people.get(id).hands && life.every((x,k)=>Object.is(x,lastBare.life[k]))) {
          return {...lastBare.receipt,at,revisionBefore:before,revisionAfter:before};
        }""",
            ),
            (
                "return copy({status:'dropped',actorId:id,at,zone,ids,retainedIds,cause,sourceRefs,",
                "const audited=copy({status:'dropped',actorId:id,at,zone,ids,retainedIds,cause,sourceRefs,",
            ),
            (
                "No armor removal or AC change.'});",
                """No armor removal or AC change.'});
        if(!objects.length)lastBare={zone,hands:people.get(id).hands,life,receipt:audited};
        return audited;""",
            ),
        ],
    )
    install(
        blobs,
        unit,
        [
            (
                " function view(i,internal=false){",
                """ const coverage=new WeakMap();
 function gapsAt(member) {
   const current=member.access();
   if(!Object.isFrozen(current))return executionCoverageFor(member).unboundPrepared.map(g=>g.resource);
   const cached=coverage.get(member);
   if(cached?.current===current)return cached.names;
   const names=Object.freeze(executionCoverageFor(member).unboundPrepared.map(g=>g.resource));
   coverage.set(member,{current,names});return names;
 }
 function view(i,internal=false){""",
            ),
            (
                "coverageGaps:executionCoverageFor(roster[i]).unboundPrepared.map(g=>g.resource)",
                "coverageGaps:gapsAt(roster[i])",
            ),
        ],
    )
    return seal(out, blobs)
