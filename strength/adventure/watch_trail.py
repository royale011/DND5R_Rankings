"""Map 4.1, daylight, immediate open intervention. No free regrouping at the station."""

from functools import lru_cache

from .chain_catalog import require
from .chapter_hands import Hand
from .fort_cards import Combatant, Tool
from .fort_encounter import Encounter
from .fort_orders import Evidence
from .fort_units import DANCER, Body, Control, G
from .inquiry_cards import Seat
from .militia_hands import Aid
from .pyarados import TRAIL
from .rescue_targets import Casualty
from .social_roster import COLUMNS, actor
from .station_cards import Kit
from .tier_three_cards import Entry
from .trail_cards import Supply

# Coordinates above the station layout keep the two sets of walls, rocks
# and heights distinct. Only the low path is used. The +10 foot banks are
# a separate approach, not additional unobstructed ground-level lanes.
ZERO = 64
PATH = (
    (-5, 4),
    (-5, 4),
    (-5, 4),
    (-5, 4),
    (-4, 5),
    (-4, 5),
    (-3, 4),
    (-3, 4),
    (-3, 3),
    (-3, 3),
    (-3, 3),
    (-3, 3),
    (-3, 3),
    (-3, 3),
    (-4, 3),
    (-4, 4),
    (-4, 4),
    (-4, 4),
    (-4, 4),
    (-4, 4),
)
ROCK = frozenset(
    (x, y + ZERO)
    for x, y in ((2, -3), (3, -3), (2, -2), (3, -1), (-3, 12), (-3, 13), (-4, 13), (-3, 14), (-4, 14))
)
BASE = frozenset((x, y + ZERO) for y, (a, b) in enumerate(PATH, -4) for x in range(a, b + 1))
TRACK = BASE - ROCK
SLOTS = ((-1, ZERO - 1), (0, ZERO), (-1, ZERO), (0, ZERO - 1))
CIVIL = ((-1, ZERO + 10), (0, ZERO + 10), (-2, ZERO + 11))
FOES = ((-2, ZERO + 10), (1, ZERO + 9), (0, ZERO + 11))
UNIT_NAMES = (DANCER, *G)


@lru_cache(maxsize=3)
def regular(j):
    mounted = j == 2
    stat = (4, 2, 2, -1, 1, 0) if mounted else (3, 1, 2, 0, 0, 0)
    speed, ac, hp = (50, 16, 45) if mounted else (30, 17, 65)
    sheet = Seat(actor([stat[4]] * len(COLUMNS), ()), speed, stat[2], stat[0], stat[1], wis_save=stat[4])
    help_card = Kit(Supply(Aid(Hand(Entry(sheet), hp, ac, stat[1], TRAIL[j]))), stat[0], ())
    blade = Tool("Pike", 6, 4, 1, 10, 10, 10) if mounted else Tool("Greatsword", 5, 3, 2, 6, 5, 5)
    bow = Tool("Longbow", 4, 2, 1, 8, 150, 600) if mounted else Tool("Heavy Crossbow", 3, 1, 2, 10, 100, 400)
    return Combatant(help_card, stat, stat, (), TRAIL[j], 0, 2, blade, bow, (), "")


def soldiers():
    for j, pos in enumerate(CIVIL):
        q = Body(j + 4, pos, regular(j))
        q.life = Casualty(45 if j == 2 else 65, 45 if j == 2 else 46, True)
        q.parry = 0 if j == 2 else 2
        q.init = 2 if j == 2 else 3
        q.size = 2 if j == 2 else 1
        q.reach = q.card.close.reach
        yield q


