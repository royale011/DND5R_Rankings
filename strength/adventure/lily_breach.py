"""Covered T13 only. Treasury, pre-entry choices and clocks persist across the door."""

import json
from pathlib import Path

from strength.adventure import burden_sheets as equipment
from strength.adventure import lily_rights, lily_roles
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_forecast as sim
else:
    import lily_forecast as sim

HERE = Path(__file__).parent
STYLES = {
    "ref": ("Ref", "warlock", "none"),
    "plain": (sim.WITCH, "warlock", "none"),
    "guard": (sim.WITCH, "warlock", "guard"),
    "middle": (sim.WITCH, "warlock", "middle"),
    "hunt": (sim.WITCH, "warlock", "hunt"),
    "diviner": (sim.DIVINER, "wizard", "guard"),
    "divinerOff": (sim.DIVINER, "wizard", "none"),
}
PLANS = ("checks", "alone", "pair", "switch", "trained", "narrow", "wood")
GEAR = {
    "Artificer": "Dagger",
    "Warlock": "Dagger",
    "Bard": "Dagger",
    "Sorcerer": "Dagger",
    "Wizard": "Dagger",
    "Barbarian": "Greataxe",
    "Fighter": "Scimitar",
    "Ranger": "Scimitar",
    "Paladin": "Longsword",
    "Rogue": "Shortsword",
    "Druid": "Quarterstaff",
    "Cleric": "Mace",
    "Monk": "Spear",
    "Ref": "Spear",
}
TWICE = {"Barbarian": 34, "Fighter": 30, "Monk": 49, "Paladin": 33, "Ranger": 38}


def armory():
    proof = {}

    def lookup(file, loc):
        a = read(file, loc)
        proof[file + "#" + loc] = digest(a)
        return a

    for i in (14, 19, 38, 46, 161):
        lookup("variantrules.json", f"/variantrule/{i}")
    for i in ("8/entries/2/items/1", "10/entries/3", "10/entries/4"):
        lookup(
            "adventure/adventure-cm.json",
            "/adventureData/0/data/7/entries/5/entries/" + i,
        )
    arms = {}
    for cls, name in GEAR.items():
        kit = equipment.kit(cls, 5)
        require(
            any(n == name and qty > 0 for n, qty, w in kit["items"])
            and kit["load100"] <= kit["normal100"],
            "missing arm",
        )
        item = equipment.item(name)
        weapon = lookup(*item["ref"].removeprefix("5etools-src/data/").split("#"))
        require(
            weapon["name"] == name
            and weapon["source"] == "XPHB"
            and weapon["dmgType"] in ("P", "S", "B"),
            "equipment",
        )
        if cls != "Ref":
            f = "class/class-" + cls.lower() + ".json"
            c = lookup(f, "/class/1")
            trained = c["startingProficiencies"]["weapons"]
            require(
                c["name"] == cls
                and (
                    weapon["weaponCategory"] in trained
                    or (
                        cls == "Rogue"
                        and "F|XPHB" in weapon["property"]
                        and "Finesse" in str(trained)
                    )
                ),
                "training",
            )
            if cls in TWICE:
                ea = lookup(f, "/classFeature/" + str(TWICE[cls]))
                require(
                    ea["name"] == "Extra Attack"
                    and ea["level"] == 5
                    and ea["source"] == "XPHB",
                    "attacks",
                )
            if cls == "Monk":
                t = lookup(f, "/classFeature/36")
                require(
                    t["name"] == "Martial Arts"
                    and not kit["shield"]
                    and not kit["armor"],
                    "monk",
                )
        versatile = not kit["shield"] and "dmg2" in weapon
        roll = weapon["dmg2" if versatile else "dmg1"]
        require(roll.startswith("1d"), "weapon dice")
        arms[cls] = {
            "name": name,
            "type": weapon["dmgType"],
            "sides": int(roll[2:]),
            "count": 1 + int(cls in TWICE),
            "ability": int(cls == "Monk" or "F|XPHB" in weapon.get("property", [])),
            "kit": digest(kit),
        }
    return arms, proof


