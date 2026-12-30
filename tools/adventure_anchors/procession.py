"""Derive a separate edition for the 4C mass evacuation. Keep the previous address valid."""

import json
import sys
from pathlib import Path

import bridge

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.validation import encode
from strength.storage import ROOT

HERE = Path(__file__).parent


def snapshots(parent, root):
    name = json.loads(parent["t5.json"])["base"]
    src = opened(root / name)
    actor_values(src)
    new = seal(root, src)
    for key, n in (("own-turn-binding.mjs", 3), ("t5.json", 2)):
        require(parent[key].count(name.encode()) == n, "wrong turn source")
        parent[key] = parent[key].replace(name.encode(), new.name.encode())


def actor_values(src):
    src["adventure/last_tree.mjs"] = (ROOT / "strength/adventure/last_tree.mjs").read_bytes()
    for kind in ("native_payments", "casting_inventory"):
        key = "adventure/" + kind + ".mjs"
        src[key] = b"import {lastTree} from './last_tree.mjs';\n" + src[key]
    install(
        src,
        "adventure/casting_inventory.mjs",
        [
            (
                "const view=Object.freeze({read:()=>copy(projection(id)),",
                "const cache=lastTree(copy);const view=Object.freeze({read:()=>cache(projection(id)),",
            )
        ],
    )
    install(
        src,
        "adventure/native_payments.mjs",
        [
            (
                "  function snapshot(){",
                """  const cache=lastTree(([nonce,epoch,accessRevision,inventoryRevision,body])=>{
    const state=structuredClone(body);
    return {state,inventoryRevision,version:digest([nonce,epoch,accessRevision,inventoryRevision,state])};
  });
  function snapshot(){""",
            ),
            ("const state=structuredClone({", "const body={"),
            (
                """inventory:visibleInventory});
    return {state,inventoryRevision,version:digest([nonce,epoch,access().revision,inventoryRevision,state])};""",
                "inventory:visibleInventory};return cache([nonce,epoch,access().revision,inventoryRevision,body]);",
            ),
        ],
    )
    key = "adventure/warlock_cunning.mjs"
    src[key] = b"import {lastTree} from './last_tree.mjs';\n" + src[key]
    install(
        src,
        key,
        [
            ("  function view() {", "  const cachedView=lastTree(frozen);\n  function view() {"),
            (
                "return frozen({feature:'Magical Cunning'",
                "return cachedView({feature:'Magical Cunning'",
            ),
            (
                "  function snapshot() {",
                """  let recent;
  function snapshot() {""",
            ),
            (
                "    const base=baseIO.snapshot(),state={...base.state,magicalCunning:view()};\n    return {...base,state,version:digest([base.version,epoch,state.magicalCunning])};",
                """    const base=baseIO.snapshot(),magic=view();
    if(recent&&Object.isFrozen(base)&&recent.base===base&&recent.magic===magic&&recent.epoch===epoch)
       return recent.answer;
    const state=Object.freeze({...base.state,magicalCunning:magic});
    const answer=Object.freeze({...base,state,version:digest([base.version,epoch,magic])});
    recent={base,magic,epoch,answer};return answer;""",
            ),
        ],
    )


