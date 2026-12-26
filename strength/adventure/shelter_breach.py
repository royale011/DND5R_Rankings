"""A predeclared melee assignment, independent of the pillar's hidden hit points."""

import argparse
import json
from pathlib import Path

from . import pursuit_report as prior
from . import pursuit_support as support
from . import shelter_trials as core
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = core.LAB
GEAR = {
    "Fighter": (169, "Scimitar", 1, 6, 3, "slashing", 1),
    "Barbarian": (71, "Greataxe", 0, 12, 2, "slashing", 2),
    "Paladin": (118, "Longsword", 0, 8, 2, "slashing", 1),
    "Cleric": (124, "Mace", 0, 6, 1, "bludgeoning", 1),
    "Wizard": (49, "Dagger", 1, 4, 1, "piercing", 1),
    "Ref": (194, "Spear", 0, 8, 1, "piercing", 2),
}
SEATS = ("Fighter", "Barbarian", "Paladin", "Ref")


def gear(who, cfg):
    index, name, ability, die, count, kind, hands = GEAR[who]
    raw = core.prior.field.burden_sheets.read("items-base.json")["baseitem"][index]
    item = next(
        k
        for k in cfg["items"]
        if k.get("uid") == name + "|XPHB" and k["holder"] == "cleric"
    )
    proficient = raw["weaponCategory"] in cfg["rules"][who + "-weapons"]["row"]
    require(
        raw["name"] == name
        and raw["source"] == "XPHB"
        and raw.get("dmg2" if who == "Ref" else "dmg1") == "1d" + str(die)
        and raw["dmgType"].lower() == kind[0]
        and not item["held"]
        and proficient == (who != "Ref"),
        "weapon or training mismatch",
    )
    return {
        "cls": who,
        "item": item["id"],
        "weapon": name,
        "ability": ability,
        "die": die,
        "count": count,
        "type": kind,
        "hands": hands,
        "proficient": proficient,
        "weaponSha": digest(raw),
    }


SHOP = ("Fighter", "Ref")


def buy(cfg, who, link):
    require(who in SHOP, "unregistered customer")
    row = core.prior.field.burden_sheets.read("items-base.json")["baseitem"][157]
    require(
        row["name"] == "Rapier"
        and row["source"] == "XPHB"
        and row["weight"] == 2
        and row["value"] == 2500
        and row["dmg1"] == "1d8"
        and row["property"] == ["F|XPHB"],
        "different rapier",
    )
    stock = cfg["stock"]["cleric"]
    require(
        stock["unissuedCp"] >= 2500 and stock["level"] == 17,
        "cannot buy before departure",
    )
    old = link["weapon"]
    held = next(r for r in stock["inventory"] if r["id"] == link["item"])
    require(held["name"] == old and not held["held"], "storage mismatch")
    stock["spent"].append(["Rapier", 2500, old])
    stock["unissuedCp"] -= 2500
    stock["stored"][old] = stock["stored"].get(old, 0) + 1
    stock["load100"] += 200 - held["hundredths"]
    require(stock["load100"] <= stock["normal100"], "overloaded")
    stock["items"].remove([old, 1, held["hundredths"]])
    stock["items"].append(["Rapier", 1, 200])
    held.update(name="Rapier", hundredths=200)
    src = "5etools-src/data/items-base.json#/baseitem/157"
    item = next(k for k in cfg["items"] if k["id"] == link["item"])
    item.update(uid="Rapier|XPHB", sourceRef=src)
    link.update(
        weapon="Rapier",
        ability=1,
        die=8,
        type="piercing",
        hands=1,
        weaponSha=digest(row),
    )
    return src


