"""Run the same handover with the registered public, level-10 spell and martial selections."""

import json
import sys
from pathlib import Path

from . import aid_edition as old
from . import party_edition as party
from . import storm_edition, subclass_casting, subclass_grants
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import encode, verify_bundle

PACK = "ae57ca9ed33dc8285d4f9e5f022af195b5d1b335e55261b57e4ea93bfdf7b061"
CARDS = "70d8c4642c5d154ad057b6a39bf46a93933057b10ddefb2dcf10f0d14d90ba16"
PROFILE = "54c97d014ae3296e9b1a7963fbd767da62aa43a8dda01a0a6f50cf8aa1659db3"
REFERENCE = "f804a26278d1fa671b1737c8c40b49a0af28338a64aefbcd63079e1d3c52e2bb"
LIMIT = 12


def selection(cards):
    data = (cards / "10" / "cards.jsonl").read_bytes()
    require(sha(data) == CARDS, "level 10 source changed")
    keys = (
        set(party.REVIEWED)
        | set(subclass_casting.SUBJECTS)
        | set(subclass_grants.SUBJECTS)
    )
    result = {}
    unbound = []
    for line in data.splitlines():
        row = json.loads(line)
        k = row["key"]
        if k == "Ref":
            continue
        if k not in keys:
            unbound.append((k, row["variant"], row["f"], row["a"], row["digest"]))
            continue
        pick = f"{k}:10:0:0:{row['f']}:{row['a']}"
        require(
            row["variant"] == "same"
            and pick not in result
            and row["a"] == 0
            and row["weight"] > 0,
            "unexpected picks",
        )
        result[pick] = row
    require(
        len(keys) == 29 and len(result) == 149 and len(result) + len(unbound) == 3424,
        "changed coverage",
    )
    require(
        all(
            abs(sum(r["weight"] for r in result.values() if r["key"] == key) - 1) < 1e-8
            for key in keys
        ),
        "incomplete families",
    )
    return result, unbound


def strengths():
    # Here the guest is never the lock lead. The only required non-modifier
    # score is Strength for load. Check uniqueness across permitted growth.
    path = "docs/work-notes/base-class-trial/cards.py"
    original = (ROOT / path).read_bytes()
    require(sha(original) == storm_edition.CARDS_SHA, "changed build")
    from strength.resources.cold_cards import modules

    modules()
    cards = sys.modules["cards"]
    require(
        Path(cards.__file__).resolve() == (ROOT / path).resolve(),
        "unexpected growth module",
    )
    return {
        cls: {cards.attributes(cls, 10, i)[0] for i in (0, 4, 6, 8, 10)}
        for cls in party.REVIEWED
    }


