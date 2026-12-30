"""One real Fly cast, in an otherwise unchanged departure. No standing rule changes."""

from copy import deepcopy
from unittest.mock import patch

import execute

from strength.adventure.chain_catalog import require
from strength.adventure.rescue_targets import Casualty


class Limit(ValueError):
    """This route cannot be validated on the recorded map."""


def funding(caster, rank, payer):
    count = caster.slots[rank - 1]
    return count - int([caster.i, rank] == list(payer)) > 0


def help_line(p):
    return p.h.climbing or p.h.running, p.h.entry.seat.actor["Athletics"].modifier, p.i


class Flight(execute.Explicit):
    cast_at = None
    charging = None
    participants = ()
    eventlog = None

    def add(self, kind, *args):
        self.eventlog.append([self.tick, self.turn, kind, *args])

    def arrange(self):
        order = super().arrange()
        if not self.participants:
            return order
        caster = self.party[self.provider]
        start, contact, free = self.rendezvous
        rank = 2 + len(self.participants)
        require(
            self.source is None
            and self.cast_at is None
            and not caster.focus
            and caster.awake
            and not caster.silenced
            and not caster.rage
            and not caster.spent
            and "Fly" in caster.available
            and self.tool
            and funding(caster, rank, self.payer)
            and len(set(self.participants)) == len(self.participants)
            and rank in (3, 4),
            "unauthorized flight",
        )
        for k, p in enumerate(self.party):
            require(
                p.pos == start[k] and p.can_move and not p.life.prone and free[k] >= 0,
                "changed contact",
            )
            p.pos = list(contact[k])
        targets = [self.party[k] for k in self.participants]
        require(
            all(q.awake and self.sight(caster, q, 5) for q in targets),
            "willing at touch",
        )
        self.cast_at = self.tick
        before = list(caster.slots)
        require(caster.pay("Fly", rank) == rank and caster.spent, "invalid flight slot")
        self.add(
            "cast",
            caster.i,
            rank,
            list(self.participants),
            before,
            caster.slots[:],
            self.tool,
        )
        self.source = caster.i
        caster.focus = ("Fly", self.tick + 100)
        self.record["fly"] = 1
        for q in targets:
            q.flying = True
        for i, p in enumerate(self.party):
            p.pos = list(start[i])
        self.advance()
        return order

    def start_escape(self):
        ok = super().start_escape()
        if ok:
            old = self.line
            if self.redistribute and self.knot and self.party[old].flying:
                eligible = [p for p in self.party if not p.flying and p.awake]
                self.line = min(eligible, key=help_line).i if eligible else None
            self.add(
                "start",
                self.holding,
                self.second,
                list(self.queue),
                old,
                self.line,
                bool(self.knot),
            )
        else:
            self.add("notAcquired")
        return ok

    def roll(self, key, n=20):
        result = super().roll(key, n)
        if self.charging is not None:
            self.charging.append([key, n, result])
        if self.eventlog is not None and key.startswith("save/"):
            k = int(key.split("/")[1])
            self.add("die", k, result, self.aura(self.party[k]))
        return result

    def save(self, p, stat, dc, key, **kwargs):
        if not kwargs.get("con") or self.cast_at is None:
            return super().save(p, stat, dc, key, **kwargs)
        require(
            p.i == self.provider
            and self.source == p.i
            and p.hp
            and self.charging is None,
            "other concentration",
        )
        self.charging = []
        inside = [
            [h.i, list(h.pos), h.awake, self.sight(h, p)] for h in self.party if h.aura
        ]
        before = [p.stock["flash"], p.react, bool(p.inspired)]
        mod = p.saves[stat] - p.aura + self.aura(p)
        saved = super().save(p, stat, dc, key, **kwargs)
        self.add(
            "check",
            p.i,
            dc,
            key,
            bool(saved),
            self.charging,
            mod,
            before,
            [p.stock["flash"], p.react, bool(p.inspired)],
            list(p.pos),
            inside,
        )
        self.charging = None
        return saved

    def end_flight(self, cause):
        require(
            self.cast_at is not None and self.party[self.provider].focus[0] == "Fly",
            "no live flight",
        )
        self.source = None
        self.party[self.provider].focus = None
        self.add(
            "end",
            cause,
            [
                [i, list(self.party[i].pos), int(i in self.out)]
                for i in self.participants
            ],
        )
        falling = []
        for k in self.participants:
            p = self.party[k]
            p.flying = False
            if (
                not p.active
                or p.i in self.out
                or self.teleported
                or self.stats["arrived"]
            ):
                continue
            if 0 < p.pos[2] < 85:
                falling.append(p)
        for p in falling:
            self.drop(p)

    def drop(self, p):
        x, y, height = p.pos
        end = self.shaft[p.i]["steps"].index("rubble")
        ground = self.shaft[p.i]["cells"][end]
        below = [
            t
            for t in self.party
            if t is not p and t.active and t.pos[:2] == [x, 0] and t.pos[2] < height
        ]
        if y or ground != [x, 0, 0] or len(below) > 1 or (below and below[0].pos[2]):
            raise Limit("unpriced midair collision")
        if not p.hp and p.carry:
            raise Limit("unsettled fall with unconscious carrier")
        aid = next(
            (
                t
                for t in self.party
                if t.awake
                and t.react
                and not t.silenced
                and not t.rage
                and "Feather Fall" in t.available
                and t.slot(1)
                and self.sight(t, p, 60)
            ),
            None,
        )
        before = p.hp
        if aid:
            if height > 60:
                raise Limit("second falling round")
            level = aid.pay("Feather Fall", 1)
            require(level, "feather reaction")
            aid.react = False
            amount = 0
        else:
            level = 0
            amount = (
                self.rng.dice(f"lift/fall/{p.i}", height // 10, 6)
                if height >= 10
                else 0
            )
        p.path = end
        p.pos = list(ground)
        if below:
            # A forced landing can share an occupied floor square. No free step.
            q = below[0]
            fail = bool(
                amount
                and self.impact
                and not self.save(
                    q, 1, 15, f"lift/collision/{p.i}/{q.i}", important=True
                )
            )
            self.add("contact", p.i, q.i, amount, self.impact, fail)
            if fail:
                amount //= 2
                self.wound(q, amount, f"lift/landing/{p.i}/{q.i}", "fall")
                q.life.prone = True
                if not q.hp:
                    self.fall(q)
        if amount:
            hp = p.hp
            super().wound(p, amount, f"lift/fall/{p.i}", "fall")
            if hp > p.hp:
                p.life.prone = True
            if hp and not p.hp:
                self.fall(p)
        self.add("fall", p.i, height, before, p.hp, amount, aid.i if aid else -1, level)

    def wound(self, p, amount, key, kind):
        if self.eventlog is None:
            return super().wound(p, amount, key, kind)
        before = p.hp
        active = self.source == p.i and self.cast_at is not None
        if active:
            self.add("risk", p.i, before, key)
        super().wound(p, amount, key, kind)
        self.add("harm", p.i, before, p.hp, key, amount, active)
        if active and self.source is None:
            self.end_flight("incapacitated" if not p.hp else "save")

    def take(self, p):
        loose = self.loose
        point = list(self.dropped) if loose else None
        super().take(p)
        if loose and not self.loose:
            self.add("recoverPiece", p.i, point, list(p.pos))

    def fall(self, p):
        before = p.carry
        super().fall(p)
        if self.eventlog is not None:
            self.add("down", p.i, list(p.pos), before)

    def begin(self, p):
        was = p.life.dying
        old = [p.life.passed, p.life.failed]
        ok = super().begin(p)
        if was:
            self.add(
                "saveLife",
                p.i,
                old,
                [p.life.passed, p.life.failed],
                p.hp,
                p.life.stable,
                p.life.dead,
            )
        return ok

    def move(self, p):
        before = [list(p.pos), p.hp, p.flying, p.path, p.life.prone]
        super().move(p)
        if p.active and any(
            q is not p and q.active and list(q.pos) == list(p.pos) for q in self.party
        ):
            p.life.prone = True
            self.add("sharing", p.i)
        self.add(
            "move",
            p.i,
            before,
            [list(p.pos), p.hp, p.flying, p.path, p.life.prone],
            int(p.i in self.out),
        )
        if self.source is not None and all(k in self.out for k in self.participants):
            self.end_flight("landed")

    def deadline(self):
        # Base class records blast as direct harm after all Dex saves. Resolve
        # the concentration effect once, after the simultaneous impact.
        source = self.source
        damaged = []
        original = Casualty.harm

        def observe(life, n, *args, **kw):
            if source is not None and life is self.party[source].life:
                damaged.append([life.hp, n])
            return original(life, n, *args, **kw)

        with patch.object(Casualty, "harm", observe):
            super().deadline()
        if source is not None and damaged:
            require(len(damaged) == 1, "repeated blast")
            caster = self.party[source]
            before, damage = damaged[0]
            if damage:
                self.add("risk", source, before, f"lift/blast/{source}")
                ok = caster.hp and self.save(
                    caster,
                    2,
                    min(30, max(10, damage // 2)),
                    f"lift/blast/{source}/con",
                    con=True,
                    important=True,
                )
                self.add(
                    "harm",
                    source,
                    before,
                    caster.hp,
                    f"lift/blast/{source}",
                    damage,
                    True,
                )
                if not ok:
                    self.end_flight("incapacitated" if not caster.hp else "save")

    def finish_walk(self):
        if self.teleported and self.source is not None:
            self.end_flight("portal")
        super().finish_walk()
        self.add(
            "finish",
            self.second,
            self.holding,
            self.loose,
            sorted(self.out),
            self.steps["hours"],
            self.steps["water"],
            self.steps["food"],
        )


def run_one(common, request, pin, history, targets, rope=True, impact=True):
    captured = []

    def capture(obj):
        world = deepcopy(obj)
        world.eventlog = []
        world.impact = impact
        world.participants = tuple(targets)
        world.redistribute = rope
        captured.append(world)
        return world

    with patch.object(execute, "deepcopy", capture):
        result = execute.resolve(common, request, pin, history)
    (game,) = captured
    if game.source is not None:
        require(game.tick - game.cast_at < 100, "expired")
        game.add("stopActive")
    if game.cast_at is not None:
        require(
            all(
                z[0] - game.cast_at < 100
                for z in game.eventlog
                if z[2] in ("end", "check", "move", "start")
            ),
            "duration",
        )
    return dict(
        receipt=result,
        log=game.eventlog,
        terminal=[
            [
                p.i,
                p.hp,
                p.life.dead,
                p.life.stable,
                list(p.pos),
                p.stock["flash"],
                p.react,
                bool(p.inspired),
                p.stock["reroll"],
            ]
            for p in game.party
        ],
    )