def child(parent, who, shop=False):
    files = LAB.base.files(parent)
    cfg = json.loads(files["workshop.json"])
    rules = cfg["rules"]
    link = gear(who, cfg)
    rules["Pillar Gear"] = {
        "row": link,
        "ref": buy(cfg, who, link)
        if shop
        else f"5etools-src/data/items-base.json#/baseitem/{GEAR[who][0]}",
        "sha256": digest(link),
    }
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "    const study = simple(",
                (HERE / "shelter_strike.js.inc").read_text()
                + "    const study = simple(",
            ),
            (
                "adapters:[ingress,fast,study,",
                "adapters:[ingress,fast,smash,repeat,study,",
            ),
            (
                "  const stats=enemyEffects({shield,",
                "  const exposed=new Set();\n  const stats=enemyEffects({exposed,shield,",
            ),
            (
                "    support.begin(owner());",
                "    exposed.delete(owner());support.begin(owner());",
            ),
            (
                "['dagger-body','dagger-pillar',",
                "['break-pillar','repeat-pillar','dagger-body','dagger-pillar',",
            ),
        ],
    )
    install(
        files,
        "workshop_exit_policy.mjs",
        [
            (
                "function enemyEffects({shield,",
                "function enemyEffects({exposed,shield,",
            ),
            (
                "const advantage=!a.hp||prone(id)&&feet<=5;",
                "const advantage=exposed.has(id)||!a.hp||prone(id)&&feet<=5;",
            ),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    f = support.driver()
    install(
        f,
        "driver.mjs",
        [
            ("plan:{clock:q.clock,", "plan:{reckless:q.reckless,clock:q.clock,"),
            (
                "    const here = h.player.view(id).observation.visible;",
                """    const here = h.player.view(id).observation.visible;
    if(together && !leave && find('life-dodge')){
      if(id==='cleric' && here.pillars.some(p=>p.humming&&p.clear&&p.feet===5)){
        const weapon=q.item;
        if(!h.inventory.forActor(id).read().held.some(v=>v.id===weapon)){
          assert.ok(spend(find('inventory:hold',d=>d.itemId===weapon)));
        }
        assert.ok(spend(find('break-pillar')));
        spend(find('repeat-pillar'));
        h.end();return;
      }
      if(q.physical){
        assert.ok(spend(find('life-dodge')));
        h.end();return;
      }
    }""",
            ),
            ("['last-sight','north',", "['smash','last-sight','north',"),
            (
                "  observation.watch=r.watch;",
                """  observation.watch=r.watch;
  observation.pillars=r.world.pillars;""",
            ),
            ("{q,watch:b.watch,", "{q,pillars:b.pillars,watch:b.watch,"),
        ],
    )
    return f


def schedule():
    for w in core.SUBJECTS:
        for gate in ("two", "now"):
            yield w, gate, "linked", "mixed"
    for w in SEATS:
        for gate in ("two", "now"):
            yield w, gate, "linked", "physical"
        yield w, "two", "linked", "target"


def sample(who, gate, method, opt, n=core.prior.field.N):
    item = {
        "Fighter": 4,
        "Barbarian": 1,
        "Paladin": 7,
        "Cleric": 2,
        "Wizard": 1,
        "Ref": 6,
    }[who]
    return [
        {
            **q,
            "tactic": opt,
            "physical": opt == "physical",
            "item": "cleric-" + str(item),
            "focus": "second" if opt == "target" else "first",
            "reckless": True,
        }
        for q in support.sample(who, gate, method, "west", n)
    ]


def purchases():
    for w in SHOP:
        for gate in ("two", "now"):
            for op in ("mixed", "physical"):
                yield w, gate, "linked", op


def run(root, out, workers=1, pilot=False, shop=False, bow=False):
    require(not (shop and bow), "separate weapon histories")
    from . import shelter_bow as ranged

    require(
        not out.exists()
        and not root.is_relative_to(ROOT)
        and not out.is_relative_to(ROOT),
        "external only",
    )
    out.mkdir(parents=True)
    cfg = json.loads((root / "entry/complete.json").read_bytes())
    sealed = json.loads((prior.PUBLIC / "manifest.json").read_bytes())["extra"][
        "versions"
    ]
    dr = LAB.base.seal(out, driver()) / "driver.mjs"
    versions = {}
    for who in SHOP if shop or bow else core.SUBJECTS:
        base = root / "all/bases/workshop_exit" / cfg["actors"][who]
        verify_bundle(base, base.name)
        parent = support.version(base)
        require(parent.name == sealed[who], "different book")
        versions[who] = ranged.child(parent, who) if bow else child(parent, who, shop)
    records = []
    for key in purchases() if shop or bow else schedule():
        if pilot and key[1:] != ("two", "linked", "mixed"):
            continue
        qs = (ranged.sample if bow else sample)(
            *key, n=1 if pilot else core.prior.field.N
        )
        if shop:
            qs = [{**q, "shopping": "rapier"} for q in qs]
        rows = core.prior.field.execute(dr, versions[key[0]], qs, workers)
        name = "-".join(key)
        write(out / (name + ".jsonl"), LAB.stone_days.lines(rows))
        records.append([name, digest(rows)])
        print(
            name, len(rows), sum(b["pillars"][0]["hp"] == 0 for b in rows), flush=True
        )
    for f in [dr.parent, *versions.values()]:
        verify_bundle(f, f.name)
    write(
        out / "complete.json",
        encode(
            {
                "rankEligible": False,
                "pilot": pilot,
                "driver": dr.parent.name,
                "versions": {w: f.name for w, f in versions.items()},
                "records": records,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--shop", action="store_true")
    p.add_argument("--bow", action="store_true")
    opt = p.parse_args()
    run(
        opt.root.resolve(), opt.out.resolve(), opt.workers, opt.pilot, opt.shop, opt.bow
    )
