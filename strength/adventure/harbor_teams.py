"""Actual Guard/Guide templates and the same Ref/Bard openings on the new 2D journey."""

import json

from . import aid_edition as old
from . import course_party as parties
from . import harbor_edition as harbor
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE
from .validation import encode, verify_bundle

REF = old.REFERENCE
BARDS = tuple(f"Bard:10:0:0:{k}:0" for k in range(6))
GUIDE = "Guide:10:0:0:0:0"
GUARD = "Guard:10:0:0:0:0"


def authority(files):
    files["adventure/companion_skills.mjs"] = (
        HERE / "companion_skills.mjs"
    ).read_bytes()
    install(
        files,
        "adventure/party_source.mjs",
        [
            (
                "if(member.pick==='Ref:10:0:0:0:0'){rows.set(member.id,referenceRow(member,packet.control));continue;}",
                """if(Object.hasOwn(packet.ordinary,member.pick)){
      rows.set(member.id,referenceRow(member,packet.ordinary[member.pick]));continue;
    }""",
            )
        ],
    )
    install(
        files,
        "adventure/native.mjs",
        [
            (
                "export {Actor,Dice,prepareProfiles}",
                "export {Actor,Dice,prepareProfiles,commoner}",
            )
        ],
    )
    install(
        files,
        "adventure/ordinary_seat.mjs",
        [
            (
                "import { Actor, prepareProfiles }",
                "import {companionSkills} from './companion_skills.mjs';\nimport { Actor, prepareProfiles,commoner }",
            ),
            ("member.id === 'warlock' &&", "sel.seats.includes(member.id) &&"),
            (
                "sel.identity === 'Ref' &&",
                "['Guard','Guide','Ref'].includes(sel.identity) &&",
            ),
            ("const [p] = prepareProfiles", "const [source] = prepareProfiles"),
            (
                "world.adventurePrepared[id] =",
                """const p=sel.identity==='Ref'?source:companionSkills(commoner(source,sel.identity));
  world.adventurePrepared[id] =""",
            ),
        ],
    )


def controls(files):
    files["harbor_roles.mjs"] = (HERE / "harbor_roles.mjs").read_bytes()
    install(
        files,
        "storm.mjs",
        [
            (
                "function openStorm({seed=1,",
                "function openStorm({subject,partner,seed=1,",
            ),
            (
                "const fireAt=28806,",
                """check(binding.subjects.includes(subject)&&binding.partners.includes(partner)&&kit==='rogue'&&!prepareWater,'wrong team or reserved kit');
  const team=[subject,binding.guard,partner,binding.guide];
  const fireAt=28806,""",
            ),
            ("pick:picks[i]", "pick:team[i]"),
            (
                "if(extension){\n    const book=",
                "if(extension&&subject.split(/[:/]/)[0]==='Wizard'){\n    const book=",
            ),
            (
                "const canReadBook=id=>id==='wizard'&&",
                "const canReadBook=id=>id==='wizard'&&subject.split(/[:/]/)[0]==='Wizard'&&",
            ),
            ("if(i<3&&pouches)", "if((i===0||i===2)&&pouches)"),
        ],
    )
    install(
        files,
        "cove_scout.mjs",
        [
            (
                "const who=member(wizard), access=who.access(), ordinary=",
                """const who=member(wizard);
    if(who.actor.p.cls!=='Wizard')return;
    const access=who.access(), ordinary=""",
            )
        ],
    )
    install(
        files,
        "respite_watch.mjs",
        [("perform(scout,'hide','bonus')", "perform(scout,'hide','main')")],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "perform(lead,'hide',lead==='rogue'?'bonus':'main')",
                "perform(lead,'hide','main')",
            ),
            ("perform(scout,'hide','bonus')", "perform(scout,'hide','main')"),
            (
                "if(!['rogue','warlock'].includes(lead))",
                "if(lead!=='rogue'||scouting!=='none'||lockPlan!=='available')",
            ),
        ],
    )
    install(
        files,
        "feedback_checks.mjs",
        [
            ("e.actorId==='rogue'?'bonus':'main'", "'main'"),
            ("e.actorId==='rogue'?13:6", "7"),
            ("e.actorId==='rogue'?2:1", "1"),
            ("e.actorId==='rogue'?10:1", "1"),
        ],
    )
    install(
        files,
        "receipt_observer.mjs",
        [
            (
                "assert.ok(['Ref', 'Warlock'].includes(kind));",
                "assert.ok(['Ref','Bard'].includes(kind));",
            )
        ],
    )
    install(
        files,
        "course_check.mjs",
        [
            (
                "game.party.actors.find((a) => a.id === 'warlock').actor.p.cls === 'Warlock'",
                "game.party.actors.find((a) => a.id === 'warlock').actor.prepared.has('Dimension Door')",
            )
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "import {delivery}",
                "import {checkCrew} from './harbor_roles.mjs';\nimport {delivery}",
            ),
            (
                "port,route:verifyCourse(",
                "team:checkCrew({game,world,policy,r,events,actions,prep}),port,route:verifyCourse(",
            ),
        ],
    )


