"""Narrow, measured changes to the runtime. No timing-dependent role or route choices."""

import sys
from pathlib import Path

import batch
import bench

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode
from strength.storage import checksum

PUBLIC = "dcc8273a14caf7bfef466d1f089793613df980df11b69bd6d1c5a4d7c8572078"
edit = bench.edit


def fifo(code):
    return edit(
        code,
        """function remember(table,k,v,limit){
  if(table.size>=limit)table.delete(table.keys().next().value);
  table.set(k,v);
  return v;
}""",
        """const rings=new WeakMap();
function remember(table,k,v,limit){
  // Calls here follow a miss. A ring of keys preserves the previous FIFO
  // even after many removals. No search through Map tombstones.
  let order=rings.get(table);
  if(!order){order={slots:[],head:0};rings.set(table,order);}
  if(table.size===limit){
    const old=order.slots[order.head];
    if(audit)assert.equal(table.keys().next().value,old);
    if(!table.delete(old))throw Error('lost oldest entry');
    order.slots[order.head]=k;
    order.head=(order.head+1)%limit;
  }else order.slots.push(k);
  table.set(k,v);
  return v;
}""",
    )


def town(data):
    key = "adventure/terrain.mjs"
    data[key] = fifo(data[key].decode()).encode()
    key = "adventure/giants_turns.mjs"
    data[key] = edit(
        edit(
            data[key].decode(),
            "  recoveryDue:()=>Math.min(",
            "  isStarted:()=>started,\n  recoveryDue:()=>Math.min(",
        ),
        "if(effects.length && Object.isFrozen(projected))projected=structuredClone(projected);",
        """if(effects.length && Object.isFrozen(projected)){
    // Only holder, zone and at are written by stage(); the originals are
    // recursively frozen. Retain the complete row, without deep cloning it.
    const initial=projected;
    projected=initial.map(p=>({...p}));
    if(process.env.SIGHT_CHECK==='yes')compare(projected,structuredClone(initial));
  }""",
    ).encode()
    data[key] = (
        b"import {deepStrictEqual as compare} from 'node:assert/strict';\n" + data[key]
    )
    key = "adventure/giants.mjs"
    script = data[key].decode()
    i = script.index(" function wait(to)")
    j = script.index(" function enter()", i)
    wait = script[i:j]
    require(wait.count("npc.status().started") == 2, "new consumer")
    wait = edit(
        wait.replace("npc.status().started", "started()"),
        "const state=npc.status();if(state.started",
        "if(started()",
    )
    data[key] = (
        script[:i]
        + """ const verifyClock=process.env.SIGHT_CHECK==='yes';
 function started(){const flag=npc.isStarted();
   if(verifyClock)need(flag===npc.status().started,'wrong onset');
   return flag;
 }
"""
        + wait
        + script[j:]
    ).encode()


def road(data):
    key = "adventure/casting_inventory.mjs"
    code = data[key].decode()
    code = edit(
        code,
        "    const rememberInventory=lastTree(copy);",
        "    const rememberInventory=lastTree(copy);\n    let armorReceipt;",
    )
    code = edit(
        code,
        "        return copy({actorId:id,donCount:0",
        "        return armorReceipt??=copy({actorId:id,donCount:0",
    )
    code = edit(
        code, "inspect:id=>stock.has(id)?copy(stock.get(id)):null", "inspect:inspectOne"
    )
    code = edit(
        code,
        "  return Object.freeze({forActor,adapters,bindSession,",
        """  const inspections = new Map();
  function inspectOne(id){
    const current=stock.get(id);
    if(!current)return null;
    let inspect=inspections.get(id);
    if(!inspect){inspect=lastTree(copy);inspections.set(id,inspect);}
    const v=inspect(current);
    if(compareKit)assertKit(v,copy(current));
    return v;
  }
  return Object.freeze({forActor,adapters,bindSession,""",
    )
    data[key] = code.encode()
    # One exact event type with privately owned detached arrays.
    key = "adventure/steading_turns.mjs"
    code = data[key].decode()
    text = edit(
        code,
        "function note(detail,effects=[]){const row={at:clock(),...structuredClone(detail)};",
        "function note(detail,effects=[],owned=false){const row={at:clock(),...(owned?detail:structuredClone(detail))};",
    )
    at = text.index("function freePatrol(")
    end = text.index(" function npcTurn", at)
    old = text[at:end]
    require(
        "const from = [...r.xy]" in old and "to: [...to]" in old and "feet: 4" in old,
        "new patrol payload",
    )
    data[key] = (
        text[:at]
        + edit(old, "    area: r.area,\n  });", "    area: r.area,\n  },[],true);")
        + text[end:]
    ).encode()


def session(data):
    k = "adventure/session.mjs"
    source = data[k].decode()
    source = edit(
        source,
        "  if (x instanceof Set || Array.isArray(x)) return Object.freeze(Array.from(x, data));",
        """  if(Array.isArray(x)&&x[Symbol.iterator]===Array.prototype[Symbol.iterator]){
    const a=new Array(x.length);
    for(let i=0;i<a.length;i++)a[i]=data(x[i]);
    return Object.freeze(a);
  }
  if (x instanceof Set || Array.isArray(x)) return Object.freeze(Array.from(x, data));""",
    )
    data[k] = source.encode()


def build(src, dest, expected, editors=("session", "town", "road")):
    require(checksum(src / "setup.json") == expected, "unreviewed signals")
    batch.check(dest)
    dest.mkdir()
    meta = bench.load(src / "setup.json")
    for name, k in list(meta["units"].items()):
        unit = opened(src / k)
        if "session" in editors:
            session(unit)
        if name.startswith("road/"):
            if "road" in editors:
                road(unit)
        elif "town" in editors:
            town(unit)
        meta["units"][name] = seal(dest, unit).name
    for day in bench.DAY:
        script = src / (day + ".mjs")
        require(meta["driver"][day] == checksum(script), "wrong driver")
        (dest / script.name).write_bytes(script.read_bytes())
    meta.update(source=expected, optimizations=editors)
    (dest / "setup.json").write_bytes(encode(meta))
    print("program", checksum(dest / "setup.json"), flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:3]), PUBLIC)
