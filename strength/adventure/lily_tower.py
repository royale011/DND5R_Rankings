"""Generate a new, opt-in tower engagement beside the frozen general combat projection."""

import sys
from pathlib import Path

from strength.adventure import burden_sheets, live_pilot, social_roster
from strength.adventure import lily_people as ly
from strength.adventure import lily_report as visit
from strength.adventure import opening_index as idx
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.function.cold_context import Cold
from strength.function.source_world import definition

HERE = Path(__file__).parent
PINS = {
    "items.json#/item/2383": "d2899167ad593ea40eeb8ce64ae7c8f1ffe08e681ec7e3d8cd8076415b96cfc5",
    "book/book-xphb.json#/bookData/0/data/6/entries/5/entries/3/entries/0": "325914c836f77e5074d40c311fb3cc1ee7c7ed002f0120a554c932239a86d105",
    "book/book-xphb.json#/bookData/0/data/1/entries/16/entries/7/entries/2": "7c64139d3570132a662ee276c4e37fb102def62e4d76b4f02130985475fbf164",
    "variantrules.json#/variantrule/117": "9d79cd468d7eb8a69cf04450e4948e0211f73c473f53b3c51115076780f085e4",
    "variantrules.json#/variantrule/225": "ac5cc098dd8bea2f5acd3edc550e29843fe7586ceeac0ffe19d7dd3a88ddf01a",
    "class/class-monk.json#/classFeature/35": "c97a9adf82218d9f04fcd11e64c34c8fd3eff0d256662ace29ea5210a504470f",
    "class/class-monk.json#/classFeature/36": "d77db3a327ef147dbdf5f78575e161d941b24291efed8330c19848378dfa5d6f",
    "conditionsdiseases.json#/condition/11": "6beebaff0701336bdd4ffdd4c9c4e0ab6f90218eb294df1f032d62559236fed5",
    "variantrules.json#/variantrule/51": "96ad215af82efc0897e5126ee5fa0929955979e5156a266ade6438ccbb76cc55",
    "variantrules.json#/variantrule/136": "917d1c13f073dd635232eb7edcdf73f92366aec5c9470e3e0c520aaa9424e5d5",
    "variantrules.json#/variantrule/212": "433fa3fb39f64bb92809432af8e9da4d123a956143e7732d57600667022b42a9",
    "book/book-xphb.json#/bookData/0/data/1/entries/16/entries/2/entries/2": "588c2015e1bf5c5d8382020fbfe2b1c4c979931807f26e56e7c9175acc0b11e6",
    "book/book-xphb.json#/bookData/0/data/1/entries/17/entries/9": "cb728a1d79a4f986d12c2954d16ded420c421f558e6f3056a1b2257d0d210dcf",
    "bestiary/bestiary-cm.json#/monster/14": "c2d164f6aefa7bb06094e72ce25bd992bc80a4db0547dc8718ccc17a3618ff88",
    "bestiary/fluff-bestiary-mm.json#/monsterFluff/212/entries/0/entries/1/entries/0/entries/6/entries/3": "c3e93b22ec6d6e83170349b929c8f074f6f272fd075db0ac0198e7f3f34699e1",
    "adventure/adventure-cm.json#/adventureData/0/data/7/entries/5/entries/9/entries/5": "5a00f23360e27a7f0064f10575be563ea69a1fb655915e3bb2355c3af6a33ba1",
    "bestiary/bestiary-mm.json#/monster/268": "39679bad366ba5698c892009671c9f711c54e72a70609cb424d0b2298b9f88aa",
    "items.json#/item/1676": "4a1ac1f8a53fd6b602c1fb0d8b503df9f6d3559093d49eaaf94fe1bddd1488d9",
}
FIVE = (
    *ly.CLASSES,
    "Ref",
    "Warlock/Celestial Patron/XPHB",
    "Monk/Warrior of Mercy/XPHB",
    "Cleric/Life Domain/XPHB",
    "Fighter/Champion/XPHB",
    "Barbarian/Path of the Berserker/XPHB",
)
BASE_COMBAT = "9e1bb333d83d59de6207910eb54ac0dc5d13331aab4bd16ba22f667d407178ab"


