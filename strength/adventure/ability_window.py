"""Scoped L13 counterfactuals. Keep the card and policy, change one legal trigger at a time."""

from collections import Counter, defaultdict
from contextlib import contextmanager
from functools import lru_cache
from unittest.mock import patch

from strength.adventure import choice_battle as battle
from strength.adventure import fort_units as army
from strength.adventure import stages_patrol as mission
from strength.adventure import volunteer_exit as giant
from strength.adventure.chain_catalog import read, require

# Each tuple names the source identity, expected card school, and independent arms.
CARDS = {
    "brute": ("Fighter/Brute (UA)/UAThreeSubclasses", "Brute (UA)", ("force",)),
    "dungeon": (
        "Fighter/Dungeoneer/ValdaPlayerPack",
        "Dungeoneer",
        ("first", "hunt", "first+hunt"),
    ),
    "fist": (
        "Monk/Warrior of the Living Weapon/ExploringEberron24",
        "Living Weapon",
        ("heart",),
    ),
    "breaker": (
        "Fighter/Blade Breaker/GrimHollowPlayerPack",
        "Blade Breaker",
        ("turn",),
    ),
    "muscle": (
        "Barbarian/Path of the Muscle Wizard/ValdaPlayerPack",
        "Muscle Wizard",
        ("magic",),
    ),
    "viking": ("Fighter/Viking/NorthlandsWorldbook", "Viking", ("axe",)),
    "neko": ("Fighter/Neko Duelist/ObojimaTalesYatamon", "Neko Duelist", ("lives",)),
}
HUNT = {"aberration", "dragon", "fey", "fiend", "monstrosity", "ooze", "undead"}
WEAPONS = {"Shortsword", "Longbow"}
VIKING = {"Battleaxe", "Longsword", "Spear"}
CONDITIONS = (
    "seen",
    "met",
    "shared",
    "spent",
    "fired",
    "bonus",
    "critical",
    "otherTurn",
)


@lru_cache(None)
def creature(uid):
    if uid in battle.INDEX:
        mob = battle.monster(uid)
    else:
        book = "aud" if uid in (army.R, army.DANCER) else "xmm"
        mob = read(f"bestiary/bestiary-{book}.json", f"/monster/{army.MONSTERS[uid]}")
    value = mob["type"]
    return value if isinstance(value, str) else value["type"]


def verify_card(tag, identity, p):
    name, school, _ = CARDS[tag]
    require(
        identity == name
        and p.training == ((name.split("/")[0], 13),)
        and p.school == school,
        "wrong card or edition",
    )
    tools = {p.close.name, p.far.name}
    if tag == "fist":
        require(
            p.close.name == "Unarmed" and p.close.faces == 10, "recheck Martial Arts"
        )
    elif tag != "muscle":
        require(
            tools == WEAPONS and not tools & VIKING, "recheck proficiency and mastery"
        )
    require(not p.kit.apply().hand.nine_lives, "cannot stack a death prevention item")


def use_wind(p, amount, log, enabled, roll):
    """Called after guards and temp HP, immediately before loss of consciousness."""
    if not p.hp or amount < p.hp:
        return False
    log["seen"] += 1
    if amount - p.hp >= p.life.maximum:
        return False
    log["met"] += 1
    if not p.stock["wind"]:
        log["spent"] += 1
        return False
    if not enabled:
        return False
    p.debit("wind")
    p.life.hp = 0
    p.life.heal(roll() + p.level("Fighter"))
    log["fired"] += 1
    log["bonus"] += p.hp
    return True


@contextmanager
def wind(p, key, log, enabled, roll):
    require(not p.stock["nine"], "item needs independent order")
    harm = p.life.harm

    def apply(amount, *, critical=False):
        if not use_wind(p, amount, log, enabled, lambda: roll(key + "/nine-lives", 10)):
            return harm(amount, critical=critical)
        return None

    with patch.object(p.life, "harm", apply):
        yield


