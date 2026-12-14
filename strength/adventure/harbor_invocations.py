"""Separate initial build sensitivity. No changes to the paid roster or to its choice rates."""

import argparse
import json
from pathlib import Path

from . import aid_edition as sealed
from . import harbor_matching as guide
from . import harbor_pairs as pairs
from . import party_edition as party
from . import steading_choices as forms
from . import stone_days as runner
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

PICK = "Warlock:10:0:0:0:0"
GIFT = "Gift of the Protectors"
VISION = "Visions of Distant Realms"
VERSIONS = {
    GIFT: "81d899f1d97adb0c12cbdf3e97671e38cc5b12591665b7c3fa71c451186a6535",
    VISION: "b0e93ea0bc67392327d60ac626fcb3efbf2a1f26a821368aeea4f0a8f5dcbb05",
}


def history(name):
    require(name in VERSIONS, "unknown build")
    record = {k: v[:10] for k, v in forms.invocation_journal().items()}
    record["levels"][8]["gained"] = [{"invocation": name + "|XPHB"}]
    return record


def select(work, name):
    spell = json.loads((ROOT / "5etools-src/data/optionalfeatures.json").read_bytes())[
        "optionalfeature"
    ][224]
    require(
        digest(spell)
        == "df49070cf6b2c5926382d22b01249dc26c93278324b03ecc35721417aff070da",
        "review invocation",
    )
    path = party.build(
        work,
        [PICK],
        cantrip_choices={PICK: forms.CANTRIPS[forms.PICKS[2]]},
        invocation_choices={PICK: history(name)},
    )
    verify_bundle(path, VERSIONS[name])
    return path


def branch(work, team, name, edition, selection):
    folder = work / edition
    files = {k: (folder / k).read_bytes() for k in verify_bundle(folder, edition)}
    base = work / team["native"]
    native = {k: (base / k).read_bytes() for k in verify_bundle(base, team["native"])}
    verify_bundle(selection, VERSIONS[name])
    packet = json.loads(native["packet.json"])
    incoming = json.loads((selection / "packet.json").read_bytes())
    require(
        packet["index"] == incoming["index"] and packet["world"] == incoming["world"],
        "different spells",
    )
    sel = incoming["selections"][PICK]
    old = packet["selections"][PICK]
    for k in ("slots", "stat", "skills", "hp", "releasable", "arcanum"):
        require(sel["profile"][k] == old["profile"][k], "initial card changed")
    require(
        sel["access"]["selectedBuild"]["selected"]
        == old["access"]["selectedBuild"]["selected"]
        and sel["tome"]["invocations"]["known"][-1]["name"] == name
        and "Arcane Eye" not in sel["profile"]["known"],
        "invented preparation",
    )
    packet["selections"][PICK] = sel
    observed = {}
    for ref in packet["sources"] + incoming["sources"]:
        label = ref["path"], ref["pointer"], ref["sourceId"]
        require(
            observed.setdefault(label, ref)["sha256"] == ref["sha256"],
            "conflicting source",
        )
    packet["sources"] = list(observed.values())
    native["packet.json"] = encode(packet)
    native["adventure/harbor_vision.mjs"] = (HERE / "harbor_vision.mjs").read_bytes()
    install(
        native,
        "adventure/party_source.mjs",
        [
            (
                "import {loadEdition}",
                "import {withVision,origin} from './harbor_vision.mjs';\nimport {loadEdition}",
            ),
            (
                "rows.set(id,{member:{...member},sel,grants,sourceInventory:freeze(sourceInventory)});",
                """if(id==='wizard'&&sel.identity==='Warlock'){
      const track=origin(sel,index);if(track)sourceInventory.push(track);
    }
    rows.set(id,{member:{...member},sel,grants,sourceInventory:freeze(sourceInventory)});""",
            ),
            (
                "const io=cunning?.io??rmi?.io??baseIO;r.cunning=cunning;",
                """const regular=cunning?.io??rmi?.io??baseIO;
    const io=id==='wizard'&&sel.identity==='Warlock'?withVision(regular,{sel,actor,index,catalog,inventory:m.inventory,id}):regular;
    r.cunning=cunning;""",
            ),
        ],
    )
    child = sealed.seal(work, native)
    cfg = json.loads(files["storm.json"])
    require(
        cfg["native"] == cfg["ownTurns"]["parent"] == team["native"]
        and PICK in cfg["subjects"],
        "wrong admission",
    )
    cfg["native"] = cfg["ownTurns"]["parent"] = child.name
    cfg["subjects"] = [PICK]
    cfg["growth"][PICK]["profileRef"] = sel["sourceId"]
    cfg["invocation"] = name
    files["storm.json"] = encode(cfg)
    files["own-turn-binding.mjs"] = files["own-turn-binding.mjs"].replace(
        team["native"].encode(), child.name.encode()
    )
    install(
        files,
        "cove_eye.mjs",
        [
            (
                "g.resource===eye&&g.families?.includes('slot')",
                "g.resource===eye&&(g.families?.includes('slot')||g.families?.includes('invocation-eye'))",
            ),
            (
                "claim:{spell:eye,grantId:g.grantId,route:'slot'}",
                "claim:{spell:eye,grantId:g.grantId,rank:4,route:g.families.includes('invocation-eye')?'invocation-eye':'slot'}",
            ),
            (
                "if(!own().own.state.prepared.includes(eye)||!action(scout,'describe-return-route'))return false;",
                """if(!own().visible.coveDay.eye.canAttempt||!action(scout,'describe-return-route'))return false;""",
            ),
            (
                "{hasDirections:!!direction,active:!!live()",
                "{canAttempt:entry.actor.prepared.has(eye)||entry.sourceInventory.some(g=>g.resource===eye&&g.families?.includes('invocation-eye')),hasDirections:!!direction,active:!!live()",
            ),
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                """assert.ok(e.payment.paid&&e.payment.claim.spell===name&&e.before[role].state.prepared.includes(name));
    assert.equal(paid[0].before[role].state.slots[rank-1]-paid[0].after[role].state.slots[rank-1],1);""",
                """assert.ok(e.payment.paid&&e.payment.claim.spell===name);
    if(e.payment.claim.route==='invocation-eye'){
      const member=game.party.actors.find(x=>x.id===role);
      assert.equal(game.binding.invocation,'Visions of Distant Realms');
      assert.ok(name===eye&&role==='wizard'&&member.actor.p.cls==='Warlock'&&e.channel==='main');
      assert.equal(rank,null);assert.equal(e.payment.cost.rank,4);
      assert.equal(e.payment.cost.sourceRef.pointer,'/optionalfeature/224');
      assert.ok(!e.before[role].state.prepared.includes(name));
      assert.equal(paid[0].after[role].state.con,eye);
      assert.deepEqual(paid[0].before[role].state.slots,paid[0].after[role].state.slots);
    }else{
      assert.ok(e.before[role].state.prepared.includes(name));
      assert.equal(paid[0].before[role].state.slots[rank-1]-paid[0].after[role].state.slots[rank-1],1);
    }""",
            ),
            (
                "observations:observed(",
                "feature:game.binding.invocation,observations:observed(",
            ),
        ],
    )
    return sealed.seal(work, files), child


