"""Bind one real 1A opening. Keep the printed starting kits and prior cantrip choices."""

import json
import os
from pathlib import Path

from strength.adventure import burden_sheets as gear
from strength.adventure import fungi_edition, mission_registry, monster_editions
from strength.adventure import party_edition as native
from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.validation import digest, encode
from strength.function.core import packed

p = Path(os.environ["LC"])
base = Path(os.environ["MTH"])
require(
    base.name == "929139e5fe358cc4737a7a6592eda7f9fc6a10bc4a9c02eea9b35b7d9a8aba6b",
    "recheck pack",
)
orig = opened(base)
src = json.loads((p / "bound.json").read_bytes())[0]
prior = opened(p / "bound" / src["version"])
roster = json.loads(prior["packet.json"])
target = mission_registry.current(1, "1A")
require(dict(target.parts) == dict(cargo=0.75, guide=0.25), "cargo")
opts = {
    **fungi_edition.CHOICES,
    "Sorcerer": ("Light", "Prestidigitation", "Shocking Grasp", "Sorcerous Burst"),
    "Bard": ("Dancing Lights", "Vicious Mockery"),
    "Artificer": ("Acid Splash", "Guidance"),
    "Druid": ("Guidance", "Produce Flame"),
}
m = roster["selections"]
choices = {
    pick: [s + "|XPHB" for s in opts[v["identity"]]]
    for pick, v in m.items()
    if v["identity"] in opts
}
print("choose", len(choices), flush=True)
stage = p / "level-one"
stage.mkdir(exist_ok=True)
path = (
    stage
    / "initial"
    / "3cc2329fce4ceebc887b19654ff82ef3771e986a86854c7ffab20a46356349eb"
)
if not path.exists():
    path = native.build(stage / "initial", list(m), cantrip_choices=choices)
require(
    path.name == "3cc2329fce4ceebc887b19654ff82ef3771e986a86854c7ffab20a46356349eb",
    "new class choices",
)
files = opened(path)
d = json.loads(files["packet.json"])
require(
    d["world"] == roster["world"] and set(m) == set(d["selections"]), "unreviewed realm"
)
for k, v in d["selections"].items():
    raw = dict(v["profile"])
    require(
        v["familyWeight"] == m[k]["familyWeight"] and v["identity"] == m[k]["identity"],
        "role weight",
    )
    if k in choices:
        require(
            v["sourcePacket"]["parent"]["sourceId"] == m[k]["sourceId"], "lost profile"
        )
        can = v["access"]["classCantrips"]
        require(
            set(can) == set(opts[v["identity"]])
            and set(raw["known"]) == set(m[k]["profile"]["known"]) | set(can),
            "failed cantrip",
        )
        raw["known"] = m[k]["profile"]["known"]
    require(raw == m[k]["profile"], "stat change " + k)
files["adventure/ordinary_seat.mjs"] = prior["adventure/ordinary_seat.mjs"]
files["adventure/party_source.mjs"] = prior["adventure/party_source.mjs"]
d["control"] = roster["control"]
for ref in [
    d["control"]["access"]["classRef"],
    *d["control"]["martial"]["ruleRefs"].values(),
]:
    d["sources"].append(ref)
d["lineage"] = [src["version"], path.name]
lineup = json.loads(prior["adventure/lineup.json"])
for rows in lineup["picks"].values():
    for row in rows:
        if row[0] in m:
            row[3] = d["selections"][row[0]]["sourceId"]
files["adventure/lineup.json"] = encode(lineup)
for nm in (
    "wagon_rules",
    "outpost_gate",
    "captive_rules",
    "ambush_policy",
    "well_floor",
    "well_dice",
    "field_picker",
    "target_draw",
):
    file = "adventure/" + nm + ".mjs"
    files[file] = orig[file]
