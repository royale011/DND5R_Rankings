"""Attach a bounded idle scheduler to the reviewed, reversible 3A encounter."""

import sys
from pathlib import Path

import pair

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.storage import ROOT

HERE = Path(__file__).parent
PARENT = "6bf267880e486bfa39b986bec1dadecad8b1b36d00f29a31371a170612587040"


def build(parent, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and parent.name == PARENT,
        "unreviewed transition graph",
    )
    out.mkdir(parents=True, exist_ok=True)
    files = opened(parent)
    files["adventure/idle.mjs"] = (HERE / "idle.mjs").read_bytes()

    def patch(name, edits):
        install(files, "adventure/" + name + ".mjs", edits)

    patch(
        "formation",
        [
            ("site,arm,seed,scene:", "site,arm,seed,rolls:0,scene:"),
            ("die.uniform=()=>{", "die.uniform=()=>{s.rolls++;"),
        ],
    )
    patch(
        "steading_turns",
        [
            (
                "  read:id=>view(ids.indexOf(id)),",
                (HERE / "watch.inc").read_text() + "\n  read:id=>view(ids.indexOf(id)),",
            )
        ],
    )
    files["adventure/session.mjs"] = (
        b"import {registerClock,replayEvents} from './idle.mjs';\n" + files["adventure/session.mjs"]
    )
    patch(
        "session",
        [
            (
                "  audit() { return Object.freeze([...this.#events]); }",
                "  #unpack;\n  paymentSteps(){return this.#events.filter(e=>e.payments?.length);}\n  audit() { this.#unpack();return Object.freeze([...this.#events]); }",
            ),
            (
                "    return Object.freeze(limit ? this.#events.slice(-limit) : []);",
                "    this.#unpack();return Object.freeze(limit ? this.#events.slice(-limit) : []);",
            ),
            (
                "    this.#turnAuthority = turnAuthority;",
                (HERE / "clock.inc").read_text() + "\n    this.#turnAuthority = turnAuthority;",
            ),
        ],
    )
    patch(
        "turn_authority",
        [
            (
                "    nativeStart(actor, at) {",
                """    idleDetails(){return [serial,[...rows].map(([id,v])=>[id,v.last])];},
    idleShift(now,seconds) {
      const active=[...rows.values()].filter(r=>r.m.actor.hp>0&&!r.m.actor.dead);
      const ticks=active.length*(seconds/6);
      for(const r of active){
        check(!r.active&&r.last?.kind==='native'&&now-r.last.at>=0&&now-r.last.at<6,'different turn owner');
        r.last=Object.freeze({...r.last,at:r.last.at+seconds,id:'own-turn-'+(Number(r.last.id.slice(9))+ticks)});
      }
      serial+=ticks;
    },
    nativeStart(actor, at) {""",
            )
        ],
    )
    patch(
        "battle_clock",
        [
            (
                "        step(now,positions){",
                """        idleRead(){
          if(closed||receipt||hitFrame||operation||onElapsed||!npc||!npcRegistry||edge.kind!=='round'||due!==seconds+1)return null;
          const row=npcRegistry.idleRead();
          if(!row||row.epoch+1!==edge.round)return null;
          return row;
        },
        idleDetails(){return [day.at,day.hours,day.sccTime,seconds,hours,due,edge,ownTurns.idleDetails(),npcRegistry.idleDetails()];},
        idleLog(){return npcRegistry.idleLog();},
        idleShift(now,dt){
          must(now+dt===seconds&&due===now+1&&dt%12===0,'wrong interval');
          const old=edge.round;
          npcRegistry.idleShift(now,dt);
          ownTurns.idleShift(now,dt);
          day.at+=dt/6;
          it=restart(old).jump(dt/6);
          edge=Object.freeze(it.next().value);
          must(edge.kind==='round'&&edge.round===old+dt/6,'wrong next initiative');
          due+=dt;
        },
        step(now,positions){""",
            )
        ],
    )
    install(
        files,
        "runtime/standard/tier-adventure-days/trial/combat.mjs",
        [
            (
                "return {foes,pets,initiatives,start(){",
                """return {foes,pets,initiatives,jump(n){
      if(first||closed||pets.length||turns!==r-1||!o.sceneInitiative||!commonClock||r+n>o.rounds)throw Error('unknown initiative');
      turns+=n;safeRounds+=n;agenda.at('end/'+turns);return resume(r+n);
    },start(){""",
            )
        ],
    )
    turns = "adventure/steading_turns.mjs"
    files[turns] = b"import {isDeepStrictEqual as equalSnapshot} from 'node:util';\n" + files[turns]
    install(
        files,
        turns,
        [
            ("variant=next;});", "variant=next;previousSpells=new WeakMap();});"),
            (
                " function npcTurn(_,e){",
                (HERE / "patrol.inc").read_text() + "\n function npcTurn(_,e){",
            ),
            (
                "moveBody(r,to,r.m.speed,{area:'yard'});return true;",
                "if(!freePatrol(r,to))moveBody(r,to,r.m.speed,{area:'yard'});return true;",
            ),
            (
                " function view(i,internal=false){",
                (HERE / "offers.inc").read_text() + "\n function view(i,internal=false){",
            ),
            (
                "spells:quiet?unread:travel?limited(i):Object.keys(data.spells).filter(n=>BOUND.has(n)&&spellReady(i,n)),",
                "spells:quiet?unread:travel?limited(i):spellsAt(i),",
            ),
        ],
    )
    # Read a Boolean without cloning a complete independent rest history.
    patch(
        "rest",
        [("  state(id){", "  activeNow(id){return !!this.#actor(id).active;}\n  state(id){")],
    )
    patch(
        "party_battle",
        [
            ("!party.rests.state(b.member.id).active", "!party.rests.activeNow(b.member.id)"),
            ("!!party.rests.state(id).active", "party.rests.activeNow(id)"),
        ],
    )
    patch("turn_authority", [("!!party.rests.state(id).active", "party.rests.activeNow(id)")])
    patch(
        "session",
        [
            (
                "  return Object.freeze(Object.fromEntries(Object.keys(x).sort().map(k => [k, data(x[k])])));",
                """  const keys=Object.keys(x).sort();
  if(keys.includes('__proto__'))return Object.freeze(Object.fromEntries(keys.map(k=>[k,data(x[k])])));
  const out={};
  for(const k of keys)out[k]=data(x[k]);
  return Object.freeze(out);""",
            )
        ],
    )
    patch(
        "steading_turns",
        [
            (
                "function observation() {",
                (HERE / "yard.inc").read_text() + "\nfunction observation() {",
            ),
            (
                "  for (const r of allRows) {\n    add(r);\n    point(r.xy);",
                """  const separated=beyondSight();
  add(separated);
  for (const r of allRows) {
    if(separated&&r.kind==='Dire Wolf')continue;
    add(r);
    point(r.xy);""",
            ),
            (
                "if (!changed && geometryKeys.length === count) return sets;",
                """if (!changed && geometryKeys.length === count) {
    if(checkYard&&separated&&frame?.boundary.kind==='turn'&&activeRows[frame.boundary.index-16]?.kind==='Dire Wolf')checkVisible(sets);
    return sets;
  }""",
            ),
            (
                "function contacts(p){const body={...r,xy:p};return bodies().filter(b=>b!==r&&intersects(body,b));}",
                """function contacts(p){
    const probe={xy:p,width:r.width,height:r.height},found=[];
    for(const b of allRows)if(!b.departed&&b!==r&&intersects(probe,b))found.push(b);
    return found;
  }""",
            ),
            (
                "for(const n of bodies().filter(b=>b.team!==r.team&&b.team==='steading'&&able(b.actor)&&!b.sleep&&!hypnotized(b)&&b.react)){",
                "for(const n of allRows.filter(b=>!b.departed&&b.team!==r.team&&b.team==='steading'&&Math.abs(r.xy[0]-b.xy[0])<=11+(r.width+b.width)/2&&Math.abs(r.xy[1]-b.xy[1])<=11+(r.width+b.width)/2&&able(b.actor)&&!b.sleep&&!hypnotized(b)&&b.react)){",
            ),
        ],
    )
    name = "adventure/road_cover.mjs"
    prior = files[name].decode()
    files[name] = (
        (HERE / "rays.inc").read_text() + "\n" + prior[prior.index("export function byTarget") :]
    ).encode()
    return seal(out, files)


def driver(detail, fast=True, shadow=False):
    code = pair.driver(detail)
    if shadow:
        code = "process.env.STEADING_CROSSCHECK='on';\n" + code
    choice = (
        f"const stats=waiting(t,plan,advance,splitAt,{{shadow:{str(shadow).lower()},verify:{str(detail).lower()}}});"
        if fast
        else "advance(splitAt);const stats=null;"
    )
    return (
        code.replace(
            "advance(splitAt);", "const {waiting}=await load('idle');\nadvance(4530);\n" + choice
        )
        .replace(
            "const fees=t.session.audit().filter",
            "const fees=t.session.audit().filter"
            if detail
            else "const fees=t.session.paymentSteps().filter",
        )
        .replace("process.memoryUsage().rss]", "process.memoryUsage().rss,stats]")
    )


if __name__ == "__main__":
    v = build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(v, flush=True)
    for d in (True, False):
        for opt in (True, False):
            (v.parent / ("run" + str(int(d)) + str(int(opt)) + ".mjs")).write_text(driver(d, opt))
