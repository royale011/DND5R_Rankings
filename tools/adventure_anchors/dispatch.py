"""Share already validated projections; leave all scene rules, dice, actions and NPC operations in place."""

import json
from pathlib import Path

import procession

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.storage import ROOT


def local_snapshot(files, source):
    install(
        files,
        source,
        [
            (
                "  position(id){return data({...this.#ledger.get(id),at:this.zoneOf(id)});}",
                """  #byLedger=new WeakMap();
  position(id){
    let entries=this.#byLedger.get(this.#ledger);
    if(!entries){entries=new Map();this.#byLedger.set(this.#ledger,entries);}
    if(!entries.has(id))entries.set(id,data({...this.#ledger.get(id),at:this.zoneOf(id)}));
    return entries.get(id);
  }""",
            )
        ],
    )


def facts(native):
    file = "adventure/information.mjs"
    # A memory may expire without an insertion. Never cache by ledger length.
    install(
        native,
        file,
        [
            (
                "function copy(x) {",
                """const admitted=new WeakSet(),reports=new WeakMap();
function copy(x){
  if(admitted.has(x))return x;
  const v=materialize(x);
  if(v&&typeof v==='object')admitted.add(v);
  return v;
}
function materialize(x){""",
            ),
            (
                "function decisionFact(f) {",
                "function decisionFact(f) {if(reports.has(f))return reports.get(f);",
            ),
            (
                "return {...visible,provenance:reported};",
                "const presentation=copy({...visible,provenance:reported});if(admitted.has(f))reports.set(f,presentation);return presentation;",
            ),
        ],
    )


def projections(files, native):
    # This getter only reuses a fact that the matching information authority
    # has already disclosed. Receivers, masks and deadlines are checked again.
    file = "session.mjs"
    files[file] = (
        f"import {{wasDisclosed}} from '../{native}/adventure/information.mjs';\n".encode()
        + files[file]
    )
    install(
        files,
        file,
        [
            (
                "  #observation(id, own) {",
                """  #seenFacts=new WeakMap();
  #readFacts(id){
    const list=callback(this.#knowledge,'knowledgeView')(id,this.#now);
    if(!Array.isArray(list))return list;
    return list.map(q=>{
      if(!wasDisclosed(q))return q;
      if(!this.#seenFacts.has(q))this.#seenFacts.set(q,data(q));
      return this.#seenFacts.get(q);
    });
  }
  #observation(id, own) {""",
            ),
            (
                "facts: callback(this.#knowledge, 'knowledgeView')(id, this.#now),",
                "facts: this.#readFacts(id),",
            ),
        ],
    )


def officers(files):
    key = "adventure/giants_turns.mjs"
    text = files[key].decode()
    start = text.index("const io={enumerate:()=>[],commit:()=>false,snapshot(){const state=")
    left = text.index("const state=", start)
    right = text.index("return {version:JSON.stringify(state),state};", left) + len(
        "return {version:JSON.stringify(state),state};"
    )
    files["adventure/observe-guard.mjs"] = (Path(__file__).parent / "watch.mjs").read_bytes()
    install(
        files,
        key,
        [
            (
                text[start : right + 3],
                "const io={enumerate:()=>[],commit:()=>false,snapshot:watchBody(r,m,a,()=>{"
                + text[left:right]
                + "})};",
            )
        ],
    )
    files[key] = b"import {watchBody} from './observe-guard.mjs';\n" + files[key]
    install(
        files,
        "adventure/session.mjs",
        [
            (
                "function normal(x) {",
                "export const npcSnapshot = x=>data(x);\nfunction normal(x) {",
            ),
            (
                "if(prior&&prior.version===live?.version&&exact(prior,live))return prior;",
                "if(prior===live&&vetted.has(live))return prior;\n    if(prior&&prior.version===live?.version&&exact(prior,live))return prior;",
            ),
        ],
    )


def derive(day, prog):
    require(not prog.resolve().is_relative_to(ROOT.resolve()), "frozen inputs only")
    root = prog.parent
    files = opened(prog)
    key = "session.mjs" if day == "2E" else "adventure/session.mjs"
    procession.kernel(files, key)
    local_snapshot(files, key)
    if day == "2E":
        name = json.loads(files["doomvault.json"])["native"]
        parent = opened(root / name)
        facts(parent)
        parent["adventure/information.mjs"] += (
            b"\nexport const wasDisclosed = item => admitted.has(item);\n"
        )
        procession.actor_values(parent)
        new = seal(root, parent)
        projections(files, new.name)
        for f, n in (
            ("own-turn-binding.mjs", 3),
            ("doomvault-native.mjs", 1),
            ("doomvault_approach.mjs", 1),
            ("doomvault.json", 2),
        ):
            require(files[f].count(name.encode()) == n, ("controller changed", f))
            files[f] = files[f].replace(name.encode(), new.name.encode())
    else:
        procession.actor_values(files)
        if day == "2A":
            officers(files)
    return seal(root, files)
