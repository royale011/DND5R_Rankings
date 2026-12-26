"""Continue the authenticated 2E contact with one possible sustained conjuration."""

import sys
from pathlib import Path

from . import friendly_flank, friendly_grid, friendly_trial, rejoin
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
CONTACT = 14436
POLICIES = ("move", "dispel", "hold", "wait")
POINTS = ("east", "middle")


def sources():
    phb = "/bookData/0/data/1/entries/"
    pointers = {
        "book/book-xphb.json": [
            phb + i
            for i in (
                "15/entries/2/entries/2/entries/1",
                "16/entries/5/entries/3",
                "16/entries/7/entries/2/entries/2/entries/0",
                "17/entries/4/entries/1/entries/0",
                "17/entries/9/entries/4",
            )
        ]
        + ["/bookData/0/data/7/entries/3/entries/8/entries/1/entries/1/entries/0"],
        "conditionsdiseases.json": ["/condition/1", "/condition/29", "/status/2"],
        "book/book-xsac.json": [
            "/bookData/0/data/0/entries/12/entries/6/entries/0/entries/9"
        ],
        "spells/spells-xphb.json": [
            "/spell/54",
            "/spell/79",
            "/spell/103",
            "/spell/140",
        ],
    }
    bound = {f + "#" + p: read(f, p) for f, ps in pointers.items() for p in ps}
    scene = friendly_trial.sources()
    var = scene["var"]
    spell = bound["spells/spells-xphb.json#/spell/54"]
    require(
        spell["name"] == "Cloudkill"
        and spell["range"]["distance"]["amount"] == 120
        and spell["duration"][0]["concentration"]
        and spell["school"] == "C"
        and spell["components"] == {"v": True, "s": True}
        and "once per turn" in str(spell)
        and "5d8" in str(spell)
        and "10 feet away" in str(spell)
        and "Focused Conjuration" in str(var["trait"])
        and "cloudkill" in str(var["spellcasting"][0]["spells"]["5"])
        and all("poison" in scene[k]["immune"] for k in ("warrior", "wight"))
        and scene["warrior"]["senses"] == ["darkvision 60 ft."]
        and "senses" in str(scene["relay"]),
        "recheck the caster and the poison",
    )
    return bound


