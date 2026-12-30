"""The home party may use an actually remaining resource. No reset, new scroll or hidden map."""

from copy import deepcopy
from dataclasses import dataclass
from math import ceil

from . import secure_portal as portal
from . import sortie_access, sortie_care
from . import sortie_clock as clock
from .chain_catalog import require
from .fort_map import gap
from .grid_policy import consistent
from .lifeline_grid import feet
from .station_events import ENEMIES

# Separate from both original Teleport rolls. Same dice for the two possible destinations.
THRESHOLDS = {"once": (43, 53, 73), "casual": (33, 43, 53), "studied": (5, 13, 24), "linked": (0, 0, 0)}


def transit(dice, knowledge):
    bad, similar, off = THRESHOLDS[knowledge]
    losses = []
    for i in range(128):
        v = dice.d(f"second-trip/{i}", 100)
        if v <= bad:
            losses.append(dice.damage(f"second-trip/{i}/force", 3, 10))
            continue
        if v <= similar:
            return "similar", losses, 0, 0
        if v <= off:
            return "off", losses, dice.damage("second-trip/miles", 2, 12), dice.d("second-trip/direction", 8)
        return "on", losses, 0, 0
    raise ValueError("unresolved mishap")


def walk_time(pace="normal"):
    # Published pace per hour, not 600 rounds of combat Dashes.
    return ceil(5 * 600 / {"fast": 4, "normal": 3, "slow": 2}[pace])


def eligible(home):
    require(
        home.committed_trip and home.logbook["spentScroll"] + home.logbook["slot"] == 1, "invalid first trip"
    )
    for i in home.passengers:
        p = home.party[i]
        if not p.awake or p.rage or p.silenced:
            continue
        if portal.TELEPORT in p.available and any(p.slots[6:]):
            yield i, "slot"
        if i == home.owner_scroll and not home.logbook["spentScroll"]:
            require(any(p.level(c) == 13 for c in portal.SCROLL_CLASSES), "unqualified reader")
            yield i, "scroll"


def choose(split):
    # Spend only after the already scheduled rescue is over. No reroll
    # of initiative, free round or choice based on the defenders' outcome.
    options = dict(eligible(split.home))
    order = [uid for _, _, uid in split.field.order if uid in options]
    require(bool(order) == bool(split.data["available"]), "changed payment opportunity")
    if not order:
        return None
    i = order[0]
    return i, options[i]


def destination(split, operator):
    # Recognizable ground in front of the gate; never use S3 coordinates.
    p = split.field.party[operator]
    for center in ((-1, -4), (1, -5), (0, -6), p.pos):
        if center[1] < 0 and center in split.field.floor and split.field.sight_at(p.pos, 1, center, 1, 500):
            return center
    return None


def positions(g, point, n):
    # Conservative landing convention, one contiguous 10 ft cluster
    # around a known visible landmark. Occupied squares are not free.
    used = {t for actor in g.present() for t in actor.tiles} | set(g.civilians)
    spots = sorted(
        (gap(g.mode, point, t), t)
        for t in g.floor
        if t not in used and t[1] < 0 and gap(g.mode, point, t) <= 5
    )
    return [s for _, s in spots[:n]] if len(spots) >= n else []


@dataclass
class Payment:
    actor: int
    kind: str
    when: int
    who: tuple
    rank: int
    result: str
    losses: tuple
    miles: int
    direction: int
    target: tuple | None


def pay(split, home, knowledge, direct):
    selected = choose(split)
    if selected is None:
        return None
    i, method = selected
    target = destination(split, i) if direct else None
    if direct and target is None:
        return None
    p = home.party[i]
    who = tuple(j for j in home.passengers if home.party[j].awake and home.sight(p, home.party[j], 10))
    require(
        i in who and len(who) <= 9 and not any(home.party[j].life.dying for j in home.passengers),
        "unwilling or unready",
    )
    require(not getattr(home, "second_paid", False) and (i, method) in set(eligible(home)), "reused source")
    home.second_paid = True
    home.owner = i
    home.tick += 1
    home.turn_start(p)
    p.main = False
    p.spent = False
    rank = 0
    if method == "slot":
        rank = p.pay(portal.TELEPORT, 7)
        require(rank >= 7, "unpaid recast")
    else:
        require(not home.logbook["spentScroll"] and home.owner_scroll == i, "same scroll twice")
        home.owner_scroll = None
    place, losses, miles, direction = transit(home.dice, knowledge)
    for j, amount in enumerate(losses):
        for q in who:
            member = home.party[q]
            if not member.life.dead:
                home.damage(member, amount, f"second-trip/{j}/{q}", "force")
    for q in home.party:
        q.check()
    return Payment(i, method, home.tick, who, rank, place, tuple(losses), miles, direction, target)


