"""A source-built L13 Strength pair. Same growth, mastery, paid supplies and support on both sides."""

from collections import defaultdict
from contextlib import contextmanager
from functools import lru_cache
from unittest.mock import patch

from strength.adventure import longsword_control as blade
from strength.adventure import (
    relay_profile,
    roles_loadout,
    social_roster,
)
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

rules = blade.rules
gear = blade.gear
SPEAR = blade.Tool("Spear", 10, 5, 1, 6, 20, 60)
SWORD = blade.Tool("Longsword", 10, 5, 1, 10, 5, 5)
LOAD = {
    "Plate Armor": 1,
    "Longsword": 1,
    "Spear": 8,
    "Traveler's Clothes": 1,
    "Dungeoneer's Pack": 1,
}
SKILLS = {"Athletics", "Perception", "Nature", "Animal Handling"}
FUND = 525000
FIGHTER = "Fighter"


@lru_cache(None)
def purchase():
    f = read("class/class-fighter.json", "/class/1")
    bg = read("backgrounds.json", "/background/56")
    feats = [read("feats.json", f"/feat/{i}") for i in (294, 82, 3)]
    require(
        f["source"] == bg["source"] == "XPHB"
        and f["name"] == FIGHTER
        and bg["name"] == "Farmer"
        and bg["feats"] == [{"tough|xphb": True}]
        and all(t["source"] == "XPHB" for t in feats)
        and [x["name"] for x in feats]
        == ["Tough", "Defense", "Ability Score Improvement"]
        and "heavy" in f["startingProficiencies"]["armor"]
        and f["hd"]["faces"] == 10,
        "unverified level",
    )
    require(
        all(
            f"Ability Score Improvement|Fighter|XPHB|{n}" in f["classFeatures"]
            for n in (4, 6, 8, 12)
        )
        and {"str", "con"} <= set(bg["ability"][0]["choose"]["weighted"]["from"])
        and set(bg["skillProficiencies"][0]) == {"animal handling", "nature"}
        and {"athletics", "perception"}
        <= set(f["startingProficiencies"]["skills"][0]["choose"]["from"]),
        "ineligible choices",
    )
    cp = (
        f["startingEquipment"]["defaultData"][0]["C"][0]["value"]
        + bg["startingEquipment"][0]["B"][0]["value"]
    )
    gear_rows = {name: gear.item(name) for name in LOAD}
    cost = sum(gear_rows[name]["cp"] * q for name, q in LOAD.items())
    weight = sum(gear_rows[name]["hundredths"] * q for name, q in LOAD.items())
    spear = read("items-base.json", "/baseitem/194")
    require(
        spear["name"] == "Spear"
        and spear["mastery"] == ["Sap|XPHB"]
        and spear["dmg1"] == "1d6"
        and spear["range"] == "20/60"
        and "T|XPHB" in spear["property"]
        and spear["dmgType"] == "P"
        and gear_rows["Plate Armor"]["ac"] == 18
        and int(gear_rows["Plate Armor"]["strength"]) <= 20
        and gear.kit("Fighter", 13)["extraCp"] == FUND
        and cp == 20500
        and cp + FUND >= cost,
        "equipment cost",
    )
    return {
        "source": digest([f, bg, feats, spear, gear_rows]),
        "items": LOAD,
        "budget": cp + FUND,
        "cost": cost,
        "weight": weight,
        "bonus": 5,
        "tough": 26,
        "masteries": ["Longsword", "Spear"],
    }


