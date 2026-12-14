"""Add a B13 continuation to a certified day, never splice a result into a completed run."""

import json

from . import reach_edition, reach_report
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT
from .validation import digest

PROGRAMS = (
    "contest_aid.mjs",
    "contest_space.mjs",
    "contest_rounds.mjs",
    "contest_actions.mjs",
    "contest_day.mjs",
    "contest_observer.mjs",
)


def evidence():
    refs = json.loads((HERE / "contest_sources.json").read_bytes())
    for label, (file, ptr, stamp) in refs.items():
        row = json.loads((ROOT / "5etools-src/data" / file).read_bytes())
        for key in ptr[1:].split("/"):
            row = row[int(key) if key.isdecimal() else key]
        require(
            row["name"] == label and digest(row) == stamp,
            "check current rule: " + label,
        )
    return refs


def parents():
    return json.loads((reach_report.PUBLIC / "inputs.json").read_bytes())["groups"]


def get(subject, mode):
    (row,) = [
        g
        for g in parents()
        if g["mode"] == mode
        and g["subject"] == subject
        and g["selected"]
        and g["place"] == "original"
    ]
    return row


def build(work, source, base):
    require(
        not work.resolve().is_relative_to(ROOT)
        and not work.resolve().is_relative_to(source.resolve())
        and base in parents(),
        "external child required",
    )
    work.mkdir(exist_ok=True, parents=True)
    uid = base["native"]
    clone(source, work, uid)
    f = reach_edition.load(source / base["edition"])
    for k in PROGRAMS:
        f[k] = (HERE / k).read_bytes()
    f["contest_sources.json"] = (HERE / "contest_sources.json").read_bytes()
    # Use the actual healer from the native packet, not a refill at the switch.
    heal = "runtime/standard/tier-adventure-days/trial/healing.mjs"
    require((work / uid / heal).is_file(), "native healing required")
    f["storm.mjs"] = (
        f"import {{healAmount as contestHeal}} from '../{uid}/{heal}';\nimport {{bindContest}} from './contest_day.mjs';\n"
    ).encode() + f["storm.mjs"]
    install(
        f,
        "storm.mjs",
        [
            (
                "to=cuts.first(from,ctx.attempt.to,",
                "to=league?.active()&&from.startsWith('B13-')?ctx.attempt.to:cuts.first(from,ctx.attempt.to,",
            ),
            (
                "if(alarm||sensingGap)return;",
                "if(alarm||sensingGap||league?.active()&&zone.startsWith('B13-'))return;",
            ),
            (
                "const entities=[piece,",
                """const league=bindContest({get:()=>session,member,at,able,leaseFor,channelFree,clock,
      coords,cuts,seed,situation,rule,day,action,operation,moveEffect,nightAt,missing,holder,refresh:()=>{invRevision++;},freeHand:id=>handCount(id)<2,heal:contestHeal});
  const entities=[piece,""",
            ),
            (
                "edges:[...links,lane,...cuts.edges,",
                "edges:[...links,lane,...cuts.edges,...league.returnEdges,",
            ),
            ("adapters:[walk,stand,", "adapters:[...league.adapters,walk,stand,"),
            (
                "return Object.freeze({party,session,pauseAttempts:",
                "return Object.freeze({party,session,league,pauseAttempts:",
            ),
        ],
    )
    install(
        f,
        "storm_cove.mjs",
        [
            (
                "pcIds.some(p=>at(p)===to)",
                """pcIds.some(p=>at(p)===to)&&!(h.reachInput.situation.formation==='team'&&
          ids.length===2&&companion==='cleric'&&at('rogue')===to&&pcIds.filter(p=>at(p)===to).length===2)""",
            ),
            (
                "if(!occupied&&to==='cove')reach.returned(ctx.actorId);",
                "if(!occupied&&to==='cove'&&ids.includes('rogue'))reach.returned(ctx.actorId);",
            ),
        ],
    )
    install(
        f,
        "reach_scene.mjs",
        [
            (
                "const choice = () => agreements.get(scout);",
                "let engaged=false;\n  const choice = () => agreements.get(scout);",
            ),
            ("standing(id) && !alert;", "standing(id) && (!alert||engaged);"),
            (
                "if (!['warning', 'first-withdrawal'].includes(decision))",
                "if (situation.strategy==='observe'&&!['warning', 'first-withdrawal'].includes(decision))",
            ),
            ("    canTake() {", "    battle(value){engaged=value;},\n    canTake() {"),
            (
                "return !alert && object !== 'buried'",
                "return (!alert||engaged) && object !== 'buried'",
            ),
            ("at(gem) === spot && !alert;", "at(gem) === spot && (!alert||engaged);"),
            ("return !!alert && !closed;", "return !!alert && !closed && !engaged;"),
            ("    escape(id) {", "    escape(id) {\n      if(engaged)return true;"),
        ],
    )
    install(
        f,
        "reach_policy.mjs",
        [
            (
                "const back = () => {",
                "const back = () => {\n    if(s.league.delay())return false;",
            )
        ],
    )
    install(
        f,
        "respite_watch.mjs",
        [
            (
                "if(!jump('B13-entry',selected.pay[0]))return false;",
                """s.league.prepare(s,id,offers.find(v=>v&&v.id!==id));
  if(!jump('B13-entry',selected.pay[0]))return false;""",
            ),
            (
                "return finishTrip(s,",
                "if(!s.league.add(s,id,offers.find(v=>v&&v.id!==id)))return false;\n  return finishTrip(s,",
            ),
        ],
    )
    install(
        f,
        "storm_cove_policy.mjs",
        [
            (
                "if(!pending()||!ids.every(id=>find(s.view(id),'journey',d=>d.to===to)))",
                "const live=s.league.travellers(ids);if(!pending()||!live.every(id=>find(s.view(id),'journey',d=>d.to===to)))",
            ),
            (
                "s.journey(ids,to);return pending()&&ids.every(id=>at(id)===to);",
                "s.journey(live,to);return pending()&&live.every(id=>at(id)===to);",
            ),
            (
                "if(!pending()||!ids.every(id=>at(id)==='cove'))return end();",
                "if(!pending()||!s.league.travellers(ids).every(id=>at(id)==='cove'))return end();",
            ),
            (
                "homeward(s,{scout,carrier,mode:cargo,",
                "homeward(s,{scout:s.league.courier(),carrier:s.league.courier()===scout?carrier:s.league.courier(),mode:cargo,",
            ),
            (
                "takeSecond=retrieve(s,{at,action,when,turn,path,owns,pending,scout,intent,caster,perform,method});",
                "takeSecond=retrieve(s,{at,action,when,turn,path,owns,pending,scout,intent,caster,perform,method});\n    s.league.proceed(s);",
            ),
        ],
    )
    install(
        f,
        "harbor_check.mjs",
        [
            (
                "if (e.adapterId === 'take') {",
                """if(e.adapterId==='recover-cargo'){
            assert.ok(id==='B6-gem'&&hold==='rogue'&&c.holder===e.actorId&&c.at==='B13-entry'&&e.before.rogue.state.dead);
          } else if (e.adapterId === 'take') {""",
            )
        ],
    )
    return seal(work, f)
