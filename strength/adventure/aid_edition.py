"""Switch a real member before the opening rest. No changes to the sealed trial."""

import json
import tempfile
from pathlib import Path

from . import relief_response as study
from . import storm_edition
from .cove_eye_edition import install
from .field_profiles import packet_rows, require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode, verify_bundle

NATIVE = "0adfa6a8842c57775e40581d10cc609f1f7dc070d8e3b2268cccd1024a39bd17"
TAVERN = "1474cc381cb6e8ff30462eebf0918642b719efa5e81b3e123a523e63bb32e0b2"
REFERENCE = "Ref:10:0:0:0:0"
PROFILE = "185a6be4c282bacddf2804ea907593b5be931cb280eeee07c4bc05e36cffd68e"
SPEAKERS = ("seat", "delegate")
ARMS = ("Warlock", "Ref")


def seal(work, files):
    require(not work.resolve().is_relative_to(ROOT), "external directory required")
    manifest = encode({k: sha(v) for k, v in files.items()})
    dest = work / sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            new = Path(tmp) / "edition"
            for path, content in files.items():
                write(new / path, content)
            write(new / "manifest.json", manifest)
            new.rename(dest)
    verify_bundle(dest, dest.name)
    return dest


def reference(packet, rules):
    (row,) = packet_rows("Ref", 10, None)
    require(
        row["digest"] == PROFILE
        and row["source"]
        == "b5e1d3421a030e35d88bd5cc2fc318cb61907cb4eb67cd993b5c1381df14eb76",
        "reference changed",
    )
    source = (
        "adventure-source-input-v1:" + row["source"] + "#/profiles/0/alternatives/0"
    )

    def attach(path, pointer):
        ref = {
            "path": path,
            "pointer": pointer,
            "sourceId": path + "#" + pointer,
            "sha256": sha((ROOT / path).read_bytes()),
            "visibility": "public",
        }
        packet["sources"].append(ref)
        return ref

    path = "docs/work-notes/base-class-trial/cards.py"
    actor = attach(path, "attributes/Ref")
    scores = [12, 14, 14, 14, 14, 14]
    require(
        actor["sha256"] == storm_edition.CARDS_SHA
        and b'if cls=="Ref":return (12,14,14,14,14,14)' in (ROOT / path).read_bytes()
        and [(n - 10) // 2 for n in scores] == row["profile"]["stat"],
        "Ref ability growth",
    )
    rests = {}
    for name in ("Long Rest", "Short Rest"):
        rule = rules[name]
        f, ptr = rule["ref"].split("#")
        _, section, i = ptr.split("/")
        require(
            json.loads((ROOT / f).read_bytes())[section][int(i)] == rule["row"]
            and rule["row"]["name"] == name,
            "rest drift",
        )
        rests[name] = attach(f, ptr)
    packet["control"] = {
        "identity": "Ref",
        "level": 10,
        "profile": row["profile"],
        "sourceId": source,
        "access": {"classRef": actor},
        "martial": {"resources": [], "ruleRefs": rests},
    }
    return {
        "profileRef": source,
        "sourceRef": path,
        "sha256": actor["sha256"],
        "scores": scores,
        "toolsProficient": False,
        "sleightProficient": False,
        "sleightModifier": 2,
    }


def assemble(work, prior):
    files = {k: (prior / k).read_bytes() for k in verify_bundle(prior, TAVERN)}
    base = prior.parent / NATIVE
    native = {k: (base / k).read_bytes() for k in verify_bundle(base, NATIVE)}
    packet = json.loads(native["packet.json"])
    config = json.loads(files["storm.json"])
    require(
        config["native"] == config["ownTurns"]["parent"] == NATIVE
        and config["picks"][2] == "Warlock:10:0:0:0:0",
        "different party",
    )
    config["growth"][REFERENCE] = reference(packet, config["rules"])
    native["packet.json"] = encode(packet)
    native["adventure/ordinary_seat.mjs"] = (HERE / "ordinary_seat.mjs").read_bytes()
    install(
        native,
        "adventure/party_source.mjs",
        [
            (
                "import {loadEdition}",
                "import {referenceRow,bindReference} from './ordinary_seat.mjs';\nimport {loadEdition}",
            ),
            (
                "for(const member of members){",
                "for(const member of members){\n    if(member.pick==='"
                + REFERENCE
                + "'){rows.set(member.id,referenceRow(member,packet.control));continue;}",
            ),
            (
                "for(const [id,r] of rows){",
                "for(const [id,r] of rows){\n    if(r.reference){actors.push(bindReference(r,world,{index,catalog,dice,rests:()=>rests,currentTurn}));continue;}",
            ),
        ],
    )
    child = seal(work, native)
    config["native"] = config["ownTurns"]["parent"] = child.name
    turns = files["own-turn-binding.mjs"]
    require(turns.count(NATIVE.encode()) == 3, "unbound turns")
    files["own-turn-binding.mjs"] = turns.replace(NATIVE.encode(), child.name.encode())
    files["receipt_observer.mjs"] = (HERE / "receipt_observer.mjs").read_bytes()
    install(
        files,
        "verify.mjs",
        [
            (
                "import {verifyFeedback}",
                "import {observe} from './receipt_observer.mjs';\nimport {verifyFeedback}",
            ),
            (
                "flow,rankEligible:false,original:",
                "witness:observe({game,party,end,people,original,coveDay,fireAt}),flow,rankEligible:false,original:",
            ),
        ],
    )
    cases = {}
    for speaker in SPEAKERS:
        if speaker == "delegate":
            install(
                files,
                "respite_watch.mjs",
                [
                    (
                        "formation!=='enter'&&id==='warlock'&&!called",
                        "formation!=='enter'&&id==='rogue'&&!called",
                    )
                ],
            )
        for arm in ARMS:
            config["picks"][2] = arm + ":10:0:0:0:0"
            cases[speaker, arm] = seal(work, {**files, "storm.json": encode(config)})
    return child, cases


def build(work):
    return assemble(work, study.scene(work, study.engine.build(work), "tavern"))
