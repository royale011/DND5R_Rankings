"""Bind the signed 1E front-door program to a paid opening with four distinct seats."""

from strength.storage import ROOT
from pathlib import Path
import json, sys
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.adventure import burden_sheets as gear, mission_registry

HERE = Path(__file__).resolve().parent
T = "adventure/mountain_turns.mjs"
R = "runtime/standard/tier-adventure-days/trial/"


def cut(s, a, b, repl):
    left = s.index(a)
    right = s.index(b, left + len(a))
    return s[:left] + repl + s[right:]


def sub(s, a, b, n=1):
    require(s.count(a) == n, ("recheck adapter", a, s.count(a)))
    return s.replace(a, b)


def sheets(sk, packet, base):
    result = {}
    references = {}
    rules = json.loads(
        (ROOT / "5etools-src/data/class/class-fighter.json").read_bytes()
    )
    refs = {
        v["name"]: f"5etools-src/data/class/class-fighter.json#/{group}/{i}"
        for group in ("classFeature", "subclassFeature")
        for i, v in enumerate(rules[group])
        if v.get("source") == "XPHB"
        and v["level"] <= 3
        and v.get("subclassShortName", "Champion") == "Champion"
    }

    for name, rows in sk["hands"].items():
        cls = name.split("/")[0]
        paid = gear.kit(cls, 3, "cache")
        require(encode(paid) == encode(sk["kit"][cls]), "unreviewed inventory")
        goods = {n: t for n, t, _ in paid["items"]}
        bow = next((w for w in ("Longbow", "Shortbow") if w in goods), None)
        if bow:
            require(
                "Arrows (20)" in goods and "Quiver" in goods and not paid["shield"],
                "bow",
            )
        side = next(
            (
                w
                for w in (
                    "Shortsword",
                    "Dagger",
                    "Greataxe",
                    "Mace",
                    "Longsword",
                    "Quarterstaff",
                    "Spear",
                )
                if w in goods
            ),
            None,
        )
        for rec in rows:
            label = rec["pick"]
            entry = packet["control"] if name == "Ref" else packet["selections"][label]
            require(entry["identity"] == name and entry["level"] == 3, "wrong seat")
            stored = rec["profile"]
            require(
                stored == entry["profile"]
                or label in base
                and all(
                    v == entry["profile"].get(k)
                    for k, v in stored.items()
                    if k != "known"
                )
                and set(stored["known"]) <= set(entry["profile"]["known"]),
                "different attendance " + label,
            )
            require(
                stored["cls"] == cls
                and [((v - 10) // 2) for v in paid["stats"]] == stored["stat"],
                ("stats", label),
            )
            for weapon in (bow, side):
                if weapon:
                    references[weapon] = gear.item(weapon)["ref"]
            tradition = (
                packet["selections"]
                .get(cls + ":3:0:0:0:0", {})
                .get("access", {})
                .get("classCantrips", [])
            )
            learned = [
                s
                for s in tradition
                if s in {"Ray of Frost", "Sacred Flame", "Eldritch Blast"}
            ]
            if learned:
                require(
                    learned
                    == [
                        {
                            "Wizard": "Ray of Frost",
                            "Cleric": "Sacred Flame",
                            "Warlock": "Eldritch Blast",
                        }[cls]
                    ],
                    "different class grants",
                )
            result[label] = dict(
                cantrip=learned,
                symbol="Amulet" in goods,
                preserve="5etools-src/data/class/class-cleric.json#/subclassFeature/214"
                if stored["short"] == "Life"
                else None,
                cls=cls,
                short=stored["short"],
                wind=refs["Second Wind"] if cls == "Fighter" else None,
                mind=refs["Tactical Mind"] if cls == "Fighter" else None,
                surge=refs["Action Surge"] if cls == "Fighter" else None,
                athlete=refs["Remarkable Athlete"]
                if stored["short"] == "Champion"
                else None,
                identity=name,
                sourceId=entry["sourceId"],
                armor=paid["armor"],
                shield=paid["shield"],
                ac=paid["baseAC"],
                weight=paid["load100"],
                strength=paid["strength"],
                bow=bow,
                side=side,
                bowWeight=gear.item(bow)["hundredths"] if bow else 0,
                sideWeight=gear.item(side)["hundredths"] if side else 0,
                focus=any(
                    w in goods
                    for w in (
                        "Amulet",
                        "Orb",
                        "Crystal",
                        "Sprig of Mistletoe",
                        "Flute",
                        "Tinker's Tools",
                    )
                ),
                features=[stored["flags"], stored["skillTraits"], stored["gear"]],
                trained=list(stored["trained"]),
                init=stored["stat"][1],
                mass=rec["probability"],
                skills=stored["skills"],
            )
    return dict(sheets=result, items=references, proof=digest(sk))


def build(root, deck, out):
    require(not out.exists() and out.resolve().is_relative_to("/tmp"), "scratch")
    out.mkdir()
    unit = json.loads((root / "bindings.json").read_bytes())
    require(
        unit["target"] == mission_registry.current(3, "1E").signature
        and unit["units"]
        == {
            "reference": "ab81c18cbb93c6cfcf86cc12969b84e734cf64da5f576998bf5466f18316ba5d",
            "cleric": "f9b534cbad117213ae3851e0d5ff7297f67a534faace4333e2a04b154ba29e0f",
        },
        "rebuild gate",
    )
    files = opened(root / unit["units"]["reference"])
    model = opened(root / unit["units"]["cleric"])
    address = (deck / "address").read_text()
    require(
        address == "6be009fbddf76a8c8587adac8c2d7bdb148b395e1dfd303f033e1f25b1466893",
        "changed choices",
    )
    add = opened(deck / "expanded" / address)
    packet = json.loads(files["packet.json"])
    extra = json.loads(add["packet.json"])
    require(
        packet["index"] == extra["index"] and packet["world"] == extra["world"],
        "different source universe",
    )
    base = set(packet["selections"])
    packet["selections"] = {**extra["selections"], **packet["selections"]}
    references = {}
    for r in packet["sources"] + extra["sources"]:
        key = (r["sourceId"], r["path"], r["pointer"])
        require(
            references.setdefault(key, r)["sha256"] == r["sha256"], "conflicting source"
        )
    packet["sources"] = list(references.values())
    reg = sheets(json.loads((deck / "choices.json").read_bytes()), packet, base)
    files["packet.json"] = encode(packet)

    def body(k, s):
        files["adventure/" + k + ".mjs"] = s.encode()

    def text(k):
        return files["adventure/" + k + ".mjs"].decode()

    files["adventure/rotation.json"] = encode(reg)
    binding = json.loads(model["adventure/mountain-binding.json"])
    binding["refs"].update({k: dict(ref=v) for k, v in reg["items"].items()})
    binding["refs"]["Preserve Life"] = {
        "ref": reg["sheets"]["Cleric/Life Domain/XPHB:3:0:0:0:0"]["preserve"]
    }
    binding["refs"]["Second Wind"] = {"ref": reg["sheets"]["Fighter:3:0:0:0:0"]["wind"]}
    files["adventure/mountain-binding.json"] = encode(binding)
    # Same native payment and rest authorities, expanded source nominations.
    src = add["adventure/party_source.mjs"].decode()
    src = "import {referenceRow,bindReference} from './ordinary_seat.mjs';\n" + src
    src = sub(src, "adventure-party-expansion-v1", "adventure-party-battle-v2")
    src = sub(
        src,
        "const {id,pick}=member,",
        "if(member.pick==='Ref:3:0:0:0:0'){rows.set(member.id,referenceRow(member,packet.control));continue;}\n    const {id,pick}=member,",
    )
    src = sub(
        src,
        "const {member:m,sel,grants,sourceInventory}=r,a=",
        "if(r.reference){actors.push(bindReference(r,world,{index,catalog,dice,rests:()=>rests,currentTurn}));continue;}\n    const {member:m,sel,grants,sourceInventory}=r,a=",
    )
    body("party_source", src)
    # The gate packet has injury and trail state absent from the generic
    # expansion. Keep those hooks and derive the native admission table
    # from the signed expansion. Never grant a spell merely by name.
    from strength.adventure import party_edition

    native = "adventure/native_payments.mjs"
    patched = party_edition._subclass_payments(
        files[native],
        {
            k: v
            for k, v in extra["selections"].items()
            if v.get("subclass", {}).get("casting", {}).get("featureRef")
        },
    )
    prefix = b"const subclassProfiles=new Map("

    def registered(data):
        return dict(json.loads(data.split(prefix)[1].split(b");\n")[0]))

    require(
        registered(patched) == registered(add[native])
        and len(registered(patched)) == 4,
        "changed casting registry",
    )
    files[native] = patched
    files["adventure/party_expansion.mjs"] = add["adventure/party_expansion.mjs"]
    body(
        "ordinary_seat",
        sub(
            text("ordinary_seat"),
            "member.id === 'cleric'",
            "/^seat[0-3]$/.test(member.id)",
        ),
    )
    levels = {
        k: dict(
            level=3,
            profileRef=info["sourceId"],
            gaps=[dict(reason="only verified 1E actions", sourceRef=info["sourceId"])],
        )
        for k, info in reg["sheets"].items()
    }
    files["adventure/battle-levels.json"] = encode(levels)
    ctrl = text("party_battle")
    ctrl = cut(
        ctrl,
        "const chassis=new Set(",
        "const replacementRoutes",
        "const rosterIDs=JSON.parse(readFileSync(new URL('./rotation.json',import.meta.url))).sheets;\n",
    )
    ctrl = sub(
        ctrl, "chassis.has(m.pick?.split(':')[0])", "Object.hasOwn(rosterIDs,m.pick)"
    )
    ctrl = cut(
        ctrl,
        "!a.p.publication && !a.p.short",
        "'unsupported or inconsistent source party'",
        """!a.p.publication && !a.p.named &&
    rosterIDs[members[i].pick].cls===a.p.cls && level===3 &&
    (a.p.short||'')===(rosterIDs[members[i].pick].short||'') &&
    !a.p.stored && digest([a.p.flags,a.p.skillTraits,[...a.p.gear]])===digest(rosterIDs[members[i].pick].features)),
    """,
    )
    ctrl = sub(
        ctrl,
        "if(m.identity==='Wizard')bindDefense(m,members[i].inventory,clock);",
        """{
      const k=rosterIDs[members[i].pick];
      if(k.cls==='Wizard')bindDefense(m,members[i].inventory,clock);
      else m.actor.p.ac=k.ac;
    }""",
    )
    body("party_battle", ctrl)
    world = model["adventure/mountain.mjs"].decode()
    world = cut(
        world,
        "export const ids=",
        "export const limits=",
        (HERE / "muster.inc").read_text() + "\n",
    )
    world = sub(
        world, "openMountain({policy=", "openMountain({picks,ruler='square',policy="
    )
    world = cut(
        world,
        "  const stock=",
        "  const pending=",
        """  const orders=Object.fromEntries(ids.map(id=>[id,{goal:null,pace,main:'auto'}]));
  const {gear,members,burden}=membersFor(picks,entities,hands,loose,()=>s,()=>npc);
  gear.ruler=ruler; const at=id=>s?.position(id).at??'outside';
""",
    )
    world = cut(world, "    {...meta,id:'mountain-light'", "  const edges=", "  ];\n")
    world = sub(
        world,
        "road=bindTrail({party,day,session,ids,edition,entities,trail,npc,seed,gear,hands});",
        "road={zones:[],edges:[],adapters:[],started:()=>false};",
    )
    world = cut(
        world,
        "  function startLight()",
        "  function enter()",
        """  function startLight(){return false}
  function prepare(){return false}
""",
    )
    world = cut(
        world,
        "score:null,ammunitionStorage:",
        "coverage:{complete:",
        "score:null,burden:burden(),",
    )
    world = cut(world, "burden:()=>ids.map(", "player:Object.freeze", "burden,")
    world = sub(world, "registry:npc,stock,hands", "registry:npc,gear,hands")
    body("mountain", world)
    body(
        "mountain_return",
        sub(
            text("mountain_return"),
            "binding.qualified[binding.picks[i]].strength",
            "gear.kits[i].strength",
        ),
    )
    # No origin grant is presumed. The stock fighter and artificer previously
    # inherited Alert from an older class convention.
    combat = files[R + "combat.mjs"].decode()
    combat = sub(
        combat,
        "const alert=['Fighter','Artificer'].includes(p.cls)?p.pb:0;",
        "const alert=0;",
    )
    combat = sub(
        combat,
        "p.short==='Assassin'||parity.other.initiativeEdge",
        "p.short==='Assassin'||p.short==='Champion'||parity.other.initiativeEdge",
    )
    files[R + "combat.mjs"] = combat.encode()
    # Work in one projection of the published doorway at a time.
    from gate_turns import adapt

    adapt(text, body)
    from door_fast import speed

    speed(text, body)
    result = seal(out, files)
    (out / "address").write_text(result.name)
    print(result.name, flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:4]))
