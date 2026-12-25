"""No armor training from the mapped domain. Controlled L13 adventure inputs only."""

import sys
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from strength.adventure import fort_attack, fort_field, relay_rescue, relay_station
from strength.adventure import stages_patrol as day
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

MAGIC = "Mage Armor"
MAPPED = ("Wizard/Theurgy/Forge Domain/XGE", "subclass", "")
ARMS = ("archived", "unarmored", "paid", "resist", "ally")
PREFERRED = ("Paladin", "Fighter", "Cleric", "Ranger", "Rogue", "Warlock", "Bard")
files = day.play.led
kits = files.kits
base = files.base


@lru_cache(None)
def sources():
    obj = "Rankings/法师/神圣奇术/README.md"
    text = (ROOT / obj).read_text()
    require(
        "你不能从你的领域获得任何武器或防具熟练" in text and "锻造" in text,
        "different mapping",
    )
    key = "class/class-cleric.json"
    rule = {n: read(key, f"/subclassFeature/{n}") for n in (127, 128, 130, 133)}
    require(
        [r["name"] for r in rule.values()]
        == [
            "Blessing of the Forge",
            "Bonus Proficiency",
            "Soul of the Forge",
            "Saint of Forge and Fire",
        ]
        and all(v["source"] == "XGE" for v in rule.values())
        and "one nonmagical object" in str(rule[127])
        and "until you die" in str(rule[127])
        and "While wearing heavy armor" in str(rule[130]),
        "mismatched forge source",
    )
    wizard = read("class/class-wizard.json", "/class/1")
    mage = read("spells/spells-xphb.json", "/spell/216")
    require(
        wizard["name"] == "Wizard"
        and wizard["source"] == "XPHB"
        and not wizard["startingProficiencies"].get("armor")
        and mage["name"] == MAGIC
        and mage["level"] == 1
        and mage["duration"][0]["duration"] == {"type": "hour", "amount": 8}
        and "13 plus its Dexterity modifier" in str(mage["entries"]),
        "armor source changed",
    )
    return {
        obj: sha((ROOT / obj).read_bytes()),
        "domain": digest(rule),
        "proficiencies": digest(wizard["startingProficiencies"]),
        "mage": digest(mage),
    }


def value(hero, mode):
    h = hero.kit.apply().hand
    require(
        mode in ARMS
        and hero.training == (("Wizard", 13),)
        and h.cls == "Wizard"
        and hero.school == "Theurgy — Forge Domain"
        and h.armor == 22
        and h.dex == hero.stats[1]
        and not h.gear
        and not h.wings
        and MAGIC in hero.spells
        and h.slots[0] > 0,
        "different profile",
    )
    if mode == "archived":
        return hero
    aid = hero.kit.origin.aid
    armor = (10 if mode == "unarmored" else 13) + h.dex
    # Body.pay debits the level-one slot during actual setup. The file is
    # not permission to retain it if that action cannot be paid.
    replacement = aid._replace(hand=aid.hand._replace(armor=armor))
    kit = hero.kit._replace(origin=hero.kit.origin._replace(aid=replacement))
    corrected = hero._replace(kit=kit)
    require(corrected.kit.apply().hand == h._replace(armor=armor), "unrelated changes")
    return corrected