def kernel(files, key="session.mjs"):
    files[str(Path(key).with_name("march.mjs"))] = (HERE / "march.mjs").read_bytes()
    files[key] = b"""import {narrow,stage,March} from './march.mjs';
import {isDeepStrictEqual as exact} from 'node:util';
""" + files[key]
    install(
        files,
        key,
        [
            (
                "function data(x) {",
                """const vetted=new WeakSet();
function data(x){
  if(vetted.has(x))return x;
  const out=normal(x);
  if(out!==null&&typeof out==='object')vetted.add(out);
  return out;
}
function normal(x) {""",
            ),
            (
                "return Object.freeze(Object.fromEntries(Object.keys(x).sort().map(k => [k, data(x[k])])));",
                """const keys=Object.keys(x).sort();
  if(keys.includes('__proto__'))return Object.freeze(Object.fromEntries(keys.map(k=>[k,data(x[k])])));
  const out={};
  for(const k of keys)out[k]=data(x[k]);
  return Object.freeze(out);""",
            ),
            (
                "  #snapshot(id) {\n    const s = data(callback(this.#actor(id).io, 'snapshot')());",
                """  #saved=new Map();
  #snapshot(id) {
    const live=callback(this.#actor(id).io,'snapshot')();
    const prior=this.#saved.get(id);
    if(prior&&prior.version===live?.version&&exact(prior,live))return prior;
    const s=data(live);""",
            ),
            ("    return s;\n  }\n  #all()", "    this.#saved.set(id,s);return s;\n  }\n  #all()"),
            (
                "    for (const e of this.#ledger.values()) {",
                "    this.#ledger=narrow(this.#ledger);\n    for (const e of this.#ledger.values()) {",
            ),
            (
                "    const next = new Map(this.#ledger);",
                "    const next = stage(this.#ledger,effects);",
            ),
            (
                "        for (const entity of next.values()) {",
                "        if(next instanceof March){for(const id of roots)moving.add(id);}else for (const entity of next.values()) {",
            ),
            (
                "if (this.#verification) for (const [id, row] of next) {",
                "if (this.#verification) for (const [id, row] of (next instanceof March?next.changed():next)) {",
            ),
            (
                "      this.#ledger = next;",
                "      this.#ledger = next instanceof March?next.lock():next;",
            ),
            (
                "    const seen = new Set();\n    while (e.holder",
                "    if(e.holder===null)return e.zone;\n    const seen = new Set();\n    while (e.holder",
            ),
            (
                "  position(id) { return data({...this.#ledger.get(id), at: this.#place(this.#ledger, id)}); }",
                """  zoneOf(id){return this.#place(this.#ledger,id);}
  position(id){return data({...this.#ledger.get(id),at:this.zoneOf(id)});}""",
            ),
            (
                "  #positions() { return data([...this.#ledger.keys()].map(id => this.position(id))); }",
                """  #locations=new WeakMap();
  #positions(table=this.#ledger){
    if(!this.#locations.has(table)){
      const all=[...table.keys()].map(id=>({...table.get(id),at:this.#place(table,id)}));
      this.#locations.set(table,data(all));
    }
    return this.#locations.get(table);
  }
  #capture(){const saved=this.#ledger;return ()=>this.#positions(saved);}""",
            ),
            (
                "  #observation(id, own) {",
                "  #observation(id, own) {\n    const capture=this.#capture();",
            ),
            (
                "actorId: id, now: this.#now, positions: this.#positions()",
                "actorId: id, now: this.#now, get positions(){return capture()}",
            ),
            (
                "  #context(a, phase, reason = null) {",
                "  #context(a, phase, reason = null) {\n    const capture=this.#capture();",
            ),
            (
                "this.#snapshot(a.actorId), positions: this.#positions(),",
                "this.#snapshot(a.actorId), get positions(){return capture()},",
            ),
            (
                "Object.freeze({...ctx, own: this.#snapshot(a.actorId), paid: a.paid})",
                "this.#context(a,'resolve')",
            ),
        ],
    )


def upgrade(files):
    kernel(files)
    install(
        files,
        "evacuation_t5.mjs",
        [("session?session.position(id).at:BANK", "session?session.zoneOf(id):BANK")],
    )


def build(root, mode="full"):
    folders = bridge.prepare(root)
    result = {}
    for k, p in folders.items():
        child = opened(p)
        packet = json.loads(child["column.json"])
        parent = opened(root / packet["parent"])
        # The previous rest/use claim comes from the original 4C module, not this derivative.
        old = packet["parent"]
        install(
            parent,
            "evacuation_t5.mjs",
            [
                ("evidence:sourceRef}}:{}", "evidence:'" + old + "#surveyed-T5-episode'}}:{}"),
                (
                    "LongRest:" + ("false" if k == "camp" else "true") + ",sourceRef}}:{}",
                    "LongRest:"
                    + ("false" if k == "camp" else "true")
                    + ",sourceRef:'"
                    + old
                    + "#surveyed-T5-episode'}}:{}",
                ),
            ],
        )
        packet["openingSource"] = old
        upgrade(parent)
        if mode == "full":
            snapshots(parent, root)
        packet["parent"] = seal(root, parent).name
        child["column.json"] = encode(packet)
        result[k] = seal(root, child)
    return result


if __name__ == "__main__":
    for label, path in build(Path(sys.argv[1])).items():
        print(label, path)
