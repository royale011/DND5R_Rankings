"""Replay the original first approach to the Mountain Door, including the approach supplies."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import aftermath_edition as base
from . import burden_sheets as gear
from . import survival_gate as old
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .stone_days import NODE, jobs
from .validation import encode, verify_bundle

HERE = Path(__file__).parent
M = old.ROOM
R = "adventure/mountain_return.mjs"
S = "adventure/expedition_stock.json"
P = "adventure/expedition_pack.mjs"
B = "adventure/mountain-binding.json"
ARMS = ("cleric", "reference")


def provision(data, arm, catalog):
    # Original source loans remain on the characters. Other retained kit
    # travels to the forest. The previous expedition pack is not paid twice.
    manifest = {}
    roles = ["Wizard", "Cleric" if arm == "cleric" else "Ref", "Warlock", "Rogue"]
    for i, name in enumerate(roles):
        pick = data["picks"][i]
        q = data["qualified"][pick]
        b = gear.kit(name, 3, "cache")
        require(
            name == pick.split(":")[0]
            and q["strength"] == b["strength"]
            and q["shield"] == b["shield"],
            "wrong kit",
        )
        if name == "Ref":
            q["armor"] = b["armor"]
            obj = gear.item(b["armor"])
            data["gear"][b["armor"]] = {
                "cp": obj["cp"],
                "lb": obj["hundredths"] / 100,
                "ac": obj["ac"],
                "sourceRef": obj["ref"],
            }
            # Identical *contents* of the PHB Explorer's Pack. Do not
            # inherit the Cleric's Priest's Pack, her coins or training.
            explorer = catalog["classes"]["Barbarian"]["A"]
            require(
                explorer["pack"] == "Explorer's Pack"
                and b["stored"][explorer["pack"]] == 1,
                "unknown pack",
            )
            catalog["classes"]["Ref"] = {"A": dict(explorer, cash=b["openingCp"])}
        require(
            q["armor"] == b["armor"]
            or (
                name == "Cleric"
                and q["armor"] == "Breastplate"
                and b["armor"] == "Chain Shirt"
            ),
            "unexpected loan",
        )
        retained = Counter({n: t for n, t, _ in b["items"]})
        equipped = Counter(
            n for n in (b["armor"], "Shield" if b["shield"] else None) if n
        )
        if name == "Wizard":
            equipped.update(["Spellbook"])
        if name == "Rogue":
            equipped.update(["Arrows (20)", "Shortbow", "Quiver"])
        require(equipped <= retained, "unowned initial kit")
        other = retained - equipped
        # On this approach the source lends armor, ammunition and a
        # component pouch. Unused replaced gear stays behind.
        manifest[gear.ROLES[i]] = {
            "personal": dict(other),
            "additional": sum(gear.item(k)["hundredths"] * v for k, v in other.items()),
            "spent": sum(row[1] for row in b["spent"]),
        }
    plan = gear.supply.departure(
        catalog,
        terrain=["hills", "ruins"],
        classes=tuple(roles),
        spent=sum(k["spent"] for k in manifest.values()),
    )
    require(plan["provisioned"] and plan["cash"] >= 0, "unpaid approach")
    return manifest, plan


def build(root, original, arm, strict):
    child = old.child(root, original, arm)
    f = base.files(child)
    data = json.loads(f[B])
    supplies = json.loads(f[S])
    inputs, plan = provision(data, arm, supplies["catalog"])
    data.update(burden=inputs, strict=strict)
    supplies["policies"]["hills"] = plan
    f[B], f[S] = encode(data), encode(supplies)
    f["adventure/burden_move.mjs"] = (HERE / "burden_move.mjs").read_bytes()
    install(
        f,
        P,
        [
            (
                "cleric: 'Cleric'",
                "cleric: '" + ("Ref" if arm == "reference" else "Cleric") + "'",
            ),
            # An Explorer's Pack starts with two surplus days of rations
            # and a rope: redistribute, do not buy the same goods again.
            (
                "assert.ok(added >= 0);",
                "assert.ok(added>=0 || (id==='cleric' && pack===\"Explorer's Pack\" && added===-4));",
            ),
        ],
    )
    install(
        f,
        M,
        [
            (
                "const free=id=>npc?.holding(id)?0:2-hands.get(id).size-",
                "const free=id=>2-(npc?.handsUsed(id)??0)-hands.get(id).size-",
            ),
            (
                "const gear={free,weight:id=>loans.filter(q=>owner(q.id)===id).reduce((n,q)=>n+q.lb,0)+(owner('spellbook')===id?3:0),",
                """const mass100=id=>binding.burden[id].additional+loans.filter(q=>owner(q.id)===id).reduce((n,q)=>
          n+(q.id==='Arrows'?stock.arrows*5:Math.round(q.lb*100)),0)+(owner('spellbook')===id?300:0);
      const gear={free,weight:id=>mass100(id)/100,""",
            ),
            (
                "lb:loans.filter(q=>owner(q.id)===id).reduce((n,q)=>n+q.lb,0)+(held('spellbook')===id?3:0)",
                "lb:gear.weight(id)",
            ),
            (
                "{trail:road,player:",
                """{trail:road,burden:()=>ids.map(id=>[id,mass100(id),free(id),owner('Arrows')===id?stock.arrows:0]),player:""",
            ),
        ],
    )
    install(
        f,
        old.TURNS,
        [
            (
                "holding:id=>rescue.hasLoad(ids.indexOf(id)),",
                "handsUsed:id=>rescue.handsUsed(ids.indexOf(id)),holding:id=>rescue.hasLoad(ids.indexOf(id)),",
            ),
            (
                "passengers:passengers.map(j=>ids[j]),feet,cost:spent,budget",
                "passengers:passengers.map(j=>ids[j]),feet,rate,cost:spent,budget",
            ),
        ],
    )
    source = f[R].decode()
    a = source.index("  function mode(i,j)")
    b = source.index("  const sameSide=", a)
    f[R] = (
        "import {transport as load} from './burden_move.mjs';\n"
        + source[:a]
        + """
  const method=new Map();
  const cost=(i,j)=>load({strength:strength(i),speed:day.party[i].p.speed,
    hands:gear.free(ids[i]),personal:Math.round(gear.weight(ids[i])*100),
    equipment:Math.round(gear.weight(ids[j])*100),body:mass[j]*100,strict:binding.strict});
  function mode(i,j) {
    if(i===j||hasLoad(i)||hasLoad(j)||carrier(i)!==undefined||carrier(j)!==undefined||day.party[j].hp||day.party[j].dead)return null;
    const how=cost(i,j);
    return how.method==='blocked'?null:how.method;
  }
  const handsUsed=i=>hasLoad(i)?method.get(i).grip?1:2:0;
  const speed=i=>!able(day.party[i])||carrier(i)!==undefined?0:Math.min(day.party[i].p.speed,
    method.get(i)?.limited?5:Infinity);
  const moveRate=i=>1+Number(!!day.party[i].prone)+Number(!!method.get(i)?.grip);
"""
        + source[b:]
    ).encode()
    install(
        f,
        R,
        [
            ("grips.delete(i);", "grips.delete(i);method.delete(i);"),
            (
                "const from=pcPoint(j);grips.set(i,j);sync(i);",
                """const loadAt=cost(i,j);
      const from=pcPoint(j);grips.set(i,j);method.set(i,{grip:transport==='hold',
        limited:loadAt.strict&&loadAt.weight100>loadAt.normal100});sync(i);""",
            ),
            (
                "main:1,mode:transport,from,point:pcPoint(j),",
                "main:1,mode:transport,from,point:pcPoint(j),loadAt,rate:moveRate(i),",
            ),
            (
                "return {carrier,hasLoad,passengers",
                "return {handsUsed,carrier,hasLoad,passengers",
            ),
        ],
    )
    return base.seal(root, f), plan


def observer(root):
    code = old.observer(root).read_text()
    require(
        code.count("  const front = playMountain") == 1
        and code.count("    role:h.party") == 1,
        "changed gate",
    )
    code = code.replace(
        "  const front = playMountain",
        "  const beforeBurden=h.burden();\n  const front = playMountain",
    )
    code = code.replace(
        "    role:h.party",
        """    beforeBurden,afterBurden:h.burden(),
    transport:log.filter(e=>e.action==='lift'||e.action==='set-down'||(e.action==='movement'&&e.passengers.length))
      .map(e=>e.action==='movement'?[e.action,e.at,e.id,e.passengers,e.feet,e.rate,e.cost,e.budget]:
           e.action==='lift'?[e.action,e.at,e.actorId,e.id,e.loadAt,e.speed,e.rate]:[e.action,e.at,e.actorId,e.id]),
    role:h.party""",
    )
    return base.seal(root, {"observe.mjs": code.encode()}) / "observe.mjs"


def run(root, workers, n):
    require(
        0 < n <= 64 and not root.exists() and not root.is_relative_to(ROOT),
        "fresh external workspace",
    )
    root.mkdir(parents=True)
    address = old.gate.build(root / "sources")["ordinary"]
    script = observer(root)
    plan = [
        q
        for q in old.plan()
        if q["policy"] == "prior"
        and q["choice"] == "ordinary"
        and min(abs(q["seed"] - r) for r in (18492101, 19351601)) < n
    ]
    output = []
    for arm in ARMS:
        for strict in (False, True):
            folder, travel = build(root, address, arm, strict)
            rows = jobs([*NODE, str(script), str(folder)], plan, workers, 2)
            verify_bundle(folder, folder.name)
            require(
                [r["seed"] for r in rows] == [q["seed"] for q in plan], "missing gate"
            )
            output.append([arm, strict, folder.name, travel, rows])
            print(arm, strict, len(rows), flush=True)
    write(root / "gate.json", encode(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--n", type=int, default=64)
    a = p.parse_args()
    run(a.root.resolve(), a.workers, a.n)
