"""Separate a decision, its visible justification and the later history in AUD."""

from . import secure_portal as portal
from . import timely_aid as aid
from . import timely_order as turns
from .chain_catalog import require
from .fort_units import G
from .secure_hold import observed_help

PLANS = (
    "first",
    "last",
    "stay",
    "both",
    "static",
    "position",
    "standard",
    "wait",
    "public",
    "save",
    "nearby",
    "shared",
    "protect",
)
TRIGGERS = {"first": "first", "last": "last", "stay": "stay", "both": "both"}


def visible(g, p, crew):
    return all(t.vanish is None and g.sight_at(p.pos, 1, t.pos, 1, 120) for t in crew)


def severe(crew):
    return any(0 < q.hp * 2 <= q.life.maximum for q in crew)


def announced(order, actor, relevant):
    """Separate control. Reveal only the relative order of visible participants."""
    sequence = [i for _, _, who in order for i in (G if who == "pair" else (who,)) if i in relevant]
    k = sequence.index(actor)
    book = turns.Order(actor)
    for i in sequence[k + 1 :] + sequence[:k]:
        book.observe(i)
    book.start()
    return book


def hazards(g, p, q, h, nearby=False):
    seen = g.witnesses[p.i]
    # Close threats and distances actually demonstrated against the group.
    # A longer hypothetical approach is only a sensitivity test.
    danger = []
    for e in g.live():
        if not e.awake or not g.sight(p, e, 120):
            continue
        band = max(e.reach, seen.ranges.get(e.i, 0)) + (30 if nearby else 0)
        if g.sight(e, q, band) or g.sight(e, h, band):
            danger.append(e.i)
    return tuple(sorted(danger))


def assess(g, p, q, crew):
    if q.life.dead:
        return "dead", []
    record = []
    order = g.witnesses[p.i]
    for h in crew:
        action = aid.plan(g, h, q, p, current=h is p, bonus=h is not p or p.bonus)
        if not action:
            continue
        danger = hazards(g, p, q, h, g.tendency == "nearby")
        if g.tendency == "save" and q.life.dying:
            danger += (q.i,)
        if g.tendency == "public":
            order = announced(g.order, p.i, {p.i, h.i, *danger})
        timing = order.window(h.i, danger, crossing=action.risk)
        # Test a known gap between recovery and the patient’s next turn.
        if (
            g.tendency == "protect"
            and danger
            and timing == "before"
            and (order.before(h.i, q.i) is False or any(order.before(t, q.i) is True for t in danger))
        ):
            timing = "late"
        record.append(
            [
                timing,
                action.distance,
                h.i,
                action.kind,
                list(danger),
                action.risk,
                [order.before(h.i, t) for t in danger],
            ]
        )
    return turns.choose(record)[0], record


def leave(policy, local, window):
    if policy == "static":
        return not local
    if policy == "position":
        return window in ("none", "dead")
    require(policy in PLANS, "unregistered policy")
    return not turns.wait_for_help(window, uncertain=policy == "wait")