def scores():
    raw = [15, 10, 15, 8, 14, 8]
    prices = (0, 1, 2, 3, 4, 5, 7, 9)
    require(sum(prices[n - 8] for n in raw) == 27, "point buy")
    for picks in ((0, 0, 2), (0, 4), (0, 0), (2, 4), (2, 4)):
        for k in picks:
            raw[k] += 1
    require(raw == [20, 10, 18, 8, 17, 8], "illegal growth")
    return tuple((n - 10) // 2 for n in raw)


def build(h, bag):
    bill = purchase()
    require(
        h.training == (("Fighter", 13),)
        and h.school in ("", "Viking")
        and h.stats == (0, 5, 4, -1, 3, -1)
        and not h.spells
        and h.attacks == 3
        and not bag.unknown,
        "unexpected variant",
    )
    stats = scores()
    checks = social_roster.actor(
        [
            stats[social_roster.ABIL.index(a)] + 5 * int(s in SKILLS)
            for s, a in social_roster.COLUMNS.items()
        ],
        SKILLS,
    )
    origin = h.kit.origin
    hand = origin.aid.hand
    require(
        hand.hp == 134
        and hand.armor == 17
        and not hand.gear
        and not hand.wings
        and not hand.slots
        and not origin.boost
        and not origin.advantage
        and hand.entry.seat.speed == 30,
        "inherited resource",
    )
    seat = hand.entry.seat._replace(strength=stats[0], dex_save=stats[1], actor=checks)
    hand = hand._replace(
        entry=hand.entry._replace(seat=seat),
        hp=hand.hp + bill["tough"],
        armor=19,
        dex=0,
    )
    origin = origin._replace(aid=origin.aid._replace(hand=hand))
    kit = h.kit._replace(origin=origin, strength_save=10)
    card = h._replace(
        kit=kit, stats=stats, saves=(10, 0, 9, -1, 3, -1), close=SWORD, far=SPEAR
    )
    return card, bag._replace(
        load=bill["weight"], price=bill["budget"] - bill["cost"], capacity=30000
    )


def jobs(cfg, case):
    deck, opt, _, cost = cfg[0]
    crew, slot, bags = blade.pilot.assign(case, opt)
    group = []
    for name in (FIGHTER, blade.VIKING):
        i = next(i for i, (k, _) in enumerate(deck) if k[0] == name)
        key, [(p, _, bag)] = deck[i]
        card, pack = build(p, bag)
        before = cost[relay_profile.key(p)]
        require(tuple(before.dice) == (10,) * 13 and not before.pact, "new Hit Dice")
        require(
            cost.setdefault(relay_profile.key(card), before) == before, "ambiguous hand"
        )
        crew[slot], bags[slot] = card, pack
        mix = blade.pilot.forge.kits.provision(tuple(bags))
        group.append((tuple(crew), slot, key, i, mix))
    a, b = group
    require(
        a[4] == b[4] and a[0][slot]._replace(school="Viking") == b[0][slot],
        "incompatible pair",
    )
    return [*group, b]


@contextmanager
def equip(slot):
    # The old ordinary build explicitly requires Archery plus a bow.
    # Reuse the original initializer's pre-style branch and set the common
    # fighter pools (no existing tactical subclass) on the paid spear card.
    original = roles_loadout.Member.__init__

    def issue(p, i, pos, card, info, form, *, common=True):
        if i != slot or card.far != SPEAR:
            return original(p, i, pos, card, info, form, common=common)
        require(not form and common and card.close == SWORD, "alternative setup")
        original(p, i, pos, card, info, form, common=False)
        p.common = True
        p.stock.update(
            superiority=0,
            psi=0,
            spirit=0,
            zeal=0,
            cry=0,
            channel=0,
            whole=0,
            dread=0,
            ammo=LOAD["Spear"],
        )
        require(
            p.ac == 19
            and p.init == 0
            and p.hp == 160
            and p.stock["wind"] == 4
            and not p.archery,
            "wrong resource",
        )

    with patch.object(roles_loadout.Member, "__init__", issue):
        yield


class Weapons(blade.Mastery):
    def rolls(self):
        super().rolls()
        self.effects["initial"] = self.party[self.slot].stock["ammo"]

    def attack(self, p, q, key, to_hit, number, die, flat, kind, **kw):
        if p.i == self.slot and kw.get("tool") == SPEAR:
            self.effects["shots"] += 1
            require(
                p.stock["ammo"] == self.effects["initial"] - self.effects["shots"],
                "unpaid spear",
            )
            kind = "piercing"
        return super().attack(p, q, key, to_hit, number, die, flat, kind, **kw)

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        base = super().on_hit(p, q, key, tool, double, dmg, rider)
        if p.i != self.slot or not tool:
            return base
        require(tool in (SWORD, SPEAR) and not q.card, "unexpected weapon")
        if tool == SPEAR:
            self.sapped.add(q.i)
            self.effects["hits"] += 1
            self.effects["thrownHits"] += 1
        if self.trained and self.owner == p.i and "viking" not in self.once:
            require(p.card.school == "Viking", "unowned increase")
            self.once.add("viking")
            self.effects["proficiency"] += 1
            self.effects["onThrow"] += int(tool == SPEAR)
            return base + 5
        return base


@contextmanager
def play(slot, active):
    log = defaultdict(list)

    class Style(Weapons):
        bonus = False

    Style.history = log
    Style.slot = slot
    Style.trained = active

    class Trail(Style, rules.mission.play.talk.Mind):
        region = "trail"

    class Fort(Style, rules.mission.FIRST.Delivery):
        region = "station"

    class Hall(Style, rules.battle.Clash):
        pass

    with (
        equip(slot),
        patch.object(rules.mission.play.talk, "Mind", Trail),
        patch.object(rules.mission.FIRST, "Delivery", Fort),
        patch.object(rules.battle, "Clash", Hall),
    ):
        yield log
