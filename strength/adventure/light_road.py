"""Run the pinned 3A actors directly. No change to turns, geometry or rewards."""

from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.storage import ROOT

BASE = "1b07a38423322d5dca50cbfd1556f9fa893ae0c82bc8065961d8c4483b3b6e49"
HERE = Path(__file__).parent


def build(parent, work, *, compact=True):
    require(
        parent.name == BASE and not work.resolve().is_relative_to(ROOT.resolve()),
        "unknown encounter or in-tree pack",
    )
    work.mkdir(exist_ok=True, parents=True)
    files = opened(parent)
    turns = "adventure/steading_turns.mjs"
    session = "adventure/session.mjs"
    files["adventure/road_cover.mjs"] = (HERE / "road_cover.mjs").read_bytes()
    files[turns] = b"import {coverReader} from './road_cover.mjs';\n" + files[turns]
    install(
        files,
        turns,
        [
            ("function visible(a,b){", "function visible(a,b,cover=null){"),
            (
                "if(creatureCover(a,b,bodies()).total)return false;",
                "if(cover ? cover(a,b) : creatureCover(a,b,bodies()).total)return false;",
            ),
            (
                "function observe(){for(const p of pcs)",
                "const readCover=coverReader(creatureCover);\n function observe(){const cover=readCover(bodies());for(const p of pcs)",
            ),
            ("group.every(r=>visible(p,r))", "group.every(r=>visible(p,r,cover))"),
            (
                "for(const r of rows)if(visible(p,r)){k.seen",
                "for(const r of rows)if(visible(p,r,cover)){k.seen",
            ),
            (
                "function contacts(p){return bodies().filter(b=>b!==r&&intersects({...r,xy:p},b));}",
                "function contacts(p){const body={...r,xy:p};return bodies().filter(b=>b!==r&&intersects(body,b));}",
            ),
            (
                "function status(){const forces=forceIds.map(",
                "function forcesNow(){return forceIds.map(",
            ),
            (
                "  return {started,done,stopReason,round,forces,",
                " }\n function status(){const forces=forcesNow();return {started,done,stopReason,round,forces,",
            ),
        ],
    )
    require(files[turns].count(b"status().forces") == 5, "new source status consumer")
    files[turns] = files[turns].replace(b"status().forces", b"forcesNow()")
    # The ledger is replaced on commits, and all returned positions are
    # already recursively frozen. Never retain the result across commits.
    install(
        files,
        session,
        [
            (
                "#positions() { return data([...this.#ledger.keys()].map(id => this.position(id))); }",
                """#places = null;
  #positions() {
    if(this.#places?.ledger!==this.#ledger){
      this.#places={ledger:this.#ledger, positions:data([...this.#ledger.keys()].map(id=>this.position(id)))};
    }
    return this.#places.positions;
  }""",
            )
        ],
    )
    install(
        files,
        turns,
        [
            ("import {coverReader}", "import {coverReader,byTarget}"),
            (
                "const item=stock.inventory?.inspect(e.itemId),holder=item?.holder&&byId.get(item.holder)",
                "const owner=stock.inventory?.lightHolder(e.itemId),holder=owner&&byId.get(owner)",
            ),
            (
                "function visible(a,b,cover=null){",
                "function visible(a,b,cover=null,light=illuminated){",
            ),
            (
                "return illuminated(b)&&(distance(a.xy,b.xy)<=120",
                "return light(b)&&(distance(a.xy,b.xy)<=120",
            ),
            (
                "function observe(){const cover=readCover(bodies());",
                "function observe(){const cover=readCover(bodies()),light=byTarget(illuminated);",
            ),
            (
                "group.every(r=>visible(p,r,cover))",
                "group.every(r=>visible(p,r,cover,light))",
            ),
            (
                "for(const r of rows)if(visible(p,r,cover))",
                "for(const r of rows)if(visible(p,r,cover,light))",
            ),
            (
                "firstSeenHalt=pcs.every(p=>forceIds[0].every(id=>visible(p,byId.get(id))))",
                "const cover=readCover(bodies());firstSeenHalt=pcs.every(p=>forceIds[0].every(id=>visible(p,byId.get(id),cover)))",
            ),
            (
                "function spellReady(i,n,min=0){const m=roster[i],s=m.io.snapshot(),row=data.spells[n];",
                "function spellReady(i,n,min=0){const m=roster[i],row=data.spells[n];let own;",
            ),
            (
                "rank:min||undefined}},s).some(q=>q.cost.rank>=min)",
                "rank:min||undefined}},own??=m.io.snapshot()).some(q=>q.cost.rank>=min)",
            ),
        ],
    )
    install(
        files,
        "adventure/casting_inventory.mjs",
        [
            (
                "forActor,adapters,bindSession,evidenceIdentity,inspect:",
                "forActor,adapters,bindSession,evidenceIdentity,lightHolder:id=>stock.get(id)?.holder,inspect:",
            ),
        ],
    )
    # The source packet is fixed at module load. Preserve the original
    # ambiguity rule, including a null answer for duplicate print names.
    install(
        files,
        "adventure/native_source.mjs",
        [
            (
                "const index={sources:rows.map(r=>r.ref),print:n=>unique(packet.index.spells.filter(r=>r.ref.name===n)),",
                """const spellPrints=new Map();
  for(const item of packet.index.spells){
    const key=item.ref.name;
    spellPrints.set(key,spellPrints.has(key)?null:item.ref);
  }
  const index={sources:rows.map(r=>r.ref),print:n=>spellPrints.get(n)??null,""",
            ),
        ],
    )
    if compact:
        # Copies used exclusively in the audit. Do not touch the live
        # snapshots that authorize an option or verify a transaction.
        install(
            files,
            session,
            [
                (
                    "const lane=this.#nativeLane,before=this.#all();",
                    "const lane=this.#nativeLane;",
                ),
                (
                    "this.#nativeFields({...q,before,after:this.#all()})",
                    "this.#nativeFields({...q})",
                ),
                (
                    "#recordNativeNPC(event,q,before,step)",
                    "#recordNativeNPC(event,q,step)",
                ),
                (
                    "this.#recordNativeNPC(e,q,before,step)",
                    "this.#recordNativeNPC(e,q,step)",
                ),
                (
                    "nativeStep:step.id,payment,before,after:this.#all(),...this.#install(next)",
                    "nativeStep:step.id,payment,...this.#install(next)",
                ),
            ],
        )
    return seal(work, files)