def inputs():
    results = []
    for _, n in guide.face_controls():
        for host in pairs.HOSTS:
            q = pairs.case(n, PICK, host, 0)
            results.append(q)
            results.append(pairs.case(n, PICK, host, 0, "no-rest"))
            results.append(pairs.case(n, PICK, host, 0, "no-note"))
            results.append(
                dict(q, label="no-pouch", world=dict(q["world"], pouches=False))
            )
            results.append(
                dict(q, label="sealed", world=dict(q["world"], corridor="blocked"))
            )
    return results


def base_group(work):
    teams = json.loads((work / "teams.json").read_bytes())["groups"]
    (group,) = [g for g in teams if PICK in g["subjects"]]
    versions = json.loads((work / "matched.json").read_bytes())["groups"]
    (parent,) = [
        g["edition"]
        for g in versions
        if g["parent"] == group["edition"] and g["placement"] == "original"
    ]
    return group, parent


def run(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "invocations.json").exists(),
        "new external run",
    )
    team, parent = base_group(work)
    cases = inputs()
    result = {}
    for name in VERSIONS:
        origin = select(work, name)
        f, native = branch(work, team, name, parent, origin)
        print(name, f.name, len(cases), flush=True)
        rows = runner.jobs(
            [*runner.NODE, str(f / "verify.mjs"), str(f)], cases, workers, 2
        )
        verify_bundle(f, f.name)
        verify_bundle(native, native.name)
        write(work / (f.name + ".jsonl"), runner.lines(rows))
        result[name] = {
            "original": origin.name,
            "edition": f.name,
            "native": native.name,
            "records": digest(rows),
            "journal": history(name),
        }
    write(
        work / "invocations.json",
        encode(
            {
                "plan": digest(cases),
                "arms": result,
                "parent": parent,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("teams", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.teams.resolve(), a.workers)
