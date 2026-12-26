"""Three edition-bound partial probes. No unobserved initiative, unseen damage or bonus from a name."""

from collections import Counter, defaultdict
from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import ability_window as prior
from strength.adventure.chain_catalog import require

SHEETS = {
    "guardian": (
        "Barbarian/Path of the Spiritual Guardian/WoW",
        "Spiritual Guardian",
        ("shield", "wait", "distract", "defend"),
    ),
    "swash": ("Rogue/Swashbuckler/WoW", "Swashbuckler", ("duel", "footwork", "both")),
    "brew": ("Monk/Warrior of Mystic Brews/WoW", "Mystic Brews", ("stand",)),
}
CUES = (
    "met",
    "ready",
    "onPatrol",
    "paid",
    "removed",
    "marked",
    "disadvantage",
    "duel",
    "opportunity",
    "stand",
    "feet",
)


def legal(tag, p):
    k, label, _ = SHEETS[tag]
    require(
        p.school == label and p.training == ((k.split("/")[0], 13),),
        "wrong class or source",
    )
    if tag == "swash":
        require(
            p.stats[5] == 0
            and p.close.name == "Shortsword"
            and p.far.name == "Shortbow",
            "recheck initiative and finesse",
        )


class Features:
    def handles(self):
        if not hasattr(self, "_counts"):
            self._counts = Counter()
            self.witness[getattr(self, "feature_area", None) or self.site].append(
                self._counts
            )
            self.spectres = set()
            self.passed = set()
            self.duel = False
        return self._counts

    def rolls(self):
        legal(self.code, self.party[self.seat].card)
        self.handles()
        return super().rolls()

    def turn_start(self, p):
        self.handles()
        own = p.i == self.seat
        if own:
            self.spectres.clear()
            self.passed.clear()
        prone = p.life.prone
        super().turn_start(p)
        if (
            own
            and self.rule_name == "stand"
            and prone
            and not p.life.prone
            and p.awake
            and p.can_move
        ):
            # Reprice only an actual stand already paid out of this turn.
            amount = p.pace // 2
            if amount > 5:
                p.move += amount - 5
                require(0 <= p.move <= p.pace, "free speed")
                self._counts.update(stand=1, feet=amount - 5)

    def advantage(self, key, good=False, bad=False, faces=20):
        self.handles()
        if self.frame and self.save_actor is None and key == self.frame[2] + "/hit":
            p, q, _, tool, _ = self.frame
            if p.i == self.seat and self.code == "swash" and tool:
                if self.owner == p.i and tool.limit == 5:
                    self.passed.add(q.i)
                self.duel = (
                    not (bad and not good)
                    and self.dist(p, q) <= 5
                    and not any(
                        v is not p and v is not q and self.dist(v, p) <= 5
                        for v in self.present()
                    )
                )
            if (
                self.rule_name in ("defend", "distract")
                and p.i in self.spectres
                and q.i != self.seat
                and not bad
            ):
                self._counts["disadvantage"] += 1
                bad = True
        return super().advantage(key, good, bad, faces)

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        base = super().on_hit(p, q, key, tool, double, dmg, rider)
        if p.i != self.seat or not tool or q.card:
            return base
        if self.rule_name in ("distract", "defend") and p.rage:
            self.spectres.add(q.i)
            self._counts["marked"] += 1
        if self.rule_name in ("duel", "both") and not p.sneak and self.duel:
            require(
                tool.name in ("Shortsword", "Shortbow") and self.dist(p, q) <= 5,
                "illegal Sneak Attack",
            )
            p.sneak = True
            self._counts["duel"] += 1
            return base + self.total(key + "/sneak", 14 if double else 7, 6)
        return base

    def opportunity(self, p, q):
        self.handles()
        if (
            self.rule_name in ("footwork", "both")
            and q.i == self.seat == self.owner
            and p.i in self.passed
        ):
            self._counts["opportunity"] += 1
            return None
        return super().opportunity(p, q)

    def damage(self, p, amount, source, kind, **kw):
        stats = self.handles()
        hero = self.party[self.seat]
        # Trigger on another seen ally's damage, including the actual patrol.
        # Do not claim an ambiguous resistance ordering on another raging ally.
        if (
            self.code == "guardian"
            and amount > 0
            and hero.awake
            and hero.rage
            and p is not hero
            and p.hp
            and any(p is q for q in self.party)
            and not p.rage
            and self.sight(hero, p, 30)
        ):
            stats["met"] += 1
            if hero.react:
                stats["ready"] += 1
                if (
                    self.rule_name in ("shield", "defend")
                    or self.rule_name == "wait"
                    and p.hp * 2 <= p.life.maximum
                ):
                    hero.react = False
                    amount_before = amount
                    amount = max(
                        0, amount - self.total(source + f"/spirit/{p.i}", 3, 6)
                    )
                    stats.update(
                        paid=1,
                        removed=amount_before - amount,
                        onPatrol=int(
                            4 <= p.i < 7
                            and getattr(self, "feature_area", None) == "trail"
                        ),
                    )
        return super().damage(p, amount, source, kind, **kw)


@contextmanager
def apply(tag, seat, option):
    require(option in ("off", *SHEETS[tag][2]), "unknown feature")
    log = defaultdict(list)

    class Rule(Features):
        pass

    Rule.code = tag
    Rule.seat = seat
    Rule.rule_name = option
    Rule.witness = log

    class Trail(Rule, prior.mission.play.talk.Mind):
        feature_area = "trail"

    class Station(Rule, prior.mission.FIRST.Delivery):
        feature_area = "station"

    class Room(Rule, prior.battle.Clash):
        pass

    original = prior.giant.base.end.full.finish

    class Departure(prior.giant.FinalRoom):
        def move(self, p):
            if (
                p.i != seat
                or option != "stand"
                or not p.life.prone
                or not p.awake
                or p.path
                or p.floating
                or p.flying
            ):
                return super().move(p)
            # Only the initial upper-floor stand. Its first step is level,
            # not doubled for climbing or rubble. Debit five feet once.
            old = self.shaft
            path = old[p.i]
            require(
                path["steps"][0] == "floor" and p.speed >= 5 and not p.flying,
                "unknown surface or speed",
            )
            original_pos = p.path
            costs = list(path["costs"])
            costs[0] += 5
            self.shaft = list(old)
            self.shaft[p.i] = {**path, "costs": costs}
            p.life.prone = False
            self.rise.update(stand=1, feet=p.speed // 2 - 5)
            try:
                result = super().move(p)
                self.rise["advanced"] += int(p.path > original_pos)
                return result
            finally:
                self.shaft = old

    def note(g):
        g.rise = Counter()
        z = original(g)
        if tag == "brew":
            log["exit-" + g.condition].append(g.rise)
        return z

    with (
        patch.object(prior.mission.play.talk, "Mind", Trail),
        patch.object(prior.mission.FIRST, "Delivery", Station),
        patch.object(prior.battle, "Clash", Room),
        patch.object(prior.giant, "FinalRoom", Departure),
        patch.object(prior.giant.base.end.full, "finish", note),
    ):
        yield log