def keeper(split):
    # relay_march assigned this stone to seat 0 and actually paid any
    # transfer before the march. Never assume the scroll reader has it.
    require(split.field.courier in range(4), "unknown holder")
    return split.field.courier


def delivered(g, stone):
    if g.finished != "cleared" or g.station.defeated != ENEMIES or g.station.active or g.pending:
        return 0
    require(not any(t.life.dying for t in g.party if t.active), "unresolved injury")
    if not g.soldiers[0].hp or sortie_access.attempt(g, stone) is None:
        return 0
    require(g.station.aid_at is not None, "no first intervention")
    # Evaluate survivors by identity. Do not leave a dead escort on the
    # list of survivors from the earlier trail.
    for h in g.escorts:
        name = g.patrol[h.i]
        if h.life.dead:
            g.station.trail_alive = g.station.trail_alive - {name}
            g.station.trail_dead = g.station.trail_dead | {name}
    g.record["audience"] += 1
    return int(g.station.report(met=True, stone=g.rule.stone, offered=g.rule.stone)["handed"])


class Arrival:
    def __init__(self, split, *, knowledge="once", direct=True, care=False):
        self.home = deepcopy(split.home)
        self.treatment = sortie_care.recover(self.home) if care and split.data["available"] else []
        self.payment = pay(split, self.home, knowledge, direct)
        self.direct = direct
        self.pending = bool(self.payment and self.payment.result == "on")
        self.arrived = False
        self.landing = ()
        self.blocked = False

    def put(self, g, *, late=False):
        x = self.payment
        point = x.target if self.direct else (0, -28)
        sites = positions(g, point, len(x.who))
        self.pending = False
        if not sites:
            self.blocked = True
            return
        for i, spot in zip(x.who, sites, strict=True):
            require(i in g.departed_ids and (late or (i, g.tick) not in g.clock.acted), "duplicate actor")
            consistent(feet(g.mode, point, spot) <= 5, "landing outside cluster")
            p = g.party[i] = deepcopy(self.home.party[i])
            p.pos = spot
            p.active = True
            p.size = 1
            g.departed_ids.remove(i)
            require(not p.focus or p.focus[0] == "Bless", "transferred remote spell")
        g.owner_scroll = None
        self.arrived = True
        self.landing = tuple(sites)
        g.audit()

    def __call__(self, g, i):
        x = self.payment
        if not self.pending or not self.direct or i != x.actor or g.tick < x.when:
            return False
        require(g.tick == x.when, "late attempt")
        self.put(g)
        if not self.arrived:
            return False
        # The caster spent the action at home and must not get another.
        g.clock.claim(i, g.tick)
        g.owner = i
        p = g.party[i]
        if p.awake and p.bonus and not p.rage:
            g.aid_allies_bonus(p)
        g.turn_end(p)
        return True


def after_clear(g):
    if g.finished != "cleared":
        return
    for _ in range(12):
        if not any(t.active and t.life.dying for t in g.party):
            break
        g.tick += 1
        for uid in clock.lineup(g):
            if type(uid) != int:
                continue
            p = g.party[uid]
            if not p.active or p.life.dead:
                continue
            g.owner = uid
            g.turn_start(p)
            if p.life.dying:
                p.life.death_save(g.roll("late-save"), g.aura(p))
            if p.awake and uid < 4:
                p.main = True
                g.aid_allies(p)
            elif p.awake and uid >= g.office:
                g.soldier_turn(p)
            g.turn_end(p)
    require(not any(t.active and t.life.dying for t in g.party), "death saves pending")
    wait = 0
    for p in (g.party[g.boss], *g.party[:4]):
        if p.active and p.life.stable:
            # Parallel recovery. No long rest or resource refill.
            wait = max(wait, 600 * g.roll(f"stable/{p.i}", 4))
            p.life.heal(1)
            g.record["woke"] += 1
    g.tick += wait


def run(split, *, direct=True, knowledge="once", placement="opening", ammo=512, hold=False, care=False):
    visitor = Arrival(split, direct=direct, knowledge=knowledge, care=care) if split.evacuated else None
    x = visitor.payment if visitor else None
    g = clock.continue_field(
        split, placement=placement, ammo=ammo, hold=hold, visitor=visitor if direct else None
    )
    g.battle_end = g.tick
    after_clear(g)
    cleared = g.tick if g.finished == "cleared" else 0
    if visitor and visitor.pending and cleared:
        g.tick = max(g.tick, x.when + (0 if direct else walk_time()))
        visitor.put(g, late=True)
        after_clear(g)
    stone = keeper(split)
    met = delivered(g, stone) if visitor and visitor.arrived else 0
    return g, visitor, met