def build(root):
    p = root / "vault" / friendly_flank.PARENT
    if not p.exists():
        p = friendly_grid.build(root)
    require(p.name == friendly_flank.PARENT, "wrong parent")
    f = opened(p)
    f["cloud-source.json"] = encode(sources())
    room = "doomvault_approach.mjs"
    day = "doomvault.mjs"
    policy = "doomvault_approach_policy.mjs"
    add = (HERE / "cloud_field.js.inc").read_text()
    fight = (HERE / "cloud_response.js.inc").read_text()
    change(
        f,
        room,
        [
            (
                "  function visible(a,b){",
                "  function visible(a,b){\n    if(a!==b&&fogBlocks(a,b))return false;",
            ),
            (
                "  const coords=id=>place(at(id)).xyz;",
                "  const coords=id=>occupiedSquare(id)??place(at(id)).xyz;",
            ),
            (
                "?rule.distance(coords(a),coords(b)):pointDist",
                "||formation&&area(a)==='32'?rule.distance(coords(a),coords(b)):pointDist",
            ),
            (
                "&&lineSeats[g]?lineSeats[g]:coords(g);",
                "&&lineSeats[g]&&!formation?lineSeats[g]:coords(g);",
            ),
            ("  function aimFor(id){", add + "\n  function aimFor(id){"),
            (
                "      intruders.some(g=>able(g)&&visible(id,g)&&dist(g,id)<=120);",
                "      (canRepeat(id)||intruders.some(g=>able(g)&&visible(id,g)&&dist(g,id)<=120));",
            ),
            (
                "    const plan=aimFor(id),where=plan.chosen;",
                """    const plan=aimFor(id),where=plan.chosen;
    if(canRepeat(id))return [{name:'Fireball',rank,point:mist.locked,target:null}];
    if(wouldCloud(id,plan))return [{name:'Cloudkill',rank:5,point:opt.origin==='east'?edgePoint:'area32',target:null}];""",
            ),
            (
                "    const reply=contest(host,token,ordinal);",
                "    traceSight(host,token,name,point);\n    const reply=contest(host,token,ordinal);",
            ),
            (
                "      if(name==='Fireball'){\n        total=dice.sum(5+rank,6);",
                """      if(name==='Cloudkill'){
        const pulse=createCloud(host,token,ordinal,point);
        total=pulse.total;hits.push(...pulse.hits);checks.push(...pulse.checks);
      }else if(name==='Fireball'){
        total=dice.sum(5+rank,6);""",
            ),
            (
                "    installProxy(npcAction,adapters,mutation,yes);",
                "    installProxy(npcAction,adapters,mutation,yes);\n    installCloud(ordinary,adapters,mutation,yes,npcAction);",
            ),
            (
                "    westPriority:opt.priority,",
                "    fog:fieldView(id),westPriority:opt.priority,",
            ),
            (
                "  const thisApproach={issueCue,",
                "  const thisApproach={issueCue,endExposure,fieldView,consolidate,dist,",
            ),
            (
                "          const prior=area(id);",
                "          const prior=area(id);\n          if(mist&&mist.host===id)drift();\n          if(formation&&id==='west-0'&&able(id)&&!guardAttack(id).length&&pursuit(id).length)act(id,['court-follow']);",
            ),
            (
                "    if(combatAt===null&&(intruders.some",
                "    if(combatAt===null&&(mist||intruders.some",
            ),
        ],
    )
    change(
        f,
        day,
        [
            (
                "!body(t).hp&&full.visible(id,t)",
                "!body(t).hp&&full.visible(id,t)&&(!full.fieldView(id)||full.dist(id,t)<=5)",
            ),
            (
                "    unmoved:id=>",
                """    pace:id=>moveBudget(id),
    payStep:(id,n)=>{need(turnLease?.actorId===id&&n>0&&moveBudget(id)>=n,'unpaid movement');turnLease.moved+=n;},
    unmoved:id=>""",
            ),
            (
                "    issueCue:full.issueCue,",
                """    consolidate:full.consolidate,fogTurn:(id,policy)=>{
      need(pcIds.includes(id)&&!turnLease,'invalid exposure turn');
      const now=clock();settle(id);
      if(able(id))ownTurn(id,policy);
      need(now===clock(),'skipped turn in cloud');
      full.endExposure(id);reconcile();
    },
    issueCue:full.issueCue,""",
            ),
            (
                "spell==='Healing Word'?allActors.filter(id=>local(id,o.actorId)&&!body(id).dead)",
                "spell==='Healing Word'?allActors.filter(id=>local(id,o.actorId)&&!body(id).dead&&(!full||!full.fieldView(o.actorId)||full.visible(o.actorId,id)))",
            ),
        ],
    )
    change(
        f,
        policy,
        [
            (
                "function answerAlarm(p,hears){",
                fight + "\nfunction answerAlarm(p,hears){",
            ),
            (
                "    const live=party.filter(k=>p.view(k).own.state.hp);\n    const hostiles=",
                """    if(p.view(observer).visible.fog){
      const result=continueCloud(p);
      if(result)return result;
      break;
    }
    const live=party.filter(k=>p.view(k).own.state.hp);
    const hostiles=""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = friendly_grid.driver().replace(
        "proposal:{feature:q.feature",
        "proposal:{origin:q.origin,answer:q.answer,feature:q.feature",
    )
    s = s.replace(
        " return {q,originProof,",
        """ const fog=r.history.filter(x=>x.kind.startsWith('fog-'));
 const fogCosts=audit.filter(e=>e.type==='completion'&&['court-step','court-aid','court-follow','cast-clear-cloud'].includes(e.adapterId))
    .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.payment?.cost?.rank??null]);
 return {q,fog,fogCosts,originProof,""",
    )
    require("fogCosts,originProof" in s and "origin:q.origin" in s, "driver changed")
    return s


def cases(inputs):
    for q in friendly_trial.cases(inputs):
        if q["rule"] != "edge":
            continue
        for origin in POINTS if q["feature"] == "plain" else ("middle",):
            yield q | {"origin": origin, "answer": "move"}


def controls(q, run):
    """Only vary a response when its trigger is reached in this same opening."""
    if q["feature"] != "plain":
        return
    opening = next((e for e in run["fog"] if e["kind"] == "fog-open"), None)
    if opening is None:
        return
    for name in POLICIES[1:]:
        if name == "wait" and not any(e.get("memory") for e in run["fog"]):
            continue
        if name == "dispel" and not any(
            g[0] == "wizard" and g[1] and g[2][4] for g in opening["prepared"]
        ):
            continue
        yield q | {"answer": name}


def followups(root, planned):
    import json

    for q in planned:
        if q["feature"] == "plain":
            yield from controls(
                q, json.loads((root / "cloud" / (digest(q) + ".json")).read_bytes())
            )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    main = list(cases(rejoin.frozen()))
    rejoin.execute(root, int(sys.argv[2]), p, driver(), "cloud", main)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "cloud", list(followups(root, main))
    )
