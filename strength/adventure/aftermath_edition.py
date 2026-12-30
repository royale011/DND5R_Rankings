"""Read-only parents. Apply the same observer and original ordinary-seat source on each side."""

import json
from functools import lru_cache

from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import packet_rows, require
from .live_pilot import HERE, ROOT, sha
from .validation import encode, verify_bundle

BASES = {
    "2A": (
        "giants",
        "4c93b70fc9a380392e7d8e4c642f033d7318b123ffa71d81cf50f3170271731e",
    ),
    "4D": (
        "workshop_exit",
        "2b97bc7aa1872fd9fc2560a40abf0bb74a4065b0479e5be7ee3074304e47358f",
    ),
    "4A": (
        "icecrown_finish",
        "8cd6a462429be6b675ebf701b0bd50f7365ec67b8ad338213d56f04fe0507ebd",
    ),
}
PINS = {
    5: (
        "461e7a314faa1215ab3703f16c3863933c5f4ad19e7b865bc4ac1718d84a82b2",
        "0e61d5d4fe92a9b0951fe8d0da16eb7f28c66f373f0cf4b90973d98fc461a381",
    ),
    17: (
        "1c2f1add481b2c0a16cde87c320616ab8e78a1c97d12de8e9718cb1cb9803657",
        "588c3b539246cdca404270703120b361f179f2062a118a9c09b241fb1b50b2d5",
    ),
    19: (
        "5711553ca18498cdc22ba9be772b50c9e834174f9223e6d96a9337d6b8ae98b1",
        "a90242573dcdd4f73a634477095e4829976378a779a8ecd8c5cb3fad1420c6c6",
    ),
}


def files(root):
    return {k: (root / k).read_bytes() for k in verify_bundle(root, root.name)}


def parent(root, day):
    name, pin = BASES[day]
    p = root / name / pin
    require(not root.resolve().is_relative_to(ROOT), "use an external workspace")
    if not p.exists():
        import importlib

        p.parent.mkdir(parents=True, exist_ok=True)
        made = importlib.import_module("." + name + "_edition", __package__).build(
            p.parent
        )
        require(made == p, "different parent")
    verify_bundle(p, pin)
    return p


@lru_cache(maxsize=3)
def reference(lv):
    (row,) = packet_rows("Ref", lv, None)
    require((row["source"], row["digest"]) == PINS[lv], "different reference")
    p = row["profile"]
    require(
        p["stat"] == [1, 2, 2, 2, 2, 2]
        and p["level"] == lv
        and p["ac"] == 16
        and not any(p[k] for k in ("known", "gear", "trained")),
        "invalid control",
    )

    def attach(path, ptr):
        return {
            "path": path,
            "pointer": ptr,
            "sha256": sha((ROOT / path).read_bytes()),
            "sourceId": path + "#" + ptr,
            "visibility": "public",
        }

    base = "docs/work-notes/base-class-trial/cards.py"
    require(
        b'if cls=="Ref":return (12,14,14,14,14,14)' in (ROOT / base).read_bytes(),
        "different control attributes",
    )
    card = attach(base, "attributes/Ref")
    path = "5etools-src/data/variantrules.json"
    rules = json.loads((ROOT / path).read_bytes())["variantrule"]
    refs = {
        r["name"]: attach(path, "/variantrule/" + str(i))
        for i, r in enumerate(rules)
        if r.get("source") == "XPHB" and r["name"] in ("Long Rest", "Short Rest")
    }
    require(len(refs) == 2, "unbound rest")
    return {
        "identity": "Ref",
        "level": lv,
        "profile": p,
        "sourceId": "adventure-source-input-v1:"
        + row["source"]
        + "#/profiles/0/alternatives/0",
        "access": {"classRef": card},
        "martial": {"resources": [], "ruleRefs": refs},
    }, [card, *refs.values()]


def ordinary(body, lv, slot="cleric"):
    src, pins = reference(lv)
    key = f"Ref:{lv}:0:0:0:0"
    packet = json.loads(body["packet.json"])
    packet["control"] = src
    packet["sources"] += pins
    body["packet.json"] = encode(packet)
    path = "adventure/ordinary_seat.mjs"
    body[path] = (HERE / "ordinary_seat.mjs").read_bytes()
    install(
        body,
        path,
        [
            ("member.id === 'warlock'", f"member.id === '{slot}'"),
            ("sel.level === 10", f"sel.level === {lv}"),
        ],
    )
    install(
        body,
        "adventure/party_source.mjs",
        [
            (
                "import {loadEdition}",
                "import {referenceRow,bindReference} from './ordinary_seat.mjs';\nimport {loadEdition}",
            ),
            (
                "for(const member of members){",
                "for(const member of members){\n    if(member.pick==='"
                + key
                + "'){rows.set(member.id,referenceRow(member,packet.control));continue;}",
            ),
            (
                "for(const [id,r] of rows){",
                "for(const [id,r] of rows){\n    if(r.reference){actors.push(bindReference(r,world,{index,catalog,dice,rests:()=>rests,currentTurn}));continue;}",
            ),
        ],
    )
    levels = "adventure/battle-levels.json"
    if levels in body:
        install(
            body,
            "adventure/party_battle.mjs",
            [
                (
                    "const chassis=new Set(['Wizard','Cleric','Warlock','Rogue']);",
                    "const chassis=new Set(['Wizard','Cleric','Warlock','Rogue','Ref']);",
                )
            ],
        )
        x = json.loads(body[levels])
        x[key] = {"level": lv, "profileRef": src["sourceId"], "gaps": []}
        body[levels] = encode(x)
    return key, src, pins[0]


def add(body, name, folder="adventure/"):
    body[folder + name] = (HERE / name).read_bytes()


def constants(body, policy, mode, folder="adventure/"):
    require(mode in ("square", "alternating", "straight"), "invalid rule")
    body[folder + "aftermath_config.mjs"] = (
        b"export const plan=" + encode(policy) + b", mode=" + encode(mode) + b";\n"
    )


def build(root, day, mode, policy, control):
    p = parent(root, day)
    body = files(p)
    if day == "2A":
        from .aftermath_town import apply
    elif day == "4D":
        from .aftermath_shop import apply
    elif day == "4A":
        from .aftermath_ice import apply
    else:
        raise ValueError(day)
    apply(body, p, mode, policy, control)
    return seal(p.parent, body)
