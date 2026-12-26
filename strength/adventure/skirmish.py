"""Bounded melee contrast for the two matching 13th-level Rogue cards.

Observe the default action first. The alternative tries the same visible approach
and withdrawal on both cards. No scoring thresholds, offscreen hazards, reaction
pools or future rolls are inputs to those choices.
"""

from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.fort_map import between, neighbours, travel

if __package__:
    from . import protectors as features
else:
    import protectors as features

CUES = (
    "bow",
    "blade",
    "aim",
    "contact",
    "alone",
    "qualified",
    "overlap",
    "hit",
    "plain",
    "engage",
    "closeFeet",
    "slip",
    "leave",
    "dash",
    "saved",
    "withdraw",
    "backFeet",
    "stopped",
    "boundary",
    "threat",
)


def distance(g, pt, u):
    return between(g.mode, pt, 1, u.pos, u.size)


def plan(g, p, q, back, *, dash=False):
    """At most one speed in, then a few steps out of reach. Never spend a Dash in advance."""
    if p.size != 1 or not p.can_move or p.life.prone or p.busy or p.pace < 5:
        return None
    seen = [t for t in g.present() if t is not p and g.sight(p, t)]
    others = [t for t in seen if t is not q]
    dangers = [t for t in others if not t.card and t.awake]
    taken = {tile for u in seen for tile in u.tiles} | set(g.civilians)
    goal = max(q.reach + 5, 15) if back else 5
    budget = p.move + (p.pace if back and dash and p.bonus else 0)
    path = [p.pos]
    cost = 0
    parity = p.parity
    while cost + 5 <= budget:
        d = distance(g, path[-1], q)
        if d >= goal if back else d <= goal:
            break
        options = []
        for dest, _, _, swept in neighbours(path[-1], 1, g.floor):
            left = distance(g, dest, q)
            if (left <= d if back else left >= d) or not taken.isdisjoint(swept):
                continue
            if (
                dest in getattr(g, "risk_tiles", ())
                or any(
                    between(g.mode, dest, 1, t, 1) <= 10
                    for t in getattr(g, "found", ())
                )
                or not g.sight_at(p.pos, 1, dest, 1, 500)
            ):
                continue
            if not back and not g.sight_at(dest, 1, q.pos, q.size, 500):
                continue
            if any(
                distance(g, dest, u) <= u.reach
                or (not back and distance(g, p.pos, u) <= u.reach)
                for u in dangers
            ):
                continue
            inc, new = travel(g.mode, (path[-1], dest), 1, parity, floor=g.floor)
            if cost + inc > budget:
                continue
            crowded = sum(distance(g, dest, u) <= 5 for u in others)
            ally = min(
                (distance(g, dest, u) for u in others if u.card and u.awake), default=0
            )
            options.append(
                (inc, -left if back else left, ally if back else crowded, dest, new)
            )
        if not options:
            break
        inc, _, _, dest, parity = min(options)
        path.append(dest)
        cost += inc
    if back and (not cost or distance(g, path[-1], q) <= q.reach):
        return None
    if not back and distance(g, path[-1], q) > goal:
        return None
    return tuple(path), cost, parity


class Tracking(features.Features):
    def attack(self, p, q, key, *a, **kw):
        tool = kw.get("tool")
        if p.i != self.seat or not tool:
            return super().attack(p, q, key, *a, **kw)
        counts = self.handles()
        before = (self.record["aim"], p.sneak, counts["duel"])
        landed = super().attack(p, q, key, *a, **kw)
        counts["aim"] += self.record["aim"] - before[0]
        if landed:
            counts["hit"] += 1
            if not before[1] and p.sneak and before[2] == counts["duel"]:
                counts["plain"] += 1
                if self.duel:
                    counts["overlap"] += 1
        return landed

    def advantage(self, key, good=False, bad=False, faces=20):
        value = super().advantage(key, good, bad, faces)
        if self.frame and self.save_actor is None and key == self.frame[2] + "/hit":
            p, q, _, tool, _ = self.frame
            if p.i == self.seat and tool:
                c = self.handles()
                c["blade" if tool.limit == 5 else "bow"] += 1
                if self.dist(p, q) <= 5:
                    c["contact"] += 1
                    if not any(
                        v is not p and v is not q and self.dist(v, p) <= 5
                        for v in self.present()
                    ):
                        c["alone"] += 1
                        if self.duel and not p.sneak:
                            c["qualified"] += 1
        return value

    def step_back(self, p, q):
        if (
            not p.awake
            or not q.awake
            or not self.sight(p, q)
            or self.dist(p, q) > q.reach
        ):
            return
        c = self.handles()
        c["slip"] += 1
        # A missed melee swing also suffices. Other visible enemies still threaten.
        protected = (
            self.rule_name in ("footwork", "both")
            and q.i in self.passed
            and self.owner == p.i
        )
        other = any(
            u is not q and u.awake and self.sight(p, u, u.reach) for u in self.live()
        )
        safe = not protected or other
        path = plan(self, p, q, True, dash=not safe)
        if not path:
            return
        if safe:
            if not p.bonus or path[1] > p.move:
                return
            p.bonus = False
            c["leave"] += 1
        elif path[1] > p.move:
            require(p.bonus and path[1] <= p.pace + p.move, "overdrawn Dash")
            p.bonus = False
            p.move += p.pace
            c["dash"] += 1
        elif p.bonus:
            c["saved"] += 1
        before = p.move
        self.walk(p, path, safe=safe)
        c["backFeet"] += before - p.move
        if self.dist(p, q) > q.reach and p.awake:
            c["withdraw"] += 1
        if p.pos != path[0][-1]:
            c["stopped"] += 1

    def strike(self, p, key):
        if (
            not self.approach_rogue
            or self.owner != self.seat
            or p.i != self.seat
            or key != "attack/0"
            or not p.awake
        ):
            return super().strike(p, key)
        options = self.order_targets(p)
        if not options:
            return False
        q = min(options, key=lambda t: self.dist(p, t))
        path = plan(self, p, q, False)
        if path is None:
            return super().strike(p, key)
        c = self.handles()
        before = p.move
        c["engage"] += 1
        self.walk(p, path)
        c["closeFeet"] += before - p.move
        if not p.awake:
            return False
        if p.pos != path[0][-1] or not q.hp or not self.sight(p, q, 5):
            c["boundary"] += 1
            return super().strike(p, key)
        require(
            p.probe == "aim" and p.card.attacks == 1, "unexpected kit or multiattack"
        )
        old = p.probe
        try:
            p.probe = "legacy"
            self.weapon(p, q, p.card.close, key)
        finally:
            p.probe = old
        self.step_back(p, q)
        return True

    def opportunity(self, p, q):
        if q.i == self.seat and self.owner == q.i:
            self.handles()["threat"] += 1
        return super().opportunity(p, q)


@contextmanager
def trial(approach, parent):
    class Runner(Tracking):
        pass

    Runner.approach_rogue = approach
    normal = features.legal

    def legal(tag, card):
        if not parent:
            return normal(tag, card)
        require(
            tag == "swash"
            and card.training == (("Rogue", 13),)
            and card.school == ""
            and card.close.name == "Shortsword"
            and card.far.name == "Shortbow",
            "wrong parent",
        )

    with (
        patch.object(features, "Features", Runner),
        patch.object(features, "legal", legal),
    ):
        yield
