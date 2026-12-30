"""Immediate wall support. The encounter's normal saving throws and attacks stay in place."""

from dataclasses import astuple
from inspect import getsource
from textwrap import dedent

from lift import Flight
from recipient import Profile, decide

from strength.adventure import choice_passage
from strength.adventure.chain_catalog import require
from tools.adventure_assignment.flash import Window, options, pay, settle

ATTEMPTS = {
    "none": "",
    "flash": "F",
    "die": "B",
    "flashFirst": "FB",
    "dieFirst": "BF",
    "one": "BF",
    "extended": "FBT",
    "team": "FB",
    "teamBard": "BF",
    "teamOnce": "BF",
    "teamExtra": "FBT",
}


def die_size(level):
    require(level >= 1, "no bard")
    return 12 if level >= 15 else 10 if level >= 10 else 8 if level >= 5 else 6


def inventory(p):
    return [
        p.stock["flash"],
        bool(p.react),
        p.stock["wind"],
        list(p.inspired) if p.inspired else None,
        bool(p.heroic),
    ]


def nominate(g, runner):
    group = []
    for p in g.party:
        stat = p.h.entry.seat.actor["Athletics"]
        group.append(
            Profile(
                p.i,
                p.hp,
                p.life.maximum,
                p.speed,
                bool(p.h.entry.seat.swift),
                bool(p.h.running),
                bool(p.h.climbing),
                p.pos[1],
                stat.floor,
                stat.modifier,
                bool(p.inspired and g.moment() < p.inspired[1]),
            )
        )
    return [astuple(x) for x in group], decide(group, runner, 85)


def supported_movement():
    # Replace just the check, plus an observation at the point where the line
    # has actually been acquired or released. Fail closed if the old method moves.
    original = choice_passage.Journey.move
    text = dedent(getsource(original))
    for expected, changed in (
        (
            'if max(q.floor, self.roll(f"climb/wall/{p.i}")) + q.modifier < 12:',
            "if not self.wall(p,q):",
        ),
        (
            "rope = self.knot and p.i == self.line",
            "rope = self.knot and p.i == self.line\n    self.observed_line=(self.line,rope,p.path)",
        ),
    ):
        require(text.count(expected) == 1, "upstream movement changed")
        text = text.replace(expected, changed)
    scope = dict(original.__globals__)
    exec(compile(text, "<observed movement>", "exec"), scope)
    return scope["move"]


class Exit(Flight):
    def record_wall(self, kind, *data):
        self.add("line", kind, *data)

    def start_escape(self):
        ok = super().start_escape()
        if ok:
            old = self.line
            if self.knot and self.directive is not None:
                self.line = self.directive
            self.record_wall(
                "initial",
                old,
                self.line,
                bool(self.knot),
                [[p.i, p.hp, p.awake, list(p.pos)] for p in self.party],
                [inventory(p) for p in self.party],
            )
        return ok

    def event(self, who, name, target=None, value=1):
        if self.eventlog is not None and name in (
            "inspireSave",
            "turnedSave",
            "flash",
            "heroic",
            "indomitable",
            "valor",
            "cutting",
        ):
            self.record_wall(
                "other", name, who.i, getattr(target, "i", None), inventory(who)
            )
        return super().event(who, name, target, value)

    def wall(self, p, stat):
        i = p.i
        require(
            self.owner == i
            and p.awake
            and (not self.knot or self.line != i)
            and not p.flying
            and not p.ran
            and p.pos[2] == 85,
            "ineligible check",
        )
        key = f"climb/wall/{i}"
        face = self.roll(key)
        equipped = bool(p.carry or i == self.second)
        allowed = equipped or self.method_check.startswith("team")
        before = inventory(p)
        helpers = [
            [
                h.i,
                h.awake,
                h.react,
                h.stock["flash"],
                h.aid.flash,
                self.dist(h, p),
                h is p or self.sight(h, p, 30),
                list(h.pos),
            ]
            for h in self.party
            if h.aid.flash
        ]
        spent = []
        actual = face
        # This separate comparator uses only the immediately seen face.
        if (
            self.method_check in ("extended", "teamExtra")
            and allowed
            and p.heroic
            and face <= 7
        ):
            p.heroic = False
            actual = self.roll(key + "/heroic")
            spent.append(["reroll", i, face, actual])
        total = max(stat.floor, actual) + stat.modifier
        # Support decisions see a failure signal, never the margin or the next roll.
        for option in ATTEMPTS[self.method_check]:
            if (
                not allowed
                or total >= 12
                or (self.method_check in ("one", "teamOnce") and spent)
            ):
                break
            if option == "B" and p.inspired and self.moment() < p.inspired[1]:
                source, expires = p.inspired
                require(source != i and expires > self.tick, "foreign inspiration")
                n = die_size(self.party[source].level("Bard"))
                p.inspired = None
                value = self.roll(key + "/inspiration", n)
                total += value
                spent.append(["bard", source, n, value, expires])
            if option == "F":
                offers = options(
                    i,
                    (
                        Window(
                            h,
                            self.party[h].level("Artificer"),
                            active,
                            reaction,
                            charges,
                            bonus,
                            distance,
                            seen,
                        )
                        for h, active, reaction, charges, bonus, distance, seen, _ in helpers
                    ),
                    failed=True,
                )
                payment = pay(i, offers)
                if payment is not None:
                    source, after = payment
                    settle(self.party[source.actor], source, after)
                    total += source.bonus
                    spent.append(
                        [
                            "flash",
                            source.actor,
                            source.charges,
                            after.charges,
                            source.bonus,
                            source.distance,
                        ]
                    )
            if option == "T" and p.level("Fighter") >= 2 and p.stock["wind"]:
                value = self.roll(key + "/mind", 10)
                total += value
                if total >= 12:
                    p.debit("wind")
                spent.append(["mind", i, value, int(total >= 12)])
        self.record_wall(
            "wall",
            i,
            list(p.pos),
            equipped,
            stat.floor,
            stat.modifier,
            face,
            actual,
            helpers,
            before,
            spent,
            inventory(p),
            total,
            total >= 12,
        )
        return total >= 12

    def move(self, p):
        initial = self.line
        self.observed_line = None
        super().move(p)
        self.record_wall(
            "use", p.i, initial, self.line, self.observed_line, p.path, p.ran, p.flying
        )

    def finish_walk(self):
        super().finish_walk()
        self.record_wall("after", [inventory(p) for p in self.party])
