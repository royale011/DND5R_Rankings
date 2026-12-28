"""Instrument copies of the two signed vault programs. No changes to the release engine."""

import json
import sys
from pathlib import Path

import assemble
import ledger
import library

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode
from strength.storage import checksum

HERE = Path(__file__).resolve().parent
CACHE = "88c9d11442af37da51f9f1ac3e32b8f71285f67d4abd6b0a1cd72f752b847df1"
edit = assemble.edit


def binding(tag, change, keep=""):
    keys = ",".join(filter(None, [change, keep]))
    return f"\n  capture('{tag}',()=>[{keys}], restoreValues=>{{[{change}]=restoreValues;}});\n"


def native(old, out, portable=False):
    base = opened(old)
    base["adventure/rewind.mjs"] = (HERE / "rewind.mjs").read_bytes()
    if portable:
        base["adventure/rewind.mjs"] += (HERE / "load.inc").read_bytes()

    def patch(name, point, statement, weak=False):
        path = "adventure/" + name + ".mjs"
        s = base[path].decode()
        s = edit(s, point, point + statement)
        if weak:
            s = s.replace("new WeakMap()", "new Map()").replace("new WeakSet()", "new Set()")
        base[path] = ("import {register as capture} from './rewind.mjs';\n" + s).encode()

    patch("native_payments", "  let epoch=0;", binding("payment", "epoch"))
    patch(
        "martial_resources", "  let epoch=0;", binding("martial", "epoch", "byCounter,issued"), True
    )
    patch(
        "warlock_cunning",
        "  let recent;",
        binding("cunning", "usage,epoch,pending,unresolvedGap,recent"),
    )
    patch(
        "pact_tome",
        "let access=baseAccess(),revision=0,signature=null,commit=null,book;",
        binding("tome", "access,revision,signature,book", "entries"),
    )
    patch(
        "casting",
        "this.#accept=acceptLongRest;",
        binding("cooldown", "", "this.#remaining,this.#seen"),
    )
    patch(
        "rest",
        "this.#health=health;this.#recover=recover;this.#revision=revision;",
        binding(
            "recovery",
            "this.#lastTime,this.#seq",
            "this.#actors,this.#events,this.#pending,this.#completed,this.#consumed",
        ),
        True,
    )
    patch(
        "information",
        "  let busy = false;",
        binding(
            "information",
            "busy",
            "shared,stores.get(ledger),memoryMasks.get(ledger),pendingActions",
        ),
    )
    info = "adventure/information.mjs"
    for key in (
        b"transfers:new WeakMap()",
        b"restEvents:new WeakSet()",
        b"pendingActions = new WeakMap()",
    ):
        require(base[info].count(key) == 1, "changed information store")
        base[info] = base[info].replace(key, key.replace(b"Weak", b""))
    patch(
        "preparation",
        "  const grantIndex = new Map();",
        binding("preparation", "state,active", "windowGrants,issued,grantIndex"),
    )
    patch("party_source", "  const actors=[];", binding("roster", "", "gaps,actors"))
    # The edition, feature and selection catalogues cannot be rebound by a
    # player. Keep recovery windows; do not walk the full source catalogue.
    fn = "adventure/party_source.mjs"
    text = base[fn].decode()
    mark = "r.actor=actor;r.io=io;r.window=null;r.cantripWindow=null;r.tomeWindow=null;r.masteryWindow=null;r.rmiWindow=null;"
    base[fn] = edit(
        text,
        mark,
        mark
        + binding(
            "window", "r.window,r.cantripWindow,r.tomeWindow,r.masteryWindow,r.rmiWindow,r.finished"
        ),
    ).encode()
    if portable:
        base[info] += b"""
export function refreshFacts(ledger){
  const actors=stores.get(ledger);
  for(const [id,entries] of actors)actors.set(id,entries.map(v=>copy(v)));
}
"""
    return seal(out, base)