def recording(files):
    files["course_team.mjs"] = (HERE / "course_team.mjs").read_bytes()
    install(
        files,
        "storm.mjs",
        [
            ("function openStorm({seed=1", "function openStorm({subject,seed=1"),
            (
                "const members=pcIds.map((id,i)=>({id,pick:picks[i],",
                """check(binding.candidates.includes(subject)&&kit==='rogue','unregistered choice or changed kit');
  const members=pcIds.map((id,i)=>({id,pick:i===2?subject:picks[i],""",
            ),
        ],
    )
    install(
        files,
        "cove_eye.mjs",
        [
            ("actor='wizard', scout=", "scout="),
            (
                "const entry=member(actor), caster=entry.actor;",
                "let actor='wizard', entry=member(actor), caster=entry.actor;",
            ),
            (
                "visit,adapters:[report,cast,advance],",
                """visit,adapters:[report,cast,advance],
    switchObserver(){require(!direction&&!sensor&&actor==='wizard','late reassignment');actor='warlock';entry=member(actor);caster=entry.actor;},""",
            ),
            (
                "scoutByEye(s,{turn,action,find,notes})",
                "scoutByEye(s,{turn,action,find,notes,actor})",
            ),
        ],
    )
    install(
        files,
        "course_notes.mjs",
        [
            ("const from = 'wizard',", "let from = 'wizard',"),
            (
                "return { send, heard, resolve, report:",
                "return { switchObserver(){assert.ok(!message&&!note()&&from==='wizard'); [from,to]=[to,from];}, send, heard, resolve, report:",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "source,promised:()=>table.promised(),",
                "source,guestEye:()=>table.guestEye(),promised:()=>table.promised(),",
            ),
            (
                "bindTable(h,{routeFor,source:ref(DD),received})",
                "bindTable(h,{routeFor,source:ref(DD),received,switchObserver(){vision.switchObserver();relay.switchObserver();}})",
            ),
        ],
    )
    install(
        files,
        "horizon_policy.mjs",
        [
            (
                "export function bindTable(h,{routeFor,source,received})",
                "import {canScout} from './course_team.mjs';\nexport function bindTable(h,{routeFor,source,received,switchObserver})",
            ),
            (
                "listeners:['rogue','wizard'],zone,offer:",
                "listeners:['rogue','wizard'],zone,scout:zone===plaza&&canScout(member(id)),offer:",
            ),
            (
                "return present(ctx.actorId,zone)&&same(offer,",
                "return present(ctx.actorId,zone)&&ctx.attempt.scout===(zone===plaza&&canScout(member(ctx.actorId)))&&same(offer,",
            ),
            (
                "notes.push({zone,at:clock(),id:ctx.actorId,",
                "if(zone===plaza&&ctx.actorId==='warlock'&&ctx.attempt.scout)switchObserver();\n      notes.push({zone,at:clock(),scout:ctx.attempt.scout,id:ctx.actorId,",
            ),
            (
                "promised:()=>notes.some",
                "guestEye:()=>notes.some(n=>n.zone===plaza&&n.id==='warlock'&&n.scout),\n    promised:()=>notes.some",
            ),
        ],
    )
    install(
        files,
        "cove_scout.mjs",
        [
            (
                "study,survey,message,promised})",
                "study,survey,message,promised,guestEye})",
            ),
            (
                "if(!survey&&(ordinary.includes(door)",
                "if(guestEye)choice=promised?null:[knock,door];\n    else if(!survey&&(ordinary.includes(door)",
            ),
            (
                "promised:short&&locks.promised()",
                "guestEye:short&&locks.guestEye(),promised:short&&locks.promised()",
            ),
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "takeSecond=scoutByEye(s,{turn,action,find,notes});",
                """const council=s.view(scout).observation.visible.coveDay.plans.find(p=>p.zone==='square');
      const actor=council?.scout?council.id:'wizard';
      takeSecond=scoutByEye(s,{turn,action,find,notes,actor});""",
            ),
            (
                "find(s.view('wizard'),'explain-course')",
                "find(s.view(actor),'explain-course')",
            ),
            ("action('wizard','explain-course')", "action(actor,'explain-course')"),
        ],
    )
    install(
        files,
        "course_check.mjs",
        [
            (
                "import assert",
                "import {verifyTeam} from './course_team.mjs';\nimport assert",
            ),
            (
                "const { eye, relay, plans } = r.coveDay;",
                "const {eye,relay,plans}=r.coveDay;const assignment=verifyTeam(game,world,r.coveDay);const {who,listener}=assignment;",
            ),
            (
                "assert.equal(event.actorId, 'wizard');",
                "assert.equal(event.actorId,who);",
            ),
            (
                "e.actorId === 'wizard' && e.declaration.recipient === 'warlock'",
                "e.actorId===who&&e.declaration.recipient===listener",
            ),
            ("if (p.id === 'warlock' && p.offer)", "if (p.id === listener && p.offer)"),
            (
                "game.party.actors.find((a) => a.id === 'warlock').actor.p.cls === 'Warlock'",
                "assignment.transfer",
            ),
            ("v[1] === 'wizard'", "v[1]===who"),
            ("log: n,", "assignment,log:n,"),
        ],
    )
    install(
        files,
        "receipt_observer.mjs",
        [
            (
                "assert.ok(['Ref', 'Warlock'].includes(kind));",
                "assert.equal(kind,seat.identity.split('/')[0]);",
            )
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "(role==='wizard'||role==='warlock'&&coveDay.relay?.received<at)",
                "(role===coveDay.eye.course.actor||role===coveDay.relay?.recipient&&coveDay.relay.received<at)",
            )
        ],
    )