@lru_cache(None)
def gear(c):
    # Only actual ordinary suits on this explicit equipment list. No robe,
    # shield alone, second magical infusion or extra weapon blessing.
    a = c.kit.apply().hand
    if a.cls not in PREFERRED or a.gear:
        return None
    # The feat can delay a Dexterity increase. Use the selected growth,
    # as in volunteer_packs.standard, not the no-feat AC for the class.
    feats = (
        [0, 4, 8, 12]
        if a.cls in ("Ranger", "Cleric", "Warlock", "Bard", "Paladin")
        else [0]
    )
    matches = [
        kits.gear.kit(a.cls, 13, feat_at=k)
        for k in feats
        if tuple((s - 10) // 2 for s in kits.gear.attributes(a.cls, 13, k)) == c.stats
    ]
    require(
        len({(x["armor"], x["baseAC"], x["shield"]) for x in matches}) == 1,
        "ambiguous suit",
    )
    bag = matches[0]
    if not bag["armor"]:
        return None
    require(
        bag["baseAC"] == a.armor
        and any(r[0] == bag["armor"] and r[1] == 1 for r in bag["items"]),
        "unknown worn armor",
    )
    return bag["armor"]


def pick(team, slot):
    can = []
    for j, p in enumerate(team):
        if j == slot:
            continue
        item = gear(p)
        if item:
            can.append((PREFERRED.index(p.kit.apply().hand.cls), j, item))
    return min(can)[1:] if can else (-1, "")


def apply_bonus(army, slot, i):
    return (
        i >= 0
        and not getattr(army, "forge_ended", False)
        and not army.party[slot].life.dead
    )


@contextmanager
def intervene(slot, prepared, who, counts, resistance):
    strike = fort_field.Field.damage
    begin = day.AIR.play
    resolve = fort_attack.Attacks.attack
    note = relay_rescue.Rescue.record_loss
    attach = relay_station.Station.attach

    def start(g):
        p = g.party[slot]
        expected = int(prepared)
        require(
            p.ac == p.card.kit.apply().hand.armor
            and p.slots0[0] - p.slots[0] == expected
            and sum(name == MAGIC and cost == 1 for name, cost in p.used) == expected,
            "unpaid defense",
        )
        require(not p.life.dead, "invalid source")
        counts.append([p.ac, expected, 0, 0, 0, 0, 0])
        return begin(g)

    def record(g):
        note(g)
        if g.party[slot].life.dead:
            g.forge_ended = True

    def assign(g, game, *args, **kw):
        attach(g, game, *args, **kw)
        g.forge_ended = (
            getattr(game, "forge_ended", False) or game.party[slot].life.dead
        )

    def mitigate(g, p, amount, source, kind, **kw):
        if (
            resistance
            and p.i == slot
            and p.card
            and p.card.school == "Theurgy — Forge Domain"
            and kind == "fire"
            and not p.life.dead
            and amount
        ):
            require(p is g.party[slot], "other wizard")
            counts[-1][5] += 1
            counts[-1][6] += amount - amount // 2
            amount //= 2
        return strike(g, p, amount, source, kind, **kw)

    def attack(g, p, q, key, *args, **kw):
        if who < 0 or q.i != who or g.party[who] is not q:
            return resolve(g, p, q, key, *args, **kw)
        eligible = apply_bonus(g, slot, who)
        if not eligible:
            g.forge_ended = True
            counts[-1][4] += 1
            return resolve(g, p, q, key, *args, **kw)
        # Add one for this worn suit only. Do not modify the base sheet,
        # the owner's AC, card resources or later duplicate copies.
        require(q.card and gear(q.card), "unverified armor")
        counts[-1][2] += 1
        q.ac += 1
        try:
            actual = resolve(g, p, q, key, *args, **kw)
            counts[-1][3] += int(bool(actual))
            return actual
        finally:
            q.ac -= 1

    with (
        patch.object(day.AIR, "play", start),
        patch.object(fort_field.Field, "damage", mitigate),
        patch.object(fort_attack.Attacks, "attack", attack),
        patch.object(relay_rescue.Rescue, "record_loss", record),
        patch.object(relay_station.Station, "attach", assign),
    ):
        yield


def setup(src):
    sources()
    jobs, opt, panels, cost = base.timing.load(
        [src / n for n in base.tr.NAMES], src / "health", "whole"
    )
    hands = dict(jobs)[MAPPED]
    require(
        len(hands) == 8 and sum(q[1] for q in hands) == 10**12,
        "different mage selections",
    )
    return (hands, opt, panels, cost)


def opening(case, config):
    seeds, opt, panels, cost = config
    seed = case[0]
    team, slot = base.groups.crew(case, opt)
    hero = base.timing.base.Stream(seed).hand(seeds, slot)
    ticket = base.timing.base.Stream(seed).number(f"opening/{slot}", 10**12)
    i = next(
        i for i in range(len(seeds)) if sum(n for _, n in seeds[: i + 1]) >= ticket
    )
    require(seeds[i][0] == hero, "different draw")
    team[slot] = value(hero, "paid")
    bags = tuple(files.crew.named.single(p.kit.apply().hand.cls, p) for p in team)
    plan = kits.provision(bags)
    require(plan.owners() is not None, "repack")
    who, item = pick(team, slot)
    rows = []
    for grid in day.MODES:
        for arm in ARMS:
            entered = arm in ("paid", "resist", "ally")
            team[slot] = value(hero, arm)
            counts = []
            args = (
                tuple(team),
                slot,
                seed,
                grid,
                MAPPED,
                cost,
                panels[grid],
                plan,
                "respond",
            )
            try:
                with intervene(
                    slot,
                    entered,
                    who if arm == "ally" else -1,
                    counts,
                    arm in ("resist", "ally"),
                ):
                    record = day.trial(args, "prior")
            except Exception as exc:
                raise ValueError((seed, grid, arm, who)) from exc
            require(
                counts and all(q[:2] == counts[0][:2] for q in counts),
                "changing defense",
            )
            rows.append([grid, arm, counts[0], record])
    return [seed, slot, i, who, item, rows]


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external output",
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2400,
        )
        for i in range(n)
    ]
    errors = []
    for job in run_jobs(jobs, n):
        if job.exitcode or job.error or job.timed_out:
            errors.append((job.key, job.stderr.decode()[-861:]))
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "dropped trials")


if __name__ == "__main__":
    src, dest = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, dest, n)
    else:
        cfg = setup(src)
        for case in day.play.model.fresh()[int(sys.argv[4]) :: n]:
            (dest / (str(case[0]) + ".json")).write_bytes(encode(opening(case, cfg)))
