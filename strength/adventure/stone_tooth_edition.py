"""Reopen play after the reviewed 1E controller has withdrawn all four PCs.

A new child is reproducible either from the receipt bundle or from cold source.
The prior observation boundary stays available for a complete prefix check.
"""

import json
import tempfile
from pathlib import Path

from . import door_feedback as feedback
from . import entry_trials, mountain_positions
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FRONT = "439f73fd0bce2ef89033d724337f759591488e07f3d47d087617656d3753b8fe"
VOLUME = ROOT / "docs/work-notes/adventure-policy-evidence/feedback-20261213"
FILES = ("stone_tooth.mjs", "stone_party.mjs", "stone_reentry.mjs", "stone_clock.mjs")


def sources():
    found = {}
    inputs = {}
    for key, (name, pointer, pin) in json.loads(
        (HERE / "stone_tooth_pins.json").read_bytes()
    ).items():
        path = "5etools-src/data/" + name
        if path not in inputs:
            inputs[path] = json.loads((ROOT / path).read_bytes())
        row = inputs[path]
        for s in pointer.split("/")[1:]:
            row = row[int(s)] if isinstance(row, list) else row[s]
        require(digest(row) == pin, "changed chapter or rule: " + key)
        found[key] = {"ref": path + "#" + pointer, "sha256": pin}
    return found


def cold(work):
    root = work / "previous"
    front = feedback.exits.mountain_return_edition.build(root)
    controllers = feedback.exits.prepare(root, front.parent)
    waiting = feedback.install(root, root / controllers["clear"], "wait")
    return mountain_positions.revise(waiting, root / "actual", waiting.name)


def extend(files):
    install(
        files,
        "adventure/mountain_turns.mjs",
        [
            (
                "          if(departed.size===4",
                """          // No enemy is considered neutralized by this handover. It
          // terminates only the approach to the barred door, not the mission.
          if(phase==='entry'&&door.barred&&reached.size===0&&crossed.size===0&&
             failedPush.size===4&&ids.every((id,i)=>pc[i]===20&&able(day.party[i])&&!rescue.hasLoad(i))){
            stopReason='regroup-at-outer-edge';return true;
          }
          if(departed.size===4""",
            )
        ],
    )
    install(
        files,
        "adventure/mountain.mjs",
        [
            (
                "import {openPartyBattle}",
                "import {bindTrail} from './stone_tooth.mjs';\nimport {openPartyBattle}",
            ),
            ("openMountain({gridDoor=true,", "openMountain({trail={},gridDoor=true,"),
            ("let h,s,npc,light=0", "let road,h,s,npc,light=0"),
            ("lastLongRestFinished:null,", "lastLongRestFinished:0,"),
            (
                "armorHistory:()=>",
                """preferLow:()=>road?.preferLow(id),
      fallTrigger:req=>road?.fallTrigger(id,req),armorHistory:()=>""",
            ),
            (
                "bindScene({npcRegistry}){",
                "bindScene({npcRegistry,party,day,session}){",
            ),
            (
                "npc=npcRegistry;return {scene:{zones:zones.map",
                """npc=npcRegistry;
    road=bindTrail({party,day,session,ids,edition,entities,trail,npc,seed,gear,hands});
    return {scene:{zones:zones.concat(road.zones).map""",
            ),
            (
                "edges,entities,adapters,verification:",
                "edges:edges.concat(road.edges),entities,adapters:adapters.concat(road.adapters),verification:",
            ),
            (
                "local:npc.read(actorId)",
                "...(road.started()?{trail:road.view(actorId)}:{local:npc.read(actorId)})",
            ),
            (
                "if(state.started&&!s.nativeActive",
                "if(state.stopReason!=='regroup-at-outer-edge'&&state.started&&!s.nativeActive",
            ),
            (
                "const qualified=source==='verified'",
                "const qualified=state.stopReason!=='regroup-at-outer-edge'&&source==='verified'",
            ),
            (
                "return Object.freeze({player:Object.freeze({ids,",
                "return Object.freeze({trail:road,player:Object.freeze({ids,",
            ),
        ],
    )
    # Add only the precise timing route. Preserve native spell grants, cost,
    # inventory, action checks and the appropriation of the actual slot.
    install(
        files,
        "adventure/native_payments.mjs",
        [
            (
                "const {base,extraSeconds}=cast.timing, unit=",
                """const {base,extraSeconds}=cast.timing;
      const falling=spell==='Feather Fall'&&base.unit==='reaction'&&route==='slot'&&
        req.adapterId==='trail-fall'&&inventory.fallTrigger?.(req)&&a.react&&!a.incapacitated;
      const unit=falling?1:""",
            ),
            (
                "const duration=base.number*unit+extraSeconds;",
                "const duration=falling?0:base.number*unit+extraSeconds;",
            ),
            (
                "const channel=cast.timing.requiresCastingConcentration?",
                "const channel=falling?'reaction':cast.timing.requiresCastingConcentration?",
            ),
            (
                "    a.rest(r.kind==='long',dice);",
                """    if(r.kind==='short'&&a.p.cls==='Wizard'&&!a.used.has('recovery')&&inventory.preferLow?.()){
      check(a.p.level===3&&inventory.readableBook(id)&&a.p.slots[0]-a.slots[0]>=2,'invalid recovery choice');
      a.slots[0]+=2;
      a.used.add('recovery'); // suppress the default high-rank selection in Actor.rest
    }
    a.rest(r.kind==='long',dice);""",
            ),
            (
                "if(c.channel==='bonus')a.bonus=false;",
                "if(c.channel==='bonus')a.bonus=false;\n      if(c.channel==='reaction')a.react=false;",
            ),
        ],
    )
    files["adventure/trail_rules.json"] = encode(sources())
    for f in FILES:
        files["adventure/" + f] = (HERE / f).read_bytes()


def build(work, source=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "use external work")
    work.mkdir(parents=True, exist_ok=True)
    base = cold(work) if source is None else Path(source).resolve()
    entries = verify_bundle(base, FRONT)
    require(base.name == FRONT, "unreviewed starting party")
    files = {k: (base / k).read_bytes() for k in entries}
    packet = json.loads(files["packet.json"])
    kit = entry_trials.supply(packet["selections"]["Rogue:3:0:0:0:0"])
    files["adventure/trail_gear.json"] = encode(kit)
    extend(files)
    manifest = encode({n: sha(b) for n, b in files.items()})
    target = work / sha(manifest)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=work) as d:
            out = Path(d) / "child"
            for n, b in files.items():
                write(out / n, b)
            write(out / "manifest.json", manifest)
            out.rename(target)
    verify_bundle(base, FRONT)
    verify_bundle(target, target.name)
    return target