def prepare(src, out, portable=False):
    unit = opened(src)
    original = json.loads(unit["doomvault.json"])["native"]
    fresh = native(src.parent / original, out, portable)
    for file in tuple(unit):
        if file.endswith((".json", ".mjs")):
            unit[file] = unit[file].replace(original.encode(), fresh.name.encode())
    path = "../" + fresh.name + "/adventure/rewind.mjs"

    def patch(name, mark, statement):
        file = name + ".mjs"
        text = edit(unit[file].decode(), mark, statement + mark)
        unit[file] = ("import {register as capture} from '" + path + "';\n" + text).encode()

    extended = b"let grasp=null;" in unit["doomvault.mjs"]
    scalars = "permit,turnLease,inventoryRevision,introDone,bargainDone,materialStop,restPermit,bookAlert,projectAlert,insideSeconds,outsideSeconds,accrued,exitOpen,serial,reusable,lastReconcile,applied,deathShield"
    scalars += ",coach"
    if extended:
        scalars += ",grasp,parts"
    collections = "dice,gaps,history,checks,damage,communication,knowledgeEvents,loreRevealed,pending,queue,proofs,contactReceipts,dispelReceipts,speechPending,restPeriods,chargedRestGroups,entryGrants,routeReceipts,keyReceipts,loreReplies,held,objectUse,lifeRecovery,deathDue,prone,speakerBusy,restReceipts,receivedEntries,lastSight,npc,roomEvents,restInterrupts,attempts,collapse,awaiting,slotSpent,streams,notedDoors,consulted,spent,examined"
    patch(
        "doomvault",
        "  const player=Object.freeze({listen,",
        binding("dungeon", scalars, collections),
    )
    core = unit["doomvault.mjs"].decode().replace("new WeakMap()", "new Map()")
    core = edit(
        core,
        "    sight(id);let steps=0;",
        """    sight(id);return finishTurn(id,policy,0);
  }
  function finishTurn(id,policy,steps){
    need(turnLease?.actorId===id&&clock()===turnLease.at,'wrong resumed actor');""",
    )
    core = edit(
        core,
        "  return Object.freeze({player,party,session,turn:ownTurn,",
        """  const continueTurn=(id,policy,steps)=>{finishTurn(id,policy,steps);return publicStatus()};
  return Object.freeze({player,party,session,continueTurn,turn:ownTurn,""",
    )
    unit["doomvault.mjs"] = core.encode()
    variables = "ammo,aimed,fired,stormAt,combatAt,merged,labAt,offer,pact,flight,receipt,guarantee,answer,leaving,spellSlots,trail,turnover,arrivedAt,patrolAt,index,alerted,openedCell,visit,advanceAt,contactAt,linkAt,field,orderTo,sent,attempted,pendingBlow,gatePrompt,protection,forceCount,due"
    refs = "ashes,hostile,dodge,paralyzed,shardSince,fireHit,fireEntry,armedCells,crossings,urns,pulses,passages,keys,blows,seenGrowth,kinds,rush,checkCell,loads,committed,thisApproach"
    if extended:
        variables += ",warnedAt,firstSeen,varAt,proxyAction,responding,resistance,seq,lastCast,spentGift,formation,mist,cloudStarted,exposure,intervention,drivenOff,bedAttack,bedHit,projectedDown,checkedDoor"
        refs += ",wardEnds,passedCheck,activeLinks,lastProxy,accounted,serials,reserve"
    patch("doomvault_approach", "  return thisApproach;", binding("encounter", variables, refs))
    patch(
        "keyed_gates",
        "  return Object.freeze({revision:",
        binding(
            "passages", "revision,serial", "stock,gates,applied,portals,lastEntry,dispels,events"
        ),
    )
    patch("turn_authority", "  let clock, serial = 0;", binding("party-turns", "serial", "rows"))
    patch(
        "doomvault_turns",
        "  return Object.freeze({evidence:pc.evidence,",
        binding("turns", "serial", "rows"),
    )
    fields = "turnQueue now ledger closed busy opportunities usedOpportunities occupied active quotes world delivered windows events counts actions worldIds faults saved"
    patch(
        "session",
        "    this.#ledger=narrow(this.#ledger);",
        binding(
            "session",
            ",".join("this.#" + k for k in fields.split()),
            "this.#actors,this.#adapters" if portable else "",
        ),
    )
    unit["session.mjs"] = unit["session.mjs"].replace(
        b"#quotes = new WeakMap()", b"#quotes = new Map()"
    )
    if portable:
        fn = "session.mjs"
        unit[fn] = edit(
            unit[fn].decode(),
            "  totals() {",
            """  resumeCaches() {
    this.#saved.clear();
    this.#byLedger=new WeakMap();this.#locations=new WeakMap();this.#seenFacts=new WeakMap();
  }
  totals() {""",
        ).encode()
    unit["entry-rewind.mjs"] = ("export * from '" + path + "';\n").encode()
    if portable:
        unit["entry-rewind.mjs"] += (
            "export {refreshFacts} from '../" + fresh.name + "/adventure/information.mjs';\n"
        ).encode()
    unit["choice.mjs"] += b"""
export function count(){return run.tests.length;}
export function prefix(previous,n){
  assert(!run.paid.length);
  const old=previous.tests.slice(0,n);
  for(const row of old)assert.equal(row[3][run.mode],row[3][previous.mode]);
  assert.deepEqual(run.tests,old.filter(r=>r[0]!=='slot-heal'));
  run.tests=old;
}
"""
    return seal(out, unit)


def script(cache, k):
    s = (cache / "observers" / (k + ".mjs")).read_text()
    s = s[: s.index("const delta=await load('choice');")]
    s = edit(s, " const day=openDoomvault({", " const day=front(()=>openDoomvault({")
    s = edit(s, "approach:'full'}),p=day.player;", "approach:'full'})),p=day.player;")
    s = edit(s, "const check=stage=>{", "const check=stage=>branch.push(recordStage(stage,()=>{")
    s = edit(
        s,
        "branch.push({stage,at:snap.at,actors:actors(),",
        "return {stage,at:snap.at,actors:actors(),",
    )
    s = edit(s, "alert:snap.alerts});\n };", "alert:snap.alerts};\n }));")
    return s + "\n" + (HERE / "replay.inc").read_text()


def configure(cache, out):
    ledger.check_space(out, 1 << 29)
    out.mkdir(parents=True, exist_ok=True)
    (out / "programs").mkdir(exist_ok=True)
    info = {}
    for k in ["doors", "2E"]:
        rows, _ = library.validate(cache, k, CACHE)
        chosen = {r["unit"] for r in rows if r["day"] == k}
        require(len(chosen) == 1, "unsupported edition")
        src = cache / chosen.pop()
        inst = prepare(src, out / "programs")
        info[k] = {
            "source": src.name,
            "unit": inst.name,
            "driver": checksum(cache / "observers" / (k + ".mjs")),
        }
        (out / (k + ".mjs")).write_text(script(cache, k))
        print(k, inst.name, flush=True)
    (out / "setup.json").write_bytes(encode(info))


if __name__ == "__main__":
    configure(*map(Path, sys.argv[1:3]))