# Hit Dice are bound in the recovery transaction, exactly once.
files["adventure/knockout_period.mjs"] = (
    Path("strength/adventure") / "knockout_period.mjs"
).read_bytes()
install(
    files,
    "adventure/martial_resources.mjs",
    [
        (
            "    epoch++;\n    return {ok:true,evidence:{method:'in-place source martial recovery'",
            """    const rolls=[];
    if(!long){
      check(p.level===1&&p.hitDieCount===1&&(!actor.hd||actor.hd===1)&&[6,8,10,12].includes(p.hitDieFaces),'unbound hit die');
      if(p.cls==='Ref')check(p.hitDieFaces===8&&p.stat[2]===2,'different reference');
      while(actor.hd>0&&actor.hp>0&&actor.hp<p.hp-2){
        const face=dice.die(p.hitDieFaces);
        rolls.push(face);
        actor.hd--;
        actor.hp=Math.min(p.hp,actor.hp+Math.max(1,face+p.stat[2]));
      }
    }
    epoch++;
    return {ok:true,evidence:{method:'in-place source martial recovery'""",
        ),
        (
            "resources:recovered,hitDiceSpent:0",
            "resources:recovered,hitDiceSpent:rolls.length,rolls",
        ),
    ],
)
# A spellbook is required to exercise Arcane Recovery. Do not claim recovery
# when custody was lost. Reserve the use for an actual later opportunity.
install(
    files,
    d["nativePath"],
    [
        (
            "if(this.p.cls==='Wizard'&&!this.used.has('recovery'))",
            "if(this.p.cls==='Wizard'&&this.roadBookPresent===true&&!this.used.has('recovery'))",
        )
    ],
)
files["packet.json"] = packed(d).encode()
kit = {
    who: gear.kit(who, 1)
    for who in ["Ref", *sorted(set(x["identity"] for x in m.values()))]
}
for k, v in {**m, "ref": d["control"]}.items():
    b = kit[v["identity"]]
    require(
        [int((x - 10) // 2) for x in b["stats"]] == v["profile"]["stat"]
        and b["load100"] <= b["normal100"],
        "changed stats or load",
    )
sources = {}
for name, card in kit.items():
    if name != "Ref":
        addr, ptr, _ = gear.catalog()[1][name]
        sources[name] = [
            addr,
            ptr,
            digest(gear.read(addr)["class"][1]["startingEquipment"]),
        ]
spells = {}
for n in (
    "Healing Word",
    "Cure Wounds",
    "Mage Armor",
    "Magic Missile",
    "Shield",
    "Armor of Agathys",
    "Bless",
    "Command",
    "Goodberry",
    "Sacred Flame",
    "Ray of Frost",
    "Eldritch Blast",
    "Acid Splash",
    "Vicious Mockery",
    "Produce Flame",
    "Sorcerous Burst",
    "Shocking Grasp",
):
    [x] = [e for e in d["index"]["spells"] if e["ref"]["name"] == n]
    raw = native.read_ref(x["ref"])
    spells[n] = dict(
        level=raw["level"],
        components=raw["components"],
        time=raw["time"],
        entry=digest(raw),
        rule=x["ref"]["sourceId"],
    )
foes = {}
for label in ("Goblin", "Goblin Boss", "Wolf", "Bugbear"):
    foes[label] = {}
    for edition in ("MM", "XMM"):
        r = monster_editions.ordinary(label, edition, source="MM", variant=False)
        foes[label][edition] = dict(
            source=digest(r),
            name=r["name"],
            hp=r["hp"]["average"],
            ac=r["ac"][0],
            speed=r["speed"]["walk"],
            dex=r["dex"],
            wis=r["wis"],
            con=r["con"],
            attacks=[x["name"] for x in r["action"]],
        )
w = read(
    "adventure/adventure-pabtso.json", "/adventureData/0/data/1/entries/6/entries/4"
)
require(
    w["name"] == "Goblin Ambush"
    and "Four {@creature Goblin" in w["entries"][6]
    and "one goblin remains alive" in w["entries"][7],
    "reassess original",
)
amulet = gear.item("Amulet")
symbol = read("items.json", "/item/76")
require(
    symbol["name"] == "Amulet"
    and symbol["group"] == ["Holy Symbol"]
    and symbol["scfType"] == "holy"
    and symbol["source"] == "XPHB"
    and symbol["value"]
    == amulet["cp"]
    == spells["Bless"]["components"]["m"]["cost"]
    == 500
    and "worn or held" in symbol["entries"][0],
    "changed holy symbol",
)
files["adventure/supplies.json"] = encode(
    dict(
        kits=kit,
        symbol=amulet,
        spells=spells,
        issued=sources,
        enemies=foes,
        adventure=digest(w),
        goal=target.signature,
        reference=base.name,
    )
)
final = seal(stage, files)
(stage / "address").write_text(final.name)
print(final.name, foes["Goblin"])