def create(work, day, group, rows):
    parent = day / PROFILE
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, PROFILE)}
    doc = json.loads(files["storm.json"])
    require(
        doc["native"] == doc["ownTurns"]["parent"] == REFERENCE, "changed reference"
    )
    actual = {k: (group / k).read_bytes() for k in verify_bundle(group, PACK)}
    packet = json.loads(actual.pop("packet.json"))
    ref = day / REFERENCE
    verify_bundle(ref, REFERENCE)
    require(
        actual["adventure/party_source.mjs"]
        == (HERE / "party_source.mjs").read_bytes(),
        "unexpected party source",
    )
    for p in ("party_source", "ordinary_seat"):
        key = "adventure/" + p + ".mjs"
        actual[key] = (ref / key).read_bytes()
    doc["growth"][old.REFERENCE] = old.reference(packet, doc["rules"])
    scores = strengths()
    reach = {}
    for k, r in rows.items():
        sel = packet["selections"][k]
        p = sel["profile"]
        require(
            p == r["profile"]
            and sel["inputSha256"] == r["source"]
            and sel["familyWeight"] == r["weight"],
            "changed build",
        )
        (power,) = [n for n in scores[p["cls"]] if (n - 10) // 2 == p["stat"][0]]
        if k not in doc["growth"]:
            doc["growth"][k] = {
                "scores": [power],
                "sourceRef": "docs/work-notes/base-class-trial/cards.py",
                "sha256": storm_edition.CARDS_SHA,
                "profileRef": sel["sourceId"],
            }
        require(
            doc["growth"][k]["scores"][0] == power
            and doc["growth"][k]["profileRef"] == sel["sourceId"],
            "incorrect load",
        )
        reach[k] = {
            "id": r["key"],
            "weight": r["weight"],
            "digest": r["digest"],
            "source": sel["sourceId"],
            "hp": p["hp"],
            "slots": p["slots"],
            "active": sorted({"Dimension Door", "Arcane Eye"} & set(p["known"])),
            "provenance": sorted(
                {
                    (rule["printRef"]["name"], rule["basis"])
                    for rule in sel["rules"].values()
                    if rule.get("printRef", {}).get("name")
                    in ("Dimension Door", "Arcane Eye")
                    and "slot" in rule["families"]
                }
            ),
        }
    recording(files)
    packs = []
    fixed = doc["picks"][:2] + doc["picks"][3:]
    for start in range(0, len(rows), LIMIT):
        picks = list(rows)[start : start + LIMIT]
        section = {k: packet["selections"][k] for k in dict.fromkeys(fixed + picks)}
        content = dict(packet, selections=section)
        native = old.seal(work, {**actual, "packet.json": encode(content)})
        config = dict(
            doc,
            native=native.name,
            ownTurns=dict(doc["ownTurns"], parent=native.name),
            candidates=picks + ([old.REFERENCE] if not start else []),
        )
        binding = files["own-turn-binding.mjs"]
        require(binding.count(REFERENCE.encode()) == 3, "owned turns")
        pack = old.seal(
            work,
            {
                **files,
                "storm.json": encode(config),
                "own-turn-binding.mjs": binding.replace(
                    REFERENCE.encode(), native.name.encode()
                ),
            },
        )
        packs.append(
            {
                "edition": pack.name,
                "native": native.name,
                "candidates": config["candidates"],
            }
        )
    return packs, reach