def tools():
    # Re-expose the Sleight column on the same cards. A training list of
    # skills cannot certify tool proficiency, possession or acquisition.
    selected = [(name, "base", 5) for name in ("Rogue", "Artificer")]
    result = {}
    for c in social_roster.export(selected):
        cls = c["key"]
        sheet = read("class/class-" + cls.lower() + ".json", "/class/1")
        item = "{@item Thieves' Tools|XPHB}"
        require(item in sheet["startingProficiencies"]["tools"], "no grant")
        entry = burden_sheets.kit(cls, 5)
        require(
            any(n == "Thieves' Tools" and qty > 0 for n, qty, _ in entry["items"]),
            "missing kit",
        )
        require(
            "Sleight" in c["trained"]
            and "Tools" not in c["trained"]
            and c["scores"][13] == c["scores"][2],
            "check training",
        )
        check = {
            "trained": True,
            "held": True,
            "sleight": True,
            "modifier": c["scores"][2],
        }
        require(
            result.setdefault(cls, check) == check, "different opener in another family"
        )
    require(
        {k: v["modifier"] for k, v in result.items()} == {"Artificer": 5, "Rogue": 7},
        "check fifth-level modifier",
    )
    return result


def verify():
    for k, h in PINS.items():
        require(digest(read(*k.split("#"))) == h, "recheck " + k)
    return {"sources": ly.verify(), "links": digest(PINS), "version": BASE_COMBAT}


ENGINES = {
    "standard": BASE_COMBAT,
    "named": "9fa34c5547f366c596e14e6b8b1895b605943b5291534f32f5b3945d01198351",
    "named-steel": "c6956fef0a71f11dad78d5ceaecc96ccb8ef12ec28f77e869017bc7d69d1110f",
    "warlord316": "0c44ac2b54768b4f529ed355c6863060363eb813a95a66cf8fcc51025ebdc586",
}


def change(original, edition="standard"):
    require(
        edition in ENGINES and sha(original) == ENGINES[edition],
        "inspect current native cold combat",
    )
    code = original.decode()

    def edit(pattern, new):
        nonlocal code
        require(code.count(pattern) == 1, "unexpected native engine: " + pattern)
        code = code.replace(pattern, new)

    # Only this local build calls these hooks. Order is drawn once per
    # monster type. The kitchen guardian and sentry retain their own turns.
    edit(
        "const face=dice.die(20);const init=e.m.initEdge",
        "const face=o.tower.order(e);const init=e.m.initEdge",
    )
    edit(
        "let i=living[Math.floor(d.uniform()*living.length)];",
        "let i=opt.tower.target(day,e,living);",
    )
    edit(
        "if(living.includes(1)&&d.uniform()<.38)i=1;",
        "if(!living.includes(i))throw Error('ineligible target');",
    )
    edit("const m=e.m,d=day.r;", "const m=e.m,d=opt.tower.attack(e,round);")
    guard = "&&!e.steelDefeated" if edition == "named-steel" else ""
    edit(
        "for(let j=0;j<m.swings&&a.hp>0" + guard + ";j++){",
        "for(let j=0;j<m.swings&&a.hp>0" + guard + ";j++){d.swing(j);",
    )
    edit(
        "m.printedType||(m.name==='Lichen Lich'?",
        "m.name==='Gargoyle'?(m.swings===2&&j===0?'piercing':'slashing'):m.printedType||(m.name==='Lichen Lich'?",
    )
    # Only export the combat roll that the engine already made. No look-ahead,
    # queries into the other team's checks or priority against a fixed seat.
    edit(
        "order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);",
        "order.sort((a,b)=>b[1]-a[1]||a[0]-b[0]);o.tower.round(order);",
    )
    return code.encode()


def generate(root, roster):
    require(
        not root.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, roster)),
        "external work only",
    )
    require(
        visit.exact.run() == sha((roster / "party.json").read_bytes()), "wrong opening"
    )
    evidence = verify()
    root.mkdir()
    live_pilot.materialize(Cold(root / "cold"), root)
    trial = root / "runtime/standard/tier-adventure-days/trial"
    combat = trial / "combat.mjs"
    combat.write_bytes(change(combat.read_bytes()))
    live_pilot.refresh_runtime_manifests(root / "runtime")
    actors = {}
    with idx.full_vocabulary():
        for name in FIVE:
            for w, c in idx.options(name, 5, 0, 0):
                require(len(c) == 1, "ambiguous source")
                actors[digest(c[0])] = c[0]
        world = definition(0)
    g = world["monsters"]["Gargoyle"]
    require(
        (g["source"], g["hp"], g["ac"], g["hit"], g["swings"], g["dice"])
        == ("MM", 52, 15, 4, 1, [(1, 6, 2)]),
        "revisit printed comparison",
    )
    require(len(actors) == 48, "wrong actor roster")
    body = encode({"actors": actors, "world": world, "names": FIVE, "tools": tools()})
    (root / "field.json").write_bytes(body)
    evidence.update(
        native=digest(live_pilot.tree(root / "runtime")),
        field=sha(body),
        rankEligible=False,
    )
    (root / "native.json").write_bytes(encode(evidence))
    print(evidence["native"])


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