class Timing(portal.Retreat):
    def attach(self, *args):
        self.witnesses = {}
        self.probe = None
        self.tracking = False
        super().attach(*args)
        self.witnesses = {
            p.i: turns.Order(p.i)
            for p in self.party[:4]
            if p.active and (self.owner_scroll == p.i or portal.TELEPORT in p.available)
        }
        require(not any(self.goods.bottles), "reprice portable supplies")

    def seen(self, p, target=None):
        if not self.witnesses or self.committed_trip or self.finished:
            return
        regular = p.i == self.owner
        for i, book in self.witnesses.items():
            observer = self.party[i]
            if p.i != i and observer.awake and self.sight(observer, p, 120):
                d = self.dist(p, target) if target is not None and self.sight(observer, target, 120) else 0
                book.observe(p.i, regular=regular, reach=d)

    def record_event(self, kind, *detail):
        if self.tracking and not self.finished:
            self.probe["events"].append([kind, *detail])

    def round_turn(self, uid):
        if self.tracking and uid != self.probe["actor"] and any(o[2] == uid for o in self.probe["offers"]):
            h = self.party[uid]
            self.record_event("helper", uid, int(h.awake), int(h.hp > 0))
        if self.tracking and uid == self.probe["actor"]:
            self.record_event("next")
            self.tracking = False
        if uid in self.witnesses and not self.committed_trip:
            self.witnesses[uid].start()
        super().round_turn(uid)

    def enemy_turn(self, p):
        if self.tracking and not self.finished:
            patient = self.party[self.probe["target"]]
            self.record_event(
                "opportunity", p.i, bool(not patient.life.dead and self.sight(p, patient, p.reach))
            )
        return super().enemy_turn(p)

    def player_turn(self, p):
        if self.tracking and p.i == self.probe["target"]:
            self.record_event("patient", int(p.life.dying), int(p.awake))
        super().player_turn(p)
        if self.tracking and p.i == self.probe["target"]:
            self.record_event("after", int(p.awake), int(p.life.dead))

    def walk(self, p, *a, **kw):
        start = p.pos
        v = super().walk(p, *a, **kw)
        if start != p.pos:
            self.seen(p)
        return v

    def attack(self, p, q, *a, **kw):
        self.seen(p, q)
        if self.tracking and q.i == self.probe["target"]:
            self.record_event("targeted", p.i, int(q.hp > 0))
        return super().attack(p, q, *a, **kw)

    def cast(self, p, *a, **kw):
        value = super().cast(p, *a, **kw)
        if value:
            self.seen(p)
        return value

    def notify(self, p, kind, *affected):
        if kind == "cast":
            self.seen(p)
        return super().notify(p, kind, *affected)

    def counter(self, source, key):
        if not source.card and source.i == self.owner:
            self.seen(source)
        return super().counter(source, key)

    def damage(self, p, amount, source, kind, **kw):
        old = (p.hp, p.life.failed, p.life.dead, p.life.stable)
        if (
            p.card
            and self.owner in self.enemy
            and amount
            and source.startswith(("Shatter/", "Fireball/", "crush", "slam"))
        ):
            self.seen(self.enemy[self.owner], p)
        value = super().damage(p, amount, source, kind, **kw)
        if (
            self.tracking
            and p.i == self.probe["target"]
            and old != (p.hp, p.life.failed, p.life.dead, p.life.stable)
        ):
            self.record_event("wound", self.owner, source, old[0], p.hp, int(p.life.dead))
        return value

    def heal(self, p, q, amount, name):
        down = not q.hp
        self.seen(p)
        super().heal(p, q, amount, name)
        if self.tracking and down and q.hp and getattr(q, "i", None) == self.probe["target"]:
            self.record_event("raised", p.i, name, q.hp)

    def aid_allies(self, p):
        # The same treatment logic for every retreat policy. After passage
        # the original landing procedure applies. Do not prepay a later turn.
        if p.i < 4 and p.awake and p.main and not self.finished and not self.committed_trip:
            group = [t for t in self.party[:4] if t.active]
            down = [q for q in group if not q.hp]
            if (
                len(down) == 1
                and not down[0].life.dead
                and severe(group)
                and visible(self, p, group)
                and any(e.awake and self.sight(p, e, 120) for e in self.live())
            ):
                q = down[0]
                # Keep the established multi-recipient and commander priority.
                chief = self.room.guards[0]
                other = not chief.hp and not chief.dead and self.command_reach(p, 60)
                mass = other or any(t.i >= 4 and not t.hp and self.sight(p, t, 60) for t in self.party)
                if (
                    not other
                    and not (mass and p.aid.mass is not None and p.bonus and p.slot(3))
                    and aid.remedy(self, p, q)
                ):
                    return
        # The inherited tiebreaker knows whose turn is still pending in
        # this round. Limit that shortcut to the shared-party control.
        if self.tendency == "shared":
            return super().aid_allies(p)
        pending = self.unplayed
        self.unplayed = frozenset()
        try:
            return super().aid_allies(p)
        finally:
            self.unplayed = pending

    def proposal(self, p):
        if self.tendency in ("first", "last", "stay"):
            return super().proposal(p)
        if not self.option(p):
            return None
        group = [t for t in self.party[:4] if t.active]
        down = [q for q in group if not q.hp]
        if len(down) >= 2:
            return super().proposal(p)
        if len(down) != 1 or not severe(group) or not visible(self, p, group):
            return None
        if not any(t.awake and self.sight(p, t, 120) for t in self.live()):
            return None
        q = down[0]
        # A forecast is relevant only if leaving is itself a live option.
        route = self.location(p, [t for t in group if not t.life.dead])
        if not route:
            return None
        window, offers = assess(self, p, q, group)
        local = any(observed_help(self, h, q) for h in group)
        go = self.tendency != "both" and leave(self.tendency, local, window)
        self.logbook["decisions"] += 1
        if self.probe is None:
            self.probe = self.logbook["probe"] = {
                "turn": self.tick - self.start,
                "actor": p.i,
                "target": q.i,
                "window": window,
                "local": local,
                "go": go,
                "offers": offers,
                "feet": route[1],
                "hp": [t.hp if t.active else -1 for t in self.party[:4]],
                "events": [],
            }
            self.tracking = True
        return super().proposal(p) if go else None

    def landing(self):
        self.record_event("exit")
        self.tracking = False
        return super().landing()

    def settle(self):
        # secure_station may resume a still active fight. No combat
        # prediction should take credit for a treatment after clearance.
        if self.finished != "lost-commander":
            self.tracking = False
        return super().settle()


def resolve(game, crew, hero, seed, panel, departure, policy, *, powers=None):
    require(policy in PLANS, "unknown treatment")
    parents = (powers, Timing) if powers else (Timing,)
    cls = type("Window", parents, {"tendency": policy})
    return portal.run(game, crew, hero, seed, panel, departure, TRIGGERS.get(policy, "first"), behaviour=cls)
