"""Two bounded changes to the sealed 1E presentation layer, never to its choices."""

from pathlib import Path
import sys
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from cast_ledger import make, book
from gate_turns import swap
from pair_plan import RUNNER, sha


def assemble(src, orders, out):
    require(
        src.name == book()["edition"] and sha(orders / "run.mjs") == RUNNER,
        "different fixture",
    )
    require(not out.exists() and out.resolve().is_relative_to("/tmp"), "isolated")
    out.mkdir()
    files = opened(src)
    session = "adventure/session.mjs"
    js = files[session].decode()
    # Between emissions in one synchronous lane the simulation has already
    # stepped. Only carry a snapshot through empty effect lists. A position,
    # custody transfer or a verified observation invalidates it immediately.
    js = swap(
        js,
        "#recordNativeNPC(event,q,before,step) {",
        "#recordNativeNPC(event,q,before,step,recent) {",
    )
    js = swap(
        js,
        "    const next=this.#stage(effects,adapter);",
        """    const next=this.#stage(effects,adapter);
    const stable=stepCache&&effects.length===0;
    const after=stable&&recent?recent:this.#all();
    if(stable&&recent)counts.repeated++;""",
    )
    js = swap(
        js,
        "nativeStep:step.id,payment,before,after:this.#all(),...this.#install(next),effects,detail}));",
        """nativeStep:step.id,payment,before,after,...this.#install(next),effects,detail}));
    return stable?after:null;""",
    )
    js = swap(
        js,
        "for(const e of npcEvents??[])this.#recordNativeNPC(e,q,before,step);",
        """let current=step.after;
      for(const e of npcEvents??[])current=this.#recordNativeNPC(e,q,before,step,current);""",
    )
    js = swap(js, "  #all(){", "  #all(){counts.snapshots++;")
    files[session] = (
        """const stepCache=["step","both"].includes(process.env.D5R_READ);
export const counts={repeated:0,snapshots:0};
"""
        + js
    ).encode()
    name = "adventure/mountain_turns.mjs"
    active = files[name].decode()
    active = swap(
        active,
        "const snapshotOf=forOne();const io=",
        "let previous;const snapshotOf=forOne();const io=",
    )
    active = swap(
        active,
        "snapshot(){const state={id,name,sourceRef:m.sourceRef,hp:e.hp,",
        """snapshot(){
      views.total++;
      const bState=bridge.state(r),z=previous?.state;
      if(guardCache&&z&&z.id===id&&z.name===name&&sameLive(z.sourceRef,m.sourceRef)
          &&z.hp===e.hp&&z.dead===(e.hp<=0)&&z.zone===r.zone&&sameLive(z.point,r.point)
          &&z.progress===r.progress&&z.heldWeapon===r.weapon&&sameLive(z.ammunition,r.ammo)
          &&sameLive(z.bridgeState,bState)&&z.prone===!!r.prone&&z.reactionAvailable===(r.react&&r.e.hp>0)
          &&z.initiative===(e.order??null)&&z.role===r.role){
        views.repeated++;
        return previous;
      }
      const state={id,name,sourceRef:m.sourceRef,hp:e.hp,""",
    )
    active = swap(
        active,
        "bridgeState:bridge.state(r),prone:!!r.prone,reactionAvailable:",
        "bridgeState:bState,prone:!!r.prone,reactionAvailable:",
    )
    active = swap(
        active, "return snapshotOf(state,()=>", "return previous=snapshotOf(state,()=>"
    )
    files[name] = (
        """const guardCache=["guards","both"].includes(process.env.D5R_READ);
export const views={total:0,repeated:0};
"""
        + active
    ).encode()
    edition = seal(out, files)
    auth = make(edition)
    require(auth == dict(book(), edition=edition.name), "changed grants")
    runner = (orders / "run.mjs").read_text()
    # The source authority is identical, but the executable address and
    # the native payRef must be checked against this signed derivative.
    runner = swap(
        runner,
        "assert.equal(resolve(base).split('/').at(-1),issued.edition);",
        "const localAddress="
        + repr(edition.name)
        + ";assert.equal(resolve(base).split('/').at(-1),localAddress);",
    )
    runner = swap(
        runner,
        "payment.sourceRef===issued.edition+",
        "payment.sourceRef===localAddress+",
    )
    runner += """
const {counts}=await load('session.mjs');
const {views}=await load('mountain_turns.mjs');
writeFileSync(process.argv[4]+'.stats',JSON.stringify({counts,views}),{flag:"wx"});
"""
    (out / "run.mjs").write_text(runner)
    (out / "address").write_text(edition.name)
    print(edition.name, flush=True)


if __name__ == "__main__":
    assemble(*map(Path, sys.argv[1:4]))