def prepare(out):
    game, driver = sim.prepare(out)
    patch = lily_rights.prior.sim.race.sim.patch
    for p in ["lily_morning.mjs", "lily_breach.mjs", "refresh_window.mjs"]:
        (game.parent / p).write_bytes((HERE / p).read_bytes())
    patch(
        game,
        [
            (
                "import {incoming,focus}",
                """import {reserve} from './lily_morning.mjs';
import {prepareDoor,attackDoor,morning} from './lily_breach.mjs';
import {RefreshWindow} from './refresh_window.mjs';
import {incoming,focus}""",
            ),
            (
                "  if (!terms(c,out,conditions))",
                """  if(c.forecast.delay==='middle'){
    const slot=new RefreshWindow(false);
    const paid=morning(c,slot,{ordinary:false,agreed:true,
       shelter:'T9:extra-safe-hour-control',safeUntil:c.now+3600,
       departure:'no-expiry-before-next-service-control',finishBy:null,left:0});
    assert.ok(paid.completed || paid.reason==='keep');
    out.waits=Number(paid.completed);
  }else if(c.forecast.delay==='hunt')assert.ok(reserve(c,out,'hunt'));
  if (!terms(c,out,conditions))""",
            ),
            (
                "  out.door = 1;",
                """  out.breach=prepareDoor(c.forecast.plan,c.actors,c.forecast.arms,!!out.diversion && !out.solo);
  out.door = 1;""",
            ),
            (
                "    const roll = Math.max(c.roll('T13'",
                """    const hit=attackDoor(c,out.breach,out.tries,seed);
    if(hit!==null){opened=hit;continue;}
    const roll = Math.max(c.roll('T13'""",
            ),
        ],
    )
    d = out / "wood.mjs"
    d.write_text(
        (sim.HERE / "lily_forecast.mjs")
        .read_text()
        .replace("from './lily_", "from '" + sim.HERE.as_uri() + "/lily_")
    )
    patch(
        d,
        [
            (
                "const profiles = ['none', ...JSON.parse(list)]",
                """const {arms, style, power, choices} = JSON.parse(list);
  const profiles=choices""",
            ),
            (
                "  n: 0,",
                """  swapped:0, waited:0, diversion:0,quiet:0,reached:0,broke:0,hacking:0,cost:0,damaged:0,ownSwings:0,blows:0,hits:0,critical:0,substituted:0,brokenFreed:0,brokenShare:0,n:0,""",
            ),
            (
                "forecast = new Foresight(seed, holder, arm);",
                """forecast = new Foresight(seed, holder, power==='none'?'none':'guard');
              forecast.delay=['middle','hunt'].includes(power)?power:null;
              forecast.plan=arm;forecast.arms=arms;""",
            ),
            (
                "              result = {",
                """              const d=ep.intro.breach;
              const fought=Number(!!d?.rounds), breached=Number(d?.hp===0);
              if(fought)assert.ok(ep.intro.diversion && !ep.intro.solo && d.rounds<=ep.tries && breached===ep.entered);
              result = {
                swapped:Number(fought && d.start>1), waited:ep.intro.waits??0,diversion:ep.intro.diversion,quiet:ep.intro.solo,
                reached:ep.door, broke:breached, hacking:fought,cost:ep.tries*6,damaged:(d?18-d.hp:0),ownSwings:d?.own??0,
                blows:d?.blows??0,hits:d?.hits??0,critical:d?.critical??0,substituted:d?.substituted??0,
                brokenFreed:breached*(trail?.freed??0),brokenShare:breached*(trail?.equal??0),""",
            ),
            (
                "...forecast.stats,",
                """...forecast.stats,
                // The original recorder groups unknown tags with conversation.
                // Classify once on the new record, including when a one-round
                // success is reused by the three-round condition.
                conversation:forecast.stats.conversation-(d?.substituted??0),""",
            ),
            (
                "if (arm === 'none') no[k] = result;",
                """assert.ok(result.conversation>=0);
            if (arm === 'checks') no[k] = result;""",
            ),
            (
                "out.push({ i, wave, mode, holder, totals });",
                "out.push({ i, wave, mode, holder:style, totals });",
            ),
        ],
    )
    return game, driver, d


def run(people, volume, doses, out, n, reps=16):
    require(
        type(n) is int
        and 1 <= n <= 16
        and reps in (1, 16)
        and not out.exists()
        and not any(
            t.resolve().is_relative_to(sim.ROOT.resolve())
            for t in (people, volume, doses, out)
        ),
        "new external workspace only",
    )
    manifest, _ = lily_rights.grants(people, volume)
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads(
            (
                lily_roles.sim.race.sim.contact.previous.old.PUBLIC / "evidence.json"
            ).read_bytes()
        )["assignments"],
        "spell choices",
    )
    arms, _ = armory()
    game, driver, d = prepare(out)
    (out / "grants").write_bytes(encode(manifest))
    members = lily_roles.identities()[0]
    jobs = []
    for mode in lily_roles.policy.MODES:
        for style, (key, holder, power) in STYLES.items():
            i = next(k for k, t in enumerate(members) if t["identity"] == key)
            tag = mode + "-" + style
            config = json.dumps(
                {"arms": arms, "style": style, "power": power, "choices": PLANS},
                separators=(",", ":"),
            )
            jobs.append(
                Job(
                    tag,
                    [
                        "node",
                        str(d),
                        str(volume),
                        str(people / "party.json"),
                        str(game),
                        str(driver),
                        str(contract),
                        str(i),
                        mode,
                        holder,
                        config,
                        str(reps),
                        str(out / (tag + ".part")),
                    ],
                    timeout=1100,
                )
            )
    for t in run_jobs(jobs, n):
        require(
            t.exitcode == 0 and not t.error and not t.timed_out,
            t.key + " " + t.stderr.decode()[-640:],
        )