def build(work, parent, group, packages, subset=None, panel=None):
    """Use the sealed class selections. Only add source-validated Bard partners."""
    verify_bundle(group, parties.PACK)
    origin = json.loads((group / "packet.json").read_bytes())
    prior = parent.parent / parties.REFERENCE
    verify_bundle(prior, parties.REFERENCE)
    template = json.loads((prior / "packet.json").read_bytes())["control"]
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    config = json.loads(files["storm.json"])
    require(
        config["card"] == harbor.check_inputs()
        and config["native"] == parties.REFERENCE,
        "wrong mission",
    )
    controls(files)
    receipts = []
    strengths = parties.strengths()
    for section in packages:
        if subset and not set(section["candidates"]) & set(subset):
            continue
        source = (panel or parent.parent) / section["native"]
        native = {
            k: (source / k).read_bytes()
            for k in verify_bundle(source, section["native"])
        }
        packet = json.loads(native.pop("packet.json"))
        require(
            packet["control"] == template and packet["world"] == origin["world"],
            "different ordinary actor or world",
        )
        check = {**config["growth"]}
        teamrefs = {REF: dict(template, seats=["wizard", "warlock"])}
        for job, seat, code, score in (
            ("Guide", "rogue", GUIDE, 12),
            ("Guard", "cleric", GUARD, 16),
        ):
            # These are lower bounds (even values with the template modifiers).
            # Only used for a 15 lb personal load and the carried items.
            ref = template["sourceId"] + "-" + job
            teamrefs[code] = dict(template, identity=job, sourceId=ref, seats=[seat])
            check[code] = {
                "profileRef": ref,
                "scores": [score],
                "sleightModifier": 7 if job == "Guide" else 2,
                "toolsProficient": job == "Guide",
                "sleightProficient": False,
            }
        packet["ordinary"] = teamrefs
        for k in (*BARDS, *section["candidates"]):
            if k == REF:
                continue
            sel = origin["selections"][k]
            require(
                sel == packet["selections"].setdefault(k, sel),
                "different selected subject",
            )
            (power,) = [
                v
                for v in strengths[sel["profile"]["cls"]]
                if (v - 10) // 2 == sel["profile"]["stat"][0]
            ]
            check[k] = {"profileRef": sel["sourceId"], "scores": [power]}
        authority(native)
        binding = old.seal(work, {**native, "packet.json": encode(packet)})
        config2 = dict(
            config,
            subjects=section["candidates"],
            partners=[REF, *BARDS],
            guide=GUIDE,
            guard=GUARD,
            growth=check,
            native=binding.name,
            ownTurns=dict(config["ownTurns"], parent=binding.name),
        )
        refreshed = files["own-turn-binding.mjs"].replace(
            parties.REFERENCE.encode(), binding.name.encode()
        )
        folder = old.seal(
            work,
            {**files, "storm.json": encode(config2), "own-turn-binding.mjs": refreshed},
        )
        receipts.append(
            {
                "edition": folder.name,
                "native": binding.name,
                "subjects": section["candidates"],
            }
        )
    return receipts
