"""One conditional L5 route. Never refill the group on reaching the engine.

Before entry the second piece has already been paired with Ialos's Docent,
the veterans warned of the shutdown, and the group has finished a rest
outside. The prior wilderness fights are not charged a second time or
claimed as successes here. No rest in Landro. The group heads to the
engine rather than collecting optional treasure.
"""

from collections import Counter
from functools import lru_cache
from math import ceil

from . import choice_battle as fight
from .burden_sheets import kit
from .chain_catalog import require
from .landro_return import Opening, Stream, tie
from .timely_colossus import Gate

FOOD = 200
WATER = 500
ROPE = 500
LUGGAGE = (4 * 100, ROPE, ROPE, *(WATER for _ in range(16)), *(FOOD for _ in range(8)))


@lru_cache(4096)
def loadout(names, pooled=False):
    # Conditional funded supplies for two days, carried from the start.
    # Reserve an entire assembled Rod's weight in each possible carrier's
    # remaining capacity, not four Rods in the actual inventory.
    spare = [kit(name, 13)["normal100"] - kit(name, 13)["load100"] for name in names]
    charge = [None] * len(LUGGAGE)
    if not pooled:
        # Keep one's own food and water where physically affordable.
        for j in (*range(19, 27), *range(3, 19)):
            i = (j - 19) % 4 if j >= 19 else (j - 3) % 4
            if spare[i] >= LUGGAGE[j] + 400:
                charge[j] = i
                spare[i] -= LUGGAGE[j]
    for j, wt in enumerate(LUGGAGE):
        if charge[j] is not None:
            continue
        i = max(range(4), key=lambda k: spare[k])
        require(spare[i] >= wt + 400, "no carrier")
        spare[i] -= wt
        charge[j] = i
    return tuple(charge)


