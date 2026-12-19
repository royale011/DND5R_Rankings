"""One continuous clock from the ascent through the return to Sigil.

The common first room, shutdown, recovery, slots and item owners are
carried forward. One unopposed walk is not an alternate combat victory.
"""

from .chain_catalog import require
from .choice_climb import Approach
from .ironrot_grid import gap
from .landro_return import Stream
from .social_actions import assign


class Turns:
    def __init__(self, seed):
        self.source = Stream(seed)
        self.round = 0

    def address(self, key):
        # The inherited two-turn rehearsal had one 'following' volley.
        # A longer fight must not recycle that same packet every round.
        return f"escape/{self.round}/{key}" if self.round > 1 else key

    def number(self, k, n):
        return self.source.number(self.address(k), n)

    def dice(self, k, count, n):
        return self.source.dice(self.address(k), count, n)


class Journey(Approach):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.rng = Turns(self.seed)
        self.out = set()
        self.dropped = None
        self.teleported = False

    def sight(self, p, q, limit=500):
        if not super().sight(p, q, limit):
            return False
        if len(p.pos) != 3 or len(q.pos) != 3:
            return True
        # The two vertical lanes have line of sight to one another.
        # Do not project an upstairs effect into a side corridor.
        return p.pos[2] == q.pos[2] or all(t.pos[0] in (0, 5) and t.pos[1] in (0, 5) for t in (p, q))

    def fall(self, q):
        if q.carry:
            self.dropped = tuple(q.pos)
        super().fall(q)

    def take(self, p):
        if self.loose and gap(self.mode, p.pos, self.dropped) <= 5:
            self.holding = p.i
            p.carry = True
            self.loose = False
            self.dropped = None
            self.stats["retrieved"] += 1

    def arrange(self):
        order = super().arrange()
        # The party can actually gather before removing the piece. If
        # advised of the shutdown, entrust the key to the first volunteer.
        if self.plan_name not in ("separate", "pooled") and order[0].i != self.second:
            self.gather()
            require(self.sight(order[0], self.party[self.second], 5), "no key handover")
            self.second = order[0].i
            self.steps["handoff"] = 1
            self.tick += 1
            for p, path in zip(self.party, self.shaft, strict=True):
                p.pos = path["start"]
        return order

    def start_escape(self):
        state = self.release_piece()
        if not state:
            return False
        require(state.held and state.alert and state.removed == self.tick, "impossible pickup")
        self.steps["acquired"] = 1
        self.steps["takenBy"] = 1 + self.holding
        for p in self.party:
            p.carry = p.i == self.holding and bool(p.hp)
            p.spent = False
            if not p.hp:
                if p.i == self.holding:
                    self.dropped = tuple(p.pos)
                self.fall(p)
            p.life.prone = not p.hp or not self.save(p, 1, 14, f"shake/{p.i}", important=True)
        require(not self.loose or self.dropped is not None, "unlocated piece")
        self.queue = self.turn_order()
        self.line = min(
            range(4),
            key=lambda j: (
                self.party[j].h.climbing or self.party[j].h.running,
                self.party[j].h.entry.seat.actor["Athletics"].modifier,
                j,
            ),
        )
        return True

    def begin(self, p):
        p.main = True
        p.reset()
        if p.life.dying:
            self.stats["saves"] += 1
            p.life.death_save(self.roll(f"save/{p.i}"), self.aura(p))
        if not p.awake:
            return False
        self.take(p)
        return True

    def casting(self, p):
        if not self.begin(p):
            return
        if p.life.prone:
            p.life.prone = False
        if self.send(p):
            return
        self.raise_one(p)
        if not self.send(p) and p.main:
            p.main = False
            p.dodge = True

    def jump(self, p):
        speed = 60
        last = self.shaft[p.i]["steps"].index("rubble")
        landing = self.shaft[p.i]["cells"][last]
        if self.occupied(p, landing):
            return False
        index = p.path + speed // 5
        loc = self.shaft[p.i]["cells"][index]
        if self.occupied(p, loc):
            return False
        helper = next(
            (
                t
                for t in self.party
                if t.awake
                and t.react
                and "Feather Fall" in t.available
                and t.slot(1)
                and self.sight(t, p, 60)
            ),
            None,
        )
        if not helper:
            return False
        require(helper.pay("Feather Fall", 1), "missing feather")
        helper.react = False
        p.path = index
        p.floating = True
        p.pos = loc
        self.steps["glide"] += 1
        return True

    def occupied(self, p, location):
        return any(h is not p and h.active and tuple(h.pos) == tuple(location) for h in self.party)

    def move(self, p):
        if not self.begin(p):
            return
        # At every hero turn first check actual rescue opportunities.
        if any(not t.hp and not t.life.dead and self.sight(p, t, 60) for t in self.party):
            self.raise_one(p)
        path = self.shaft[p.i]
        speed = p.speed
        spent = 0
        if p.life.prone:
            p.life.prone = False
            spent += speed // 2
        if p.floating:
            n = path["steps"].index("rubble")
            if self.occupied(p, path["cells"][n]):
                self.steps["blocked"] += 1
                return
            p.path = n
            p.floating = False
            p.pos = path["cells"][n]
        if p.flying:
            speed = max(60, speed)
        exposed = any(self.sight(g, p, 10) for g in self.guards)
        if exposed:
            if not p.main:
                return
            p.main = False
            self.steps["disengaged"] += 1
        if p.i == self.line and p.pos[2] == 0:
            self.line = None
        if self.line is not None and self.party[self.line].pos[2] == 0:
            self.line = None
        if self.knot and self.line is None and p.pos[2] == 85 and not p.flying:
            self.line = p.i
        rope = self.knot and p.i == self.line
        swift = p.bonus and p.h.entry.seat.swift
        if not p.flying and p.h.running and p.pos[2] == 85:
            # Vertical running cannot end unsupported in midair.
            floor = path["steps"].index("rubble")
            p.ran = sum(path["costs"][p.path : floor]) + spent <= speed * (
                1 + int(p.main) + int(swift)
            ) and not self.occupied(p, path["cells"][floor])
        # Keep action, bonus action and remaining movement separate.
        while p.path < len(path["steps"]):
            j = p.path
            step = path["steps"][j]
            if (
                step == "shaft"
                and not p.flying
                and p.pos[2] == 85
                and not p.ran
                and not p.climbing
                and not rope
            ):
                if self.jump(p):
                    return
                # XPHB Climbing uses movement. L18 requires a check, not
                # a second action after Disengage. A failed attempt stops
                # progress this turn. Keep the costly reading as a control.
                if self.plan_name == "costly":
                    if not p.main:
                        return
                    p.main = False
                self.steps["attemptClimb"] += 1
                q = p.h.entry.seat.actor["Athletics"]
                if max(q.floor, self.roll(f"climb/wall/{p.i}")) + q.modifier < 12:
                    return
                p.climbing = True

            def price(at):
                label = path["steps"][at]
                extra = not p.flying and (
                    label == "rubble" or label == "shaft" and not (p.ran or p.h.climbing)
                )
                return path["costs"][at] * (1 + int(extra))

            bill = price(j)
            n = j + 1
            while n < len(path["steps"]) and self.occupied(p, path["cells"][n]):
                if path["steps"][n] == "shaft" and not (p.flying or p.ran or p.climbing or rope):
                    return
                bill += price(n)
                n += 1
            room = speed * (1 + int(p.main) + int(swift))
            if spent + bill > room or self.occupied(p, path["cells"][n]):
                break
            if (
                spent + bill > speed
                and not p.flying
                and p.h.running
                and p.ran
                and n <= path["steps"].index("rubble")
            ):
                require(spent + bill <= room, "unsupported vertical run")
            spent += bill
            p.path = n
            p.pos = path["cells"][n]
            if p.path == len(path["steps"]):
                self.out.add(p.i)
                p.active = False
                self.steps["lastExit"] = self.turn
                break
        if spent > speed:
            if p.main:
                p.main = False
            else:
                require(swift, "unpaid Dash")
                p.bonus = False
            if spent > 2 * speed:
                require(swift, "unpaid third move")
                p.bonus = False

    def deadline(self):
        if self.teleported:
            return
        self.steps["left"] = len(self.out)
        self.steps["pieceOut"] = int(not self.loose and self.holding in self.out)
        if len(self.out) == 4:
            return
        blast = self.rng.dice("blast/amount", 18, 10)
        impacts = []
        for p in self.party:
            if p.active and not p.life.dead:
                saved = self.save(p, 1, 18, f"blast/{p.i}", important=True)
                harm = blast // 2 if saved else blast
                if p.h.evasion and p.awake:
                    harm = 0 if saved else harm // 2
                impacts.append((p, harm))
        for p, harm in impacts:
            self.steps["blast"] += 1
            before = p.hp
            if before and harm >= before and harm < before + p.life.maximum and p.stock["nine"]:
                p.debit("nine")
                harm = before - 1
            p.life.harm(harm)
            if before and not p.hp:
                self.fall(p)
        self.steps["stillInside"] = sum(p.active and not p.life.dead for p in self.party)

    def escape_run(self):
        limit = 10 if self.plan_name == "tenth" else 9
        try_inside = self.plan_name not in ("outside", "walk") and any(self.can_read(p) for p in self.party)
        # Choose the first plan before rolling attacks. If a cast fails,
        # the group begins physical withdrawal next round, not retroactively.
        for j in range(1, limit + 1):
            self.turn = self.rng.round = j
            self.tick += 1
            assembly = try_inside and j == 1
            for i in self.queue:
                self.owner = i
                for p in self.party:
                    p.spent = False
                if i == "defenders":
                    self.hit_first.clear()
                    self.defenders()
                elif i not in self.out and not self.party[i].life.dead:
                    if assembly:
                        self.casting(self.party[i])
                    else:
                        self.move(self.party[i])
                if self.stats["arrived"]:
                    self.teleported = True
                    self.steps.update(left=4, pieceOut=1, insideCast=1)
                    self.out = {0, 1, 2, 3}
                    return
                if len(self.out) == 4:
                    return
        return

    def after_shift(self):
        # Finish the current order, including death saves. A live
        # companion with permission can take the piece from a fallen carrier.
        for i, p in enumerate(self.party):
            p.pos = [5 * (i % 2), 5 * (i // 2), 0]
            p.active = True
        suffix = self.queue[self.queue.index(self.owner) + 1 :]
        for r in range(13):
            if not any(t.life.dying for t in self.party):
                break
            if r:
                self.tick += 1
                self.rng.round += 1
            for i in self.queue if r else suffix:
                if i == "defenders":
                    continue
                self.owner = i
                for t in self.party:
                    t.spent = False
                p = self.party[i]
                if p.life.dead:
                    continue
                if self.begin(p):
                    self.raise_one(p)
        require(not any(t.life.dying for t in self.party), "unsettled passengers")
        ready = [p for p in self.party if p.awake]
        if not ready:
            return False
        for index in ("holding", "second"):
            prior = getattr(self, index)
            if self.party[prior].awake:
                continue
            recipient = next((p for p in ready if self.dist(self.party[prior], p) <= 5), None)
            if not recipient:
                return False
            if index == "holding":
                self.party[prior].carry = False
                recipient.carry = True
            setattr(self, index, recipient.i)
            self.tick += 1
            self.steps["doorHandoff"] += 1
        return True

    def finish_walk(self):
        if not self.teleported:
            self.deadline()
        self.steps["allOut"] = int(len(self.out) == 4 and self.steps["pieceOut"])
        # The standing order is to regroup at the exit. An advance party
        # with both fragments can physically continue; report that branch
        # separately, without treating missing allies as safe.
        if not self.steps["pieceOut"]:
            return
        if self.second not in self.out:
            self.steps["missingSecond"] = 1
            return
        all_out = len(self.out) == 4
        if all_out and not self.teleported:
            require(all(p.awake or (p.hp and not p.active) for p in self.party), "unsettled exit")
            for p in self.party:
                p.active = True
            self.gather()
            if self.plan_name == "outside":
                self.tick += 1
                self.turn += 1
                self.rng.round = self.turn
                for i in self.queue:
                    if i == "defenders":
                        continue
                    self.owner = i
                    p = self.party[i]
                    p.main = True
                    if self.send(p):
                        break
        if self.stats["arrived"]:
            self.steps["atDoor"] = 1
            self.steps["fast"] = 1
            self.steps["directGate"] = 1
            if not self.after_shift():
                return
            present = [p for p in self.party if p.awake]
            self.steps["aidPending"] = 4 - len(present)
        else:
            # Try only a route for which food, water and known land access
            # are available. No invented eight-hour cut-off or new supplies.
            present = [self.party[i] for i in sorted(self.out)]
            require(all(p.hp and not p.life.dead for p in present), "invalid walking party")
            provisions = sum(i in self.out for i in self.bags[19:])
            skins = sum(i in self.out for i in self.bags[3:19])
            if min(provisions, skins // 2) < 2 * len(present):
                self.steps["missingStores"] = 1
                return
            crew = tuple(p.h.entry.seat.actor for p in present)
            guide, _ = assign(crew, ("Survival",))
            test = crew[guide]["Survival"]
            roll = min(self.rng.source.number(f"trail/{i}", 20) for i in (0, 1))
            leg = self.rng.source.dice("trail/time", 2, 4)
            hours = leg * (1 if max(test.floor, roll) + test.modifier >= 15 else 2)
            require(2 <= hours <= 16, "outside declared supply")
            days = 1 + int(hours > 8)
            self.steps.update(
                atDoor=1,
                hours=hours,
                fast=int(hours <= 8),
                secondDay=int(hours > 8),
                food=days * len(present),
                water=2 * days * len(present),
            )
            self.tick += 600 * (hours + int(hours > 8) * 16)
        present_ids = {p.i for p in present}
        require(
            not self.loose and self.party[self.holding].carry and {self.second, self.holding} <= present_ids,
            "missing fragment at the portal",
        )
        self.tick += 1
        self.steps.update(delivered=1, returned=int(len(present) == 4), crossed=len(present))
