"""One rescuer's own clock in the L27/L28 test. No forecasts read a future roll."""

from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from .chain_catalog import require
from .choice_passage import Journey
from .egress_plan import decide, down_prices, forecast, kit, stair
from .grid_policy import choose, consistent
from .ironrot_grid import gap
from .rally_handoff import checked, rise
from .rally_response import Signal
from .timely_aid import methods


@dataclass(frozen=True)
class Policy:
    stage: int = 0
    leave: str = "hold"
    gate: str = "always"
    exposed: bool = False
    deadline: int = 9
    legacy: bool = False

    def __post_init__(self):
        require(
            self.stage in (0, 75, 80) and self.leave in ("hold", "safe", "risk") and self.deadline in (9, 10),
            "unknown route",
        )


def audit(m, key, case):
    x, z = key
    cells, prices, range_ = case
    require(cells == rise(x)[: (z - 70) // 5 + 2] and cells[-1] == (x, 0, z), "impossible rung")
    consistent(prices == [5] * (len(cells) - 1), "diagonal in vertical well")
    consistent(range_ == 85 - z, "height mismatch")


def boards():
    variants, past = checked()
    samples = {}
    for m in ("square", "alternating"):
        samples[m] = {}
        for x in (0, 5):
            for z in (75, 80):
                path = rise(x)[: (z - 70) // 5 + 2]
                samples[m][x, z] = (
                    path,
                    [gap(m, a, b) for a, b in pairwise(path)],
                    gap(m, path[-1], (x, 0, 85)),
                )
    new = choose(samples, audit)
    bad = {**past["quarantined"], **new["quarantined"]}
    return {m: path for m, path in variants.items() if m not in bad}, {
        "primary": "alternating" if bad else "square",
        "quarantined": bad,
    }


def pay_onward(p, cost):
    if cost > p.speed * (2 + int(p.h.entry.seat.swift)):
        return 0
    p.life.prone = False
    room = p.speed
    if cost > room and p.h.entry.seat.swift:
        p.bonus = False
        room += p.speed
    if cost > room:
        p.main = False
        room += p.speed
    return room


class Relief(Signal):
    rule_set = Policy()
    perch = False
    leaving = False
    committed = False

    def start_escape(self):
        self.exit = Counter()
        self.diary = []
        self.reactions = set()
        outcome = super().start_escape()
        if self.ready_below:
            h = self.party[self.observer]
            self.exit["initialHP"] = h.hp
            self.exit["hurt"] = int(h.hp * 2 <= h.life.maximum)
            self.exit["hadRope"] = int(self.knot)
            self.exit["climbSpeed"] = int(bool(h.h.climbing))
            self.exit["feather"] = int("Feather Fall" in h.available and any(h.slots))
            self.exit["slots"] = sum(h.slots)
            self.exit["startProne"] = int(h.life.prone)
            route = self.shaft[h.i]
            paid = tuple(
                c * (2 if t == "rubble" or t == "shaft" and not h.h.climbing else 1)
                for c, t in zip(route["costs"], route["steps"], strict=True)
            )
            # The short inner path is reserved for the posted responder.
            require(paid == down_prices(kit(h), route["start"][0]), "wrong vertical budget")
        return outcome

    def across(self, a, b):
        # An ally can pass through a lane without granting sight through
        # the ceiling. Compare open lips at a measured height on BOTH sides.
        lo, hi = sorted((a, b), key=lambda t: t[2])
        return lo[2] < 85 == hi[2] and hi[1] > 0

    def sight(self, p, q, limit=500):
        if (
            self.ready_below
            and not self.rule_set.legacy
            and len(p.pos) == len(q.pos) == 3
            and self.across(p.pos, q.pos)
        ):
            lo, hi = sorted((p, q), key=lambda t: t.pos[2])
            return bool(
                self.rule_set.exposed
                and lo.pos[1] == 0
                and lo.pos[2] >= 75
                and hi.pos[1] == 5
                and lo.active
                and hi.active
                and not lo.life.dead
                and not hi.life.dead
                and self.dist(p, q) <= limit
            )
        return super().sight(p, q, limit)

    def heard(self, source, volume, address):
        if not self.perch:
            return super().heard(source, volume, address)
        observer = self.party[self.observer]
        if self.saw_pass or not observer.awake or source.pos[2] != 85:
            return False
        distance = 85 - observer.pos[2] + max(abs(source.pos[0] - observer.pos[0]), abs(source.pos[1]))
        return distance <= self.rng.dice(f"relay/{address}", 2, 6) * volume

    def take(self, p):
        if (
            self.ready_below
            and not self.rule_set.legacy
            and self.loose
            and self.dropped is not None
            and self.across(p.pos, self.dropped)
        ):
            return
        super().take(p)

    def heal(self, p, q, amount, name):
        if self.ready_below and p.i == self.observer and q.i == self.lead and not q.hp and p.pos[2] < 85:
            self.exit["lowerAid"] += 1
            self.diary.append([self.turn, "below", list(p.pos), list(q.pos), name])
            require(self.sight(p, q, 60), "hidden casualty")
        super().heal(p, q, amount, name)

    def defenders(self):
        self.reactions.clear()
        if self.ready_below:
            h = self.party[self.observer]
            before = h.hp
            threat = any(self.sight(g, h, 10) for g in self.guards)
            if threat and h.awake:
                self.exit["windows"] += 1
                self.exit["afterCare"] += int(bool(self.track["rescued"]))
                self.exit["rungRisk"] += int(self.perch)
        super().defenders()
        if self.ready_below and h.hp < before:
            self.exit["hitRounds"] += 1
            self.exit["damage"] += before - h.hp
            self.diary.append([self.turn, "hit", before, h.hp])

    def fall(self, q):
        carried = bool(q.carry)
        super().fall(q)
        if not self.ready_below or not self.steps["acquired"]:
            return
        if q.i == self.observer:
            self.exit["dropped"] += 1
            self.diary.append([self.turn, "down", q.pos[2]])
        # Only the open-edge comparison adds guard attacks in the well.
        if not self.rule_set.exposed or q.pos[1] != 0 or not 0 < q.pos[2] < 85 or not q.active:
            return
        if q.i == self.observer:
            self.perch = False
            self.exit["fell"] += 1
        else:
            self.exit["leadFell"] += 1
        height = q.pos[2]
        if carried:
            self.dropped = (q.pos[0], 0, 0)
        helper = next(
            (
                a
                for a in self.party
                if a is not q
                and a.awake
                and a.react
                and "Feather Fall" in a.available
                and a.slot(1)
                and self.sight(a, q, 60)
            ),
            None,
        )
        if helper and not q.floating:
            require(helper.pay("Feather Fall", 1), "unpaid intervention")
            helper.react = False
            self.exit["caughtFall"] += 1
            q.floating = True
        if q.floating:
            end = max(0, height - 60)
            q.pending_landing = self.turn if end else None
        else:
            end = 0
            if not q.life.dead:
                q.life.harm(self.rng.dice(f"support/drop/{q.i}", height // 10, 6))
                q.life.prone = True
        self.place(q, end)

    def place(self, q, height):
        path = self.shaft[q.i]
        pt = [q.pos[0], 0, height]
        q.path = path["cells"].index(pt)
        q.pos = pt
        if self.occupied(q, pt):
            self.exit["forcedOverlap"] += 1
            q.life.prone = True

    def begin(self, p):
        started = getattr(p, "pending_landing", None)
        if started is not None and self.turn > started:
            self.place(p, 0)
            p.floating = False
            p.pending_landing = None
        if started == self.turn and p.hp:
            return False
        return super().begin(p)

    def move(self, p):
        if not self.ready_below or p.i != self.observer:
            return super().move(p)
        if self.exit["fell"]:
            return Journey.move(self, p)
        if (self.perch and self.saw_pass or self.leaving) and p.hp:
            self.perch = False
            self.leaving = True
            self.track["turned"] = self.turn
            return Journey.move(self, p)
        if self.perch and not p.hp:
            return Journey.move(self, p)
        super().move(p)

    def stage(self, p, z):
        require(self.turn < self.alarm and p.pos[2] == 70 and not self.perch, "wrong starting point")
        if not self.begin(p):
            return
        cost = stair(kit(p), z)
        path = self.shaft[p.i]
        dest = [path["start"][0], 0, z]
        self.exit["stageTry"] += 1
        # Do not use the shared rope while the collector may need it.
        if self.occupied(p, dest) or not pay_onward(p, cost):
            self.exit["noRoom"] += 1
            return
        check = p.h.entry.seat.actor["Athletics"]
        if max(check.floor, self.roll(f"support/stage/{p.i}")) + check.modifier < 12:
            self.exit["failedStage"] += 1
        else:
            p.pos = dest
            p.path = path["cells"].index(dest)
            self.perch = p.climbing = True
            self.exit["staged"] = 1
            self.diary.append([self.turn, "stage", z, cost])
        if p.main:
            p.main = False
            p.dodge = True

    def climb_from_rung(self, p, cost):
        require(self.perch and p.climbing and p.pos[2] < 85, "unsupported climb")
        if not self.begin(p) or not pay_onward(p, cost):
            return
        dest = self.landing(p)
        if dest is None:
            self.track["blocked"] += 1
            return
        self.perch = False
        p.pos = dest
        p.path = 0
        p.climbing = False
        q = self.party[self.lead]
        self.track["arrived"] = self.turn
        self.track["sawStanding"] = int(q.hp > 0)
        self.track["foundDead"] = int(q.life.dead)
        self.track["downBefore"] = int(self.track["down"] > 0)
        self.events.append((self.turn, "saw", int(q.hp > 0)))
        self.holding_line = False
        if self.line == p.i:
            self.line = None
        self.take(p)
        if q.life.dying or q.life.stable:
            self.track["sawDown"] = int(self.sight(p, q, 60))
            if self.track["sawDown"]:
                self.track["couldAct"] = int(
                    any(self.sight(p, q, r) for _, r in methods(p, current=True, main=p.main, bonus=p.bonus))
                )
                self.raise_one(p)
                self.track["firstLift"] = int(q.hp > 0)
        if p.main:
            p.main = False
            p.dodge = True

    def attend(self, p):
        if self.turn < self.alarm:
            if self.rule_set.stage:
                return self.stage(p, self.rule_set.stage)
            return super().attend(p)
        # The decision sees the cue and the responder's own body and tools,
        # not the collector's current condition or a sentinel turn.
        a = kit(p)
        decision = forecast(
            a, p.pos[2], p.pos[0], self.rule_set.deadline - self.turn + 1, line=self.holding_line
        )
        urgent = bool(self.call or self.noise and self.response == "distress")
        if not self.committed:
            self.exit.update(
                planned=1,
                now=int(decision.now),
                immediate=int(decision.protected),
                free=int(decision.grant),
                margin=decision.slack,
                spare=int(decision.slack >= 1),
                haveFeather=int(decision.feather_after),
                injured=int(decision.marginal),
                cue=int(urgent),
                decisionTurn=self.turn,
            )
            self.diary.append(
                [self.turn, "plan", decision.climb_cost, decision.left, decision.slack, int(urgent)]
            )
            self.committed = True
        if decide(decision, urgent=urgent, policy=self.rule_set.gate) == "return":
            self.exit["declined"] = 1
            self.leaving = True
            if self.perch:
                self.perch = False
                self.track["turned"] = self.turn
                return Journey.move(self, p)
            # Step onto the same L27 descent route, without a phantom pass.
            old = self.saw_pass
            self.saw_pass = True
            try:
                from .rally_handoff import Rescue

                Rescue.move(self, p)
            finally:
                self.saw_pass = old
            if not self.track["turned"]:
                self.leaving = False
            return
        if self.perch:
            self.climb_from_rung(p, decision.climb_cost)
        else:
            super().attend(p)
        if self.track["arrived"] != self.turn:
            return
        self.exit["up"] = 1
        self.exit["upTurn"] = self.turn
        self.exit["metDown"] = self.track["sawDown"]
        self.exit["first"] = self.track["firstLift"]
        self.diary.append([self.turn, "arrive", decision.climb_cost, self.track["sawDown"], int(p.dodge)])
        if self.rule_set.leave != "hold":
            self.leave_floor(p, decision.climb_cost)

    def opportunity(self, p, dest):
        # Only voluntary movement beyond actual reach while visible
        # triggers a reaction. Falling and losing sight alone do not.
        for j, g in enumerate(self.guards):
            if j in self.reactions or not self.sight(g, p, 10) or gap(self.mode, g.pos, dest) <= 10:
                continue
            self.reactions.add(j)
            self.exit["opportunity"] += 1
            key = f"support/oa/{j}/{p.i}"
            face = self.advantage(key + "/hit", False, p.dodge)
            ac = p.ac + 5 * p.shield
            score = face + 7
            score = self.contest(g, p, key, None, face, 20, score, face == 20 or face != 1 and score >= ac)
            if (
                face not in (1, 20)
                and score >= ac
                and p.react
                and not p.shield
                and self.spell(p, "Shield", 1)
            ):
                p.react = False
                p.shield = True
                self.exit["shield"] += 1
                ac += 5
            if face == 1 or face != 20 and score < ac:
                continue
            n = 4 if face == 20 else 2
            harm = self.rng.dice(key + "/fist", n, 6) + 4 + self.rng.dice(key + "/force", n, 6)
            if p.react and p.level("Rogue") >= 5:
                p.react = False
                harm //= 2
            elif p.react and p.level("Monk") >= 3:
                p.react = False
                harm = max(0, harm - self.roll(key + "/deflect", 10) - p.card.stats[1] - p.level("Monk"))
            self.wound(p, harm, key, "fist")
            self.exit["oaHit"] += 1
            if not p.hp:
                self.exit["oaDown"] += 1
                require(
                    p.pos[1] == 5 or (self.rule_set.exposed and p.pos[1] == 0 and 75 <= p.pos[2] < 85),
                    "unresolved falling position",
                )
                self.diary.append([self.turn, "interrupted", list(p.pos), j])
                self.fall(p)
                return False
        return True

    def leave_floor(self, p, ascent):
        # Reuse precisely the unspent movement. No second begin(), reaction
        # reset, fresh spell budget or second treatment in the same turn.
        q = self.party[self.lead]
        if not p.awake or (self.sight(p, q, 60) and not q.hp and not q.life.dead):
            self.exit["needsCare"] = 1
            return
        path = self.shaft[p.i]
        require(p.path == 0 and tuple(path["start"]) == tuple(p.pos), "lost route")
        speed = p.speed
        budget = speed * (1 + (ascent > speed) + (ascent > 2 * speed)) - ascent
        require(budget >= 0, "negative balance")
        self.exit["left"] = budget
        protection = p.dodge or (p.bonus and p.h.entry.seat.swift)
        if not protection and self.rule_set.leave != "risk":
            self.exit["noAction"] = 1
            return
        rope = self.knot and self.line in (None, p.i)
        need = 5 + (5 if p.h.climbing else 10)
        feather = bool("Feather Fall" in p.available and p.slot(1) and p.react and not p.silenced)
        if budget < need and not (feather and budget >= 5):
            self.exit["noMove"] = 1
            return
        if self.occupied(p, path["cells"][1]) or self.occupied(p, path["cells"][2]):
            self.exit["obstruction"] = 1
            return
        if protection:
            # The provisional Dodge was the unspent main action in
            # Rescue.attend. Replace it with Disengage, never take both.
            if p.dodge:
                p.dodge = False
            else:
                p.bonus = False
            self.exit["disengage"] += 1
        else:
            self.exit["exposedExit"] = 1
        self.exit["attemptLeave"] = 1
        if not protection and not self.opportunity(p, path["cells"][1]):
            return
        p.path = 1
        p.pos = path["cells"][1]
        budget -= 5
        # No check is granted by the upward climb. Use a free rope
        # or an independently funded descent. Do not reuse a spent slot.
        p.climbing = False
        if rope:
            self.line = p.i
        if feather and (not rope or budget < need - 5) and p.slot(1) and self.jump(p):
            self.exit["jump"] = 1
            self.exit["sameTurn"] = 1
            self.diary.append([self.turn, "feather", p.pos[2]])
            return
        if not rope:
            trial = p.h.entry.seat.actor["Athletics"]
            if max(trial.floor, self.roll(f"climb/wall/{p.i}")) + trial.modifier < 12:
                self.exit["failedReturn"] += 1
                return
            p.climbing = True
        while path["steps"][p.path] == "shaft" and budget > 0:
            speed = 5 if p.h.climbing else 10
            if budget < speed:
                break
            dest = path["cells"][p.path + 1]
            if self.occupied(p, dest):
                break
            if not protection and not self.opportunity(p, dest):
                return
            budget -= speed
            p.path += 1
            p.pos = dest
            if p.pos[2] == 0:
                break
        if p.pos[2] < 85:
            self.exit["sameTurn"] = 1
            self.diary.append([self.turn, "exit", p.pos[2], budget])
        elif self.line == p.i:
            self.line = None