class Ambush(Encounter):
    def __init__(self, crew, seed, mode, panel, *, rocks=True, trade=False, trace=False):
        super().__init__(crew, seed, mode, panel, Control(sight="unknown", max_rounds=60), trace=trace)
        self.floor = TRACK if rocks else BASE
        self.path_limit = 160
        self.trade = trade
        for q, pos in zip(self.party, SLOTS, strict=True):
            q.pos = pos
        self.party.extend(soldiers())
        self.civilians = []
        self.enemy = {uid: Body(uid, point) for uid, point in zip(UNIT_NAMES, FOES, strict=True)}
        for k in G:
            self.enemy[k].life.hp = self.enemy[k].life.maximum
        self.sign = {k: Evidence() for k in self.enemy}
        self.men = self.party[4:]
        self.team = self.party[:4]
        self.dancing = {}
        self.audit()

    def address(self, event):
        return super().address(event).replace("fort/", "trail-4-1/", 1)

    def seek(self, p, dash=False):
        if p.busy or not p.awake:
            return
        if self.force and all(u.i == self.force for u in self.live()):
            if p.focus and p.focus[0] == "Wall of Force":
                self.release(p)
            return
        visible = self.order_targets(p)
        if dash:
            p.move += p.pace
        if visible:
            self.walk(p, self.route(p, visible[0], 5))

    def command_reach(self, p, feet):
        return False

    def rolls(self):
        self.order = [
            (-(q.init + self.advantage("init/" + str(q.i), q.card.kit.origin.advantage)), 1, q.i)
            for q in self.team
        ]
        for k, value in ((DANCER, self.enemy[DANCER].init), ("pair", 6), ("veterans", 3), (6, 2)):
            self.order.append((-(value + self.roll("init/" + str(k))), 0 if isinstance(k, str) else 1, k))
        self.order.sort()
        self.queue = tuple(
            i for _, _, k in self.order for i in (G if k == "pair" else (4, 5) if k == "veterans" else (k,))
        )
        require(len(self.queue) == len(set(self.queue)) == 10, "lost turn")

    def target(self, p, reach=500, *, focus=None, spell=False):
        # S1 is a different fight. Here the text redirects the demons
        # when the PCs join promptly. The militia can still attack.
        options = []
        for q in self.team if any(x.hp for x in self.team) else self.men:
            if not q.hp or not self.sight(p, q, reach) or (spell and q.i in self.assigned):
                continue
            d = self.dist(p, q)
            rigid = bool(q.stun and q.stun[0] == "dance")
            priority = self.sign[p.i].rank(
                q.i,
                self.tick,
                focus=q is focus,
                near=d <= 5,
                clear=spell or not self.cover(p, q),
                distance=d,
                position=q.pos,
            )
            options.append(((rigid and d <= 5 and not spell, rigid and not spell, priority), q))
        return max(options, key=lambda t: t[0])[1] if options else None

    def turn_start(self, p):
        super().turn_start(p)
        if p.i == DANCER and not p.ready and self.roll("recharge", 6) >= 5:
            p.ready = True

    def turn_end(self, p):
        super().turn_end(p)
        if (
            p.hp
            and p.stun
            and p.stun[0] == "dance"
            and (self.tick >= self.dancing[p.i] or self.save(p, 4, 18, "shake-dance", important=True))
        ):
            p.stun = None

    def dance(self, p):
        if not p.ready or not p.awake:
            return False
        zone = [t for t in self.present() if t is not p and self.sight(p, t, 20)]
        hurt = [q for q in zone if q.card and q.awake]
        friends = [q for q in zone if not q.card and q.hp]
        if not hurt or friends and not (self.trade and len(hurt) >= 3 and len(friends) == 1):
            return False
        p.ready = False
        self.record["dance"] += 1
        # Simultaneous saves, without silently granting spell resistance.
        failed = [t for t in zone if not self.save(t, 4, 18, "dance/" + str(t.i), important=True)]
        for t in failed:
            self.disable(t, ("dance", p.i, 18))
            self.dancing[t.i] = self.tick + 10
            self.record["danceFoe" if not t.card else "danceMilitia" if t.i >= 4 else "danceTeam"] += 1
        self.note("dance", tuple(t.i for t in failed))
        return True

    def enemy_turn(self, p):
        if p.i in G:
            self.pincer(p)
            return
        require(p.i == DANCER, "unknown foe")
        self.approach(p, 10)
        if not p.awake:
            return
        spent = self.dance(p)
        focus = None
        for j in range(4):
            q = self.target(p, 10, focus=focus)
            if not q:
                break
            self.attack(p, q, "scythe/" + str(j), 11, 3, 8, 6, "slashing", melee=True)
            spent = True
            focus = q
        if not spent and (q := self.target(p)) and p.awake and not p.busy:
            p.move += p.pace
            self.walk(p, self.route(p, q, 10))

    def opportunity(self, p, q):
        if p.i == DANCER:
            p.react = False
            self.attack(p, q, "reaching-claw", 11, 3, 8, 6, "slashing", melee=True)
        elif p.card and p.i >= 4:
            p.react = False
            self.martial(p, q, "opportunity")
        else:
            super().opportunity(p, q)

    def martial(self, p, q, tag):
        melee = self.dist(p, q) <= p.reach
        weapon = p.card.close if melee else p.card.far
        if not melee:
            if not p.stock["ammo"] or self.dist(p, q) > weapon.limit:
                return False
            p.debit("ammo")
        return self.attack(
            p,
            q,
            tag,
            weapon.hit,
            weapon.count,
            weapon.faces,
            weapon.flat,
            "slashing" if weapon.name == "Greatsword" else "piercing",
            melee=melee,
            weak=self.dist(p, q) > weapon.reach,
        )

    def help_fallen(self, p):
        victim = next((t for t in self.party if t.life.dying and self.sight(p, t, 5)), None)
        if victim is None:
            return False
        if self.roll("medicine") + p.card.stats[4] >= 10:
            victim.life.stabilize()
        self.record["firstAid"] += 1
        return True

    def player_turn(self, p):
        if p.i < 4:
            super().player_turn(p)
            return
        if p.life.dying:
            p.life.death_save(self.roll("death"), self.aura(p))
        if not p.awake or self.help_fallen(p):
            return
        for j in range(2):
            targets = [q for q in self.live() if self.sight(p, q)]
            if not targets:
                return
            victim = max(
                targets,
                key=lambda q: (self.dist(p, q) <= p.reach, q.hp * 2 <= q.life.maximum, -self.dist(p, q)),
            )
            self.martial(p, victim, f"soldier/{j}")

    def rescue(self):
        # Never move the party or refresh its slots merely because
        # the last fiend fell. Account for standing and walking to help.
        for _ in range(12):
            if not any(t.life.dying or (t.stun and t.hp) for t in self.party) and not any(
                t.life.stable for t in self.team
            ):
                break
            self.tick += 1
            self.unplayed = set(range(7))
            for i in self.queue:
                if not isinstance(i, int):
                    continue
                self.owner = i
                self.unplayed.discard(i)
                p = self.party[i]
                if p.life.dead:
                    continue
                p.spent = False
                self.turn_start(p)
                if p.life.dying:
                    p.life.death_save(self.roll("death"), self.aura(p))
                if p.awake:
                    down = [t for t in self.party if t.life.dying or t.life.stable and t.i < 4]
                    if down:
                        q = min(down, key=lambda x: (not x.life.dying, self.dist(p, x)))
                        if self.dist(p, q) > 5:
                            self.walk(p, self.route(p, q, 5))
                        if i < 4:
                            p.main = True
                            self.aid_allies(p)
                        else:
                            self.help_fallen(p)
                self.turn_end(p)
        require(not any(t.life.dying for t in self.party), "death save still running")

    def play(self):
        self.rolls()
        for n in range(1, 61):
            self.tick = n
            self.assigned.clear()
            self.unplayed = set(range(7))
            for uid in self.queue:
                self.round_turn(uid)
                if not any(t.active and t.hp for t in self.enemy.values()):
                    self.finished = "cleared"
                    break
            self.note("trail-end", tuple(t.hp for t in self.party), tuple(q.hp for q in self.enemy.values()))
            self.audit()
            if not self.finished and not any(p.hp or p.life.dying for p in self.party):
                self.finished = "incapacitated"
            if self.finished:
                break
        if not self.finished:
            self.finished = "window"
        self.record["fighting"] = self.tick
        if self.finished == "cleared":
            self.rescue()
        self.audit()
        return self.finished
