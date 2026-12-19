"""One paid regroup after an actual rescue in the tax station. No change to the road."""

from . import secure_portal as portal
from . import timely_station as timing
from .chain_catalog import require
from .fort_map import between, neighbours, travel
from .timely_order import Order

PLANS = ("stay", "break", "injured", "known", "public", "once")
READY = ("clear", "before")


def choose(policy, hurt, awake, window):
    require(policy in PLANS and window in ("clear", "unknown", "before", "late"), "unknown rescue")
    if policy == "stay":
        return False
    if policy in ("break", "once"):
        return True
    if policy == "injured":
        return hurt
    return hurt and awake and window in READY


def backstep(g, p, q, enemies):
    """Up to three steps out of melee, still within support distance.

    This is a local repositioning, not departure from the encounter.
    No inspecting enemy reactions, HP, next movement or destination.
    """
    if p.move < 5 or not p.can_move or not p.main or not g.sight(p, q, 60):
        return None
    close = [e for e in enemies if g.sight(e, p, e.reach)]
    if not close:
        return None
    reserved = {tile for u in g.present() if u is not p and g.sight(p, u, 120) for tile in u.tiles}
    reserved.update(t for t in g.civilians if g.sight_at(p.pos, 1, t, 1, 120))
    blocked = {cell for e in enemies for cell in e.tiles}
    # A call or a prepared return must not be split by walking away
    # from someone who could already travel with the helper.
    tight = [h.pos for h in g.party[:4] if h is not p and g.sight(p, h, 10)]
    group = [h.pos for h in g.party[:4] if h is not p and h.awake and g.sight(p, h, 120)]
    limit = max(10, g.dist(p, q))
    queue = [(0, p.pos, p.parity, (p.pos,))]
    best = {}
    while queue:
        spent, at, parity, path = queue.pop(0)
        if (
            spent
            and g.sight_at(at, 1, q.pos, 1, limit)
            and all(g.sight_at(at, 1, loc, 1, 10) for loc in tight)
            and not any(g.sight_at(e.pos, e.size, at, 1, e.reach) for e in enemies if e.awake)
        ):
            near = sum(g.sight_at(at, 1, loc, 1, 10) for loc in group)
            rank = (-near, spent, between(g.mode, at, 1, q.pos, 1), path)
            best[rank] = (path, spent, parity)
            # Never take a longer detour after a legal stop.
            continue
        if len(path) == 4 or spent + 5 > p.move:
            continue
        for end, _, _, swept in neighbours(at, 1, g.floor):
            if end in path or end in reserved or not blocked.isdisjoint(swept):
                continue
            if not g.sight_at(p.pos, 1, end, 1, 120):
                continue
            dc, phase = travel(g.mode, (at, end), 1, parity, floor=g.floor)
            if spent + dc <= p.move:
                queue.append((spent + dc, end, phase, path + (end,)))
    return best[min(best)] if best else None


class Support(timing.Timing):
    tendency = "standard"

    def attach(self, *args):
        super().attach(*args)
        for p in self.party[:4]:
            if p.active:
                self.witnesses.setdefault(p.i, Order(p.i))
        self.first = None
        self.patient = None
        self.newly = None

    def turn_start(self, p):
        super().turn_start(p)
        if self.patient is not None and p.i == self.patient and not self.finished:
            self.logbook["next"] = 1 if p.awake else 2 if not p.hp else 3
            self.patient = None

    def heal(self, p, q, amount, name):
        down = not q.hp
        super().heal(p, q, amount, name)
        if (
            down
            and q.hp
            and self.newly is not None
            and type(getattr(q, "i", None)) is int
            and q.i < 4
            and p is not q
        ):
            self.newly.append((q, name))

    def aid_allies(self, p):
        # Do not replace a multi-patient triage rule or spend an
        # action that has already been consumed by an attack.
        if self.finished or self.committed_trip or p.i >= 4 or not p.awake or not p.main:
            return super().aid_allies(p)
        self.newly = []
        super().aid_allies(p)
        hits, self.newly = self.newly, None
        if not hits:
            return
        self.logbook["revived"] += len(hits)
        if len(hits) != 1 or not p.awake or not p.main or p.bonus:
            return
        q, name = hits[0]
        enemies = [e for e in self.live() if self.sight(p, e, 120)]
        route = backstep(self, p, q, enemies)
        if not route:
            return
        self.logbook["opportunities"] += 1
        witness = self.witnesses[p.i]
        danger = tuple(
            e.i for e in enemies if e.awake and self.sight(e, q, max(e.reach, witness.ranges.get(e.i, 0)))
        )
        known = witness.window(q.i, danger)
        window = known
        if self.relief_rule == "public" and danger:
            window = timing.announced(self.order, p.i, {p.i, q.i, *danger}).window(q.i, danger)
        hurt = p.hp * 2 <= p.life.maximum
        go = choose(self.relief_rule, hurt, q.awake, window)
        if self.first is None:
            self.patient = q.i
            self.first = self.logbook["relief"] = {
                "turn": self.tick - self.start,
                "helper": p.i,
                "patient": q.i,
                "method": name,
                "hp": p.hp,
                "maximum": p.life.maximum,
                "raised": q.hp,
                "able": int(q.awake),
                "move": p.move,
                "phase": p.parity,
                "slots": list(p.slots),
                "paid": int(p.spent),
                "at": q.pos,
                "path": route[0],
                "cost": route[1],
                "end": route[2],
                "danger": danger,
                "known": known,
            }
            self.logbook["firstMove"] = int(go)
            self.logbook["cue"] = window
        elif self.relief_rule == "once":
            return
        if not go:
            return
        p.main = False
        self.logbook["disengage"] += 1
        self.note("Disengage", p.i, q.i, route[1])
        # Recheck physical occupancy without granting the observer a
        # second choice if a previously unknown obstruction is found.
        if any(t in route[0][1:] for u in self.present() if u is not p for t in u.tiles):
            self.logbook["blocked"] += 1
            return
        before = p.move
        self.walk(p, route, safe=True)
        if p.can_move:
            require((before - p.move, p.parity, p.pos) == (route[1], route[2], route[0][-1]), "regroup cost")
        self.logbook["walked"] += int(p.pos == route[0][-1])

    def damage(self, p, *a, **kw):
        up = p.hp > 0
        value = super().damage(p, *a, **kw)
        if self.patient is not None and p.i == self.patient and up and not p.hp and not self.finished:
            self.logbook["fellAgain"] = 1
        return value

    def close_window(self, default):
        if self.patient is not None:
            self.logbook["next"] = 4 if self.party[self.patient].life.dead else default
            self.patient = None

    def landing(self):
        self.close_window(5)
        return super().landing()

    def after_battle(self):
        self.close_window(6)
        return super().after_battle()

    def assessment(self, subject):
        row = super().assessment(subject)
        self.close_window(7)
        self.logbook.update(
            clear=int(self.finished == "cleared"),
            norDead=int(self.soldiers[0].dead),
            afterLoss=int(self.finished == "cleared" and self.soldiers[0].dead),
            spareDivine=sum(p.divine for p in self.party[:4] if p.awake and p.active),
            patrolDeaths=row["patrolLoss"],
        )
        return row


def run(game, crew, hero, seed, panel, departure, policy, more=None):
    bases = (more, Support) if more else (Support,)
    controller = type("Relief", bases, {"relief_rule": policy})
    return portal.run(game, crew, hero, seed, panel, departure, "first", behaviour=controller)