class Window:
    """A record for one actual combat, including responses on another creature's turn."""

    check_magic = False

    def rolls(self):
        verify_card(self.tag, CARDS[self.tag][0], self.party[self.seat].card)
        self.ledger()
        return super().rolls()

    def ledger(self):
        if not hasattr(self, "_exposure"):
            self._exposure = {k: Counter() for k in self.options}
            self.track[getattr(self, "region", None) or self.site].append(
                self._exposure
            )
        return self._exposure

    def edge(self, k, met, good):
        count = self.ledger()[k]
        count["seen"] += 1
        if not met:
            return good
        count["met"] += 1
        if good:
            count["shared"] += 1
        elif k in self.enabled:
            count["fired"] += 1
            return True
        return good

    def save(self, p, stat, dc, key, **kw):
        before = self.check_magic
        self.check_magic = bool(kw.get("magic"))
        try:
            return super().save(p, stat, dc, key, **kw)
        finally:
            self.check_magic = before

    def advantage(self, key, good=False, bad=False, faces=20):
        # Only d20s that were actually rolled. Automatic failures have no advantage.
        p = self.save_actor
        if (
            faces == 20
            and p is not None
            and p.i == self.seat
            and self.tag in ("breaker", "muscle")
        ):
            if self.tag == "breaker":
                good = self.edge("turn", self.owner == p.i, good or self.shouted(p))
            else:
                good = self.edge(
                    "magic", self.check_magic and p.rage, good or self.shouted(p)
                )
        elif (
            self.tag == "dungeon"
            and self.frame
            and key == self.frame[2] + "/hit"
            and self.frame[0].i == self.seat
            and p is None
        ):
            good = self.edge(
                "first",
                self.tick == self.start + 1,
                good or self.shouted(self.frame[0]),
            )
        return super().advantage(key, good, bad, faces)

    def benefit(self, k, eligible, key, double, die, once):
        count = self.ledger()[k]
        count["seen"] += 1
        if not eligible:
            return 0
        count["met"] += 1
        mark = ("entry", self.seat, k)
        if once and mark in self.once:
            count["spent"] += 1
            return 0
        if k not in self.enabled:
            return 0
        if once:
            self.once.add(mark)
        value = self.total(key + "/subclass/" + k, 2 if double else 1, die)
        count["fired"] += 1
        count["critical"] += int(double)
        count["otherTurn"] += int(self.owner != self.seat)
        count["bonus"] += value
        return value

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        base = super().on_hit(p, q, key, tool, double, dmg, rider)
        if p.i != self.seat or not tool or q.card:
            return base
        if self.tag == "brute":
            return base + self.benefit(
                "force", tool.name in WEAPONS and dmg > 0, key, double, 6, False
            )
        if self.tag == "dungeon":
            return base + self.benefit(
                "hunt",
                tool.name in WEAPONS and creature(q.i) in HUNT,
                key,
                double,
                10,
                True,
            )
        if self.tag == "fist":
            return base + self.benefit(
                "heart", tool.name == "Unarmed", key, double, 10, True
            )
        if self.tag == "viking" and self.owner == p.i:
            # Do not silently exchange the bow, or assume mastery with a new weapon.
            require(tool.name not in VIKING, "new loadout needs mastery and PB check")
            self.ledger()["axe"]["seen"] += 1
        return base

    def damage(self, p, amount, source, kind, **kw):
        if self.tag != "neko" or p.i != self.seat:
            return super().damage(p, amount, source, kind, **kw)
        with wind(
            p, source, self.ledger()["lives"], "lives" in self.enabled, self.roll
        ):
            return super().damage(p, amount, source, kind, **kw)


def consolidate(trace):
    # Reconstructing a continuation may invoke the same entry twice.
    out = {}
    for room, runs in trace.items():
        require(runs and all(t == runs[0] for t in runs), "divergent re-entry: " + room)
        out[room] = runs[0]
    return out


@contextmanager
def measure(tag, seat, arm):
    _, _, arms = CARDS[tag]
    require(arm == "off" or arm in arms, "unknown switch")
    trace = defaultdict(list)

    class Rule(Window):
        pass

    Rule.tag, Rule.seat, Rule.track = tag, seat, trace
    Rule.options = arms[-1].split("+")
    Rule.enabled = set() if arm == "off" else set(arm.split("+"))

    class Trail(Rule, mission.play.talk.Mind):
        region = "trail"

    class Station(Rule, mission.FIRST.Delivery):
        region = "station"

    class Halls(Rule, battle.Clash):
        pass

    # L28 doesn't run the same attack loop. Count its costs separately for each exit.
    original = giant.base.end.full.finish

    class Departure(giant.FinalRoom):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.last_wind = Counter()

        def wound(self, p, harm, key, kind):
            if tag != "neko" or p.i != seat:
                return super().wound(p, harm, key, kind)
            with wind(p, key, self.last_wind, "lives" in Rule.enabled, self.roll):
                return super().wound(p, harm, key, kind)

        def deadline(self):
            if tag != "neko":
                return super().deadline()
            with wind(
                self.party[seat],
                "blast",
                self.last_wind,
                "lives" in Rule.enabled,
                self.roll,
            ):
                return super().deadline()

    def finish(g):
        result = original(g)
        if tag == "neko":
            trace["exit-" + g.condition].append({"lives": g.last_wind})
        return result

    with (
        patch.object(mission.play.talk, "Mind", Trail),
        patch.object(mission.FIRST, "Delivery", Station),
        patch.object(battle, "Clash", Halls),
        patch.object(giant, "FinalRoom", Departure),
        patch.object(giant.base.end.full, "finish", finish),
    ):
        yield trace