class Approach(Gate):
    def __init__(self, crew, cost, mode, seed, paths, hero, condition):
        super().__init__(crew, [""] * 4, cost, mode, seed, paths, policy="agreed", hero=hero)
        self.plan_name = condition
        self.seed = seed
        self.owner = "arrival"
        self.bags = loadout(tuple(p.name for p in self.party), condition == "pooled")
        self.second = self.bags[0]
        self.steps = Counter()
        for p in self.party:
            # The common start declared above replaces the earlier half-HP
            # pressure control ONCE. Mage Armor has already been paid.
            p.life.hp = p.life.maximum if condition != "worn" else ceil(3 * p.life.maximum / 4)
            p.carry = False
            p.bolt = False
        self.steps["prepaid"] = sum(len(p.used) for p in self.party)

    def cycle(self, site):
        g = fight.Clash(self.party, self.seed, self.mode, site, self.tick)
        g.wait_in_place = self.plan_name == "hold"
        won = g.fight(traps=self.plan_name != "noSnare")
        self.tick = g.tick
        self.steps.update(
            {
                site: int(won),
                site + "Turns": g.tick - g.start,
                site + "Window": int(g.finished == "pending"),
                "snare": g.record["trigger"],
                "barbs": g.record["bolts"],
            }
        )
        if not won:
            return False
        # Finish the actual outstanding order before the next room. Animals'
        # gaze and field hazards expire in time, even if their source died.
        self.steps[site + "Slots"] = sum(len(q.used) for q in self.party)
        for h in self.party:
            if h.stun and h.stun[:2] == ("ki", fight.BEAST):
                h.stun = None
        for j in range(13):
            if not any(q.life.dying for q in self.party) and not any(
                g.tick < end for end in g.traps.values()
            ):
                break
            if j:
                g.tick += 1
            order = g.order if j else g.order[g.last + 1 :]
            g.unplayed = set()
            for i in order:
                if not isinstance(i, int):
                    continue
                p = self.party[i]
                if p.life.dead:
                    continue
                g.owner = i
                for h in self.party:
                    h.spent = False
                g.turn_start(p)
                if p.awake:
                    p.main = True
                    g.aid_allies(p)
                    g.relocate(p, quiet=True)
                g.turn_end(p)
        if site == "mouth":
            self.steps.update(
                triggers=g.record["trigger"],
                downTrap=g.record["trapDown"],
                repositions=g.record["relocated"],
                found=g.record["found"],
                removed=g.record["removed"],
            )
        self.tick = g.tick
        # Do not carry a tax-station victory, a second initiative or a
        # fictional fresh card into the next area.
        for p in self.party:
            p.focus = None
            p.studied = None
            p.rage = p.sorcery = 0
            p.weakened = None
            p.spent = p.dodge = p.shield = False
        self.steps[site + "Down"] = sum(not p.hp for p in self.party)
        if not all(p.awake for p in self.party):
            return False
        # Once fighting ends the travelling group regathers. Wall and
        # spirit effects were deliberately ended, not used again for free.
        self.tick += 2
        self.gather()
        for h in self.party:
            if h.bolt:
                h.speed += 10
                h.bolt = False
                self.tick += 1
                self.wound(h, self.rng.dice(f"bolt/remove/{h.i}", 2, 4), "extraction", "slashing")
        return self.care_before(site)

    def gather(self):
        for i, h in enumerate(self.party):
            h.pos = [5 * (i % 2), 5 * (i // 2), 0]
            h.react = True
            h.spent = h.dodge = h.shield = False
            h.life.prone = not h.hp

    def care_before(self, phase):
        # Real saves and affordable recovery at the regroup point.
        self.turn = 0
        for j in range(12):
            if not any(t.life.dying for t in self.party):
                break
            self.tick += 1
            for p in self.party:
                self.owner = p.i
                p.main = True
                p.reset()
                for h in self.party:
                    h.spent = False
                if p.life.dying:
                    p.life.death_save(self.rng.number(f"pre/{phase}/{p.i}/{j}", 20), self.aura(p))
                if p.awake:
                    self.raise_one(p)
        if not all(p.awake for p in self.party):
            return False
        # Spend only at a known pause, without consuming a slot reserved
        # for the actual plan. No slot or hit die is credited for waiting.
        for j in range(3):
            low = [p for p in self.party if p.hp * 2 <= p.life.maximum]
            if not low:
                break
            q = min(low, key=lambda p: (p.hp / p.life.maximum, p.i))
            for p in self.party:
                p.spent = False
            if q.stock["wind"]:
                q.debit("wind")
                q.life.heal(self.rng.number(f"{phase}/wind/{j}", 10) + q.level("Fighter"))
            elif p := next((p for p in self.party if p.stock["lay"] > 5), None):
                n = min(p.stock["lay"] - 5, q.life.maximum - q.hp)
                q.life.heal(n)
                p.debit("lay", n)
            else:
                plans = [
                    (h.slot(1), s, h.i)
                    for h in self.party
                    for s in ("Cure Wounds", "Healing Word")
                    if s in h.available
                    and 0 < h.slot(1) <= 3
                    and (s != "Healing Word" or h.aid.heal is not None)
                ]
                if not plans:
                    break
                n, s, i = min(plans)
                p = self.party[i]
                require(p.pay(s, 1) == n, "missing healing slot")
                size = 8 if s == "Cure Wounds" else 4
                mod = p.card.dc - 13 if size == 8 else p.aid.heal
                q.life.heal(max(1, self.rng.dice(f"{phase}/care/{i}/{j}", 2 * n, size) + mod))
            self.tick += 1
        self.gather()
        return True

    def sentries(self):
        # L15 as a passing ambush. Each visible missile is aimed at a
        # random member of the moving group. No free surprise round.
        # Alternative uses the adventure's single contact at L27.
        if self.plan_name == "finalOnly":
            return True
        g = fight.Clash(self.party, self.seed, self.mode, "mouth", self.tick)
        g.site = "overhang"
        g.order = []
        g.owner = "entrance"
        g.unplayed = set()
        g.tick += 1
        for i in fight.SCOUTS:
            t = g.enemy[i]
            q = self.party[self.rng.number("overhang/random/" + i, 4) - 1]
            if not q.hp:
                continue
            g.owner = i
            for p in self.party:
                p.spent = False
            watch = max(
                p.aid.hand.entry.seat.actor["Perception"].modifier + 10 for p in self.party if p.awake
            )
            unseen = g.roll("hide") + 8 >= max(15, watch)
            # Resolve the shot down an open tunnel at normal range,
            # before the scouts withdraw to the earlier declared stand.
            previous = g.cover
            g.cover = lambda a, b: 0
            try:
                g.attack(t, q, "launcher", 8, 1, 8, 5, "piercing", edge=unseen)
            finally:
                g.cover = previous
            self.steps["shots"] += 1
        self.tick = g.tick + 2
        self.gather()
        return self.care_before("overhang")

    def climb(self):
        # The visible shaft has regularly spaced notches. Only the first
        # climber risks the unfired jet; others have not yet left L18.
        def rank(p):
            a = p.h.entry.seat.actor["Athletics"]
            return bool(p.h.climbing), a.modifier, a.floor, p.hp, -p.i

        ladder = sorted(self.party, key=rank, reverse=True)
        p = ladder[0]

        def reach(h, tries):
            check = h.h.entry.seat.actor["Athletics"]
            for n in range(20):
                self.tick += 1
                if max(check.floor, self.rng.number(f"climb/{h.i}/{tries}/{n}", 20)) + check.modifier >= 12:
                    return True
            return False

        if not reach(p, 0):
            return False
        self.owner = p.i
        self.tick += ceil(60 * (1 if p.h.climbing else 2) / p.speed)
        self.steps["jet"] = 1
        p.pos = [0, 0, 60]
        if not self.save(p, 1, 15, "water/save", important=True):
            self.steps["failedJet"] = 1
            self.wound(p, self.rng.dice("water/jet", 4, 10), "water", "bludgeoning")
            # At 60 ft a witness at the base can cover this fall.
            can = next(
                (
                    h
                    for h in self.party
                    if h.awake
                    and h.react
                    and "Feather Fall" in h.available
                    and h.slot(1)
                    and self.sight(h, p, 60)
                ),
                None,
            )
            if can:
                require(can.pay("Feather Fall", 1), "unfunded fall")
                can.react = False
                self.steps["feather"] += 1
            elif self.plan_name != "jetOnly":
                self.wound(p, self.rng.dice("water/fall", 6, 6), "drop", "bludgeoning")
            p.life.prone = True
            p.pos = [0, 0, 0]
            self.tick += 1
            if not self.care_before("water") or not reach(p, 1):
                return False
            self.tick += ceil(60 * (1 if p.h.climbing else 2) / p.speed)
        # A paid pair of knots from the lip. If the line fails, follow
        # the same check as the leader. No information about the scouts.
        self.tick += 1
        tied, turns = tie([p], 70, Opening(), Stream(f"ascent/{self.seed}"))
        self.tick += turns
        for h in ladder[1:]:
            if not tied and not reach(h, 0):
                return False
            self.tick += ceil(70 * (1 if h.h.climbing else 2) / h.speed)
        self.steps["line"] = int(tied)
        self.steps["up"] = 1
        return True

    def enter(self):
        # Map 4.3, via the lower opening. Do not trigger optional fights
        # by taking armor, touching maps, drinking fluid or opening cells.
        self.gather()
        self.tick += 60
        if not self.cycle("den"):
            return False
        self.tick += 8
        if not self.sentries():
            return False
        self.tick += 5
        if not self.climb():
            return False
        if not self.cycle("mouth"):
            return False
        self.tick += 4
        self.steps["engine"] = 1
        for i, p in enumerate(self.party):
            p.pos = self.shaft[i]["start"]
            p.carry = False
            p.stood = 0
            p.check()
        self.steps["entrySlots"] = sum(len(p.used) for p in self.party)
        self.lifted.clear()
        self.stats.clear()
        self.logbook.clear()
        return True
