"""The patrol first covers the courtyard withdrawal. Other deployments are comparisons."""

from collections import Counter
from copy import copy, deepcopy

from .chain_catalog import require
from .fort_access import examine
from .fort_map import between, shortest
from .fort_units import G, M
from .pyarados import TRAIL
from .relay_march import assemble
from .watch_cover import Cover
from .watch_signal import observe
from .watch_trail import Ambush

ORDERS = ("cover", "alone", "assist", "previous")
AIR = ("expired", "Omina", "Garos")


class Station(Cover):
    def attach(self, game, departure, order, flight):
        require(order in ORDERS and flight in AIR, "unsupported orders")
        self.duty = order
        self.flier = None if flight == "expired" else flight
        self.goods = deepcopy(game.goods)
        self.start_bottles = sum(self.goods.bottles)
        self.station.trail_alive = frozenset(
            TRAIL[j] for j, t in enumerate(game.men) if t.hp or t.life.stable
        )
        self.station.trail_dead = frozenset(TRAIL[j] for j, t in enumerate(game.men) if t.life.dead)
        self.patrol = {}
        self.escorts = []
        self.lines = {}
        self.leaving = set()
        # A nontraveller is a ledger entry, never an occupied cell.
        for q in self.party:
            if not q.active:
                q.size = 0
        self.commit()
        if order != "alone":
            view = copy(game)
            view.men = [copy(q) for q in game.men]
            for q in view.men:
                if q.i not in departure.patrol:
                    q.active = False
            self.escort(view)
        self.goods.informed = {
            i for i, name in self.patrol.items() if 4 + TRAIL.index(name) in game.goods.informed
        }
        self.lines = {p.i: p.pos[1] - 6 for p in self.escorts}
        require(
            not any(4 + TRAIL.index(k) in departure.reserved for k in self.patrol.values()),
            "watchman appeared twice",
        )
        self.prior = {p.i: ledger_summary(p) for p in self.party}
        self.audit()

    def rolls(self):
        # Only a creature that is present and rolls initiative may
        # recover Focus through Uncanny Metabolism. A PC keeping watch
        # back on the trail is not an additional initiative ticket.
        use = self.metabolism
        self.metabolism = False
        super().rolls()
        self.metabolism = use
        self.order = [t for t in self.order if not isinstance(t[2], int) or self.party[t[2]].active]
        for p in self.party[:4]:
            monk = p.level("Monk")
            if (
                use
                and p.active
                and p.hp
                and monk >= 2
                and p.stock["focus"] < monk
                and p.i not in self.recovered
            ):
                self.recovered.add(p.i)
                p.stock["focus"] = monk
                die = 10 if monk >= 11 else 8 if monk >= 5 else 6
                p.life.heal(monk + self.roll("metabolism/" + str(p.i), die))

    def attack(self, p, q, key, to_hit, *args, **kwargs):
        return super().attack(p, q, key, to_hit - 4 * int(getattr(p, "ordeal", False)), *args, **kwargs)

    def accessible(self, p, q, limit):
        return p.active and q.active and self.sight_at(p.pos, p.size, q.pos, q.size, limit)

    def turn_start(self, p):
        super().turn_start(p)
        p.handled = False

    def potion(self, p, q):
        if not (p.awake and p.bonus and (q.life.dying or q.life.stable)):
            return False
        if not self.sight(p, q, 5) or self.goods.holder(self, p, "potion") is None:
            return False
        self.goods.spend(self, p, "potion", q)
        p.bonus = False
        self.heal(p, q, self.total("station-bottle/" + str(q.i), 2, 4) + 2, "potion")
        self.record["dose"] += 1
        return True

    def aid_one(self, p, q, *, commander=False):
        if (
            not commander
            and p.bonus
            and not p.stock["lay"]
            and not (p.aid.heal is not None and (p.slot(1) or p.stock["slotless"]))
        ) and self.potion(p, q):
            return True
        return super().aid_one(p, q, commander=commander)

    def escape(self, p):
        # An escape check spends an action. Delay movement until
        # Disengage is available instead of granting two actions.
        if not (p.pinned or p.held):
            return False
        threat = p.pinned or next(iter(p.held))
        dc = 14 if p.pinned else p.held[threat]
        self.record["escapeCheck"] += 1
        if self.roll("guard-escape") + max(p.card.stats[:2]) >= dc:
            self.record["escape"] += 1
            if threat == p.pinned:
                p.pinned = None
            else:
                p.held.pop(threat)
        return True

    def field_state(self, p):
        friends = [q for q in self.party if q is not p and q.active and self.accessible(p, q, 60)]
        attacking = [q for q in self.live() if q.awake and self.sight(p, q, 60)]
        pressed = any(self.dist(p, q) <= q.reach for q in attacking)
        hurt = 2 * p.hp <= p.life.maximum
        outnumbered = bool(
            friends
            and sum(not q.awake for q in friends) * 2 > len(friends)
            and len(attacking) > sum(q.awake for q in friends)
        )
        return hurt, pressed, outnumbered

    def rear(self, p):
        if p.life.dying:
            p.life.death_save(self.roll("death"), self.aura(p))
        if not p.awake:
            return
        hurt, pressed, lost = self.field_state(p)
        if p.i not in self.leaving:
            reason = next(
                (
                    k
                    for k, flag in (
                        ("relieved", self.withdrawals == 3 or self.firstClear is not None),
                        ("wounded", hurt),
                        ("noAmmo", not p.stock["ammo"]),
                        ("overrun", lost and pressed),
                    )
                    if flag
                ),
                None,
            )
            if reason:
                self.leaving.add(p.i)
                self.record[reason] += 1
        if p.i in self.leaving and self.escape(p):
            return
        if not (pressed and p.i in self.leaving):
            if p.bonus:
                fallen = next(
                    (q for q in self.party if not q.hp and not q.life.dead and self.sight(p, q, 5)), None
                )
                if fallen:
                    self.potion(p, fallen)
            if Ambush.help_fallen(self, p):
                return
        if p.i not in self.leaving:
            for j in range(2):
                targets = [q for q in self.order_targets(p) if q.i in (M, *G)]
                if not targets:
                    return
                self.record["shot"] += 1
                Ambush.martial(self, p, targets[0], f"rear/{j}")
            return
        if p.busy:
            return
        bound = self.lines[p.i]
        if p.pos[1] > bound:
            occupied = tuple(sorted(t for q in self.present() if q != p for t in q.tiles))
            blocked = tuple(sorted(t for q in self.live() if q.awake for t in q.tiles))
            path = shortest(
                self.mode,
                p.pos,
                p.size,
                (p.pos[0], bound - 1),
                1,
                5,
                blocked,
                occupied,
                p.parity,
                self.path_limit,
                floor=self.floor,
            )
            self.walk(p, path, safe=True)
        if (
            p.hp
            and p.pos[1] <= bound
            and all(
                between(self.mode, p.pos, p.size, q.pos, q.size) > q.reach for q in self.live() if q.awake
            )
        ):
            self.record["departed"] += 1
            p.active = False
            self.note("covered", p.i, p.pos)

    def player_turn(self, p):
        if p.i < 4 or self.duty == "assist":
            return super(Cover, self).player_turn(p)
        if self.duty == "previous":
            return Cover.player_turn(self, p)
        return self.rear(p)

    def check_progress(self):
        super().check_progress()
        if not self.finished and not any(p.active and (p.hp or p.life.dying) for p in self.party):
            self.finished = "offsite"

    def release_roof(self):
        super().release_roof()
        self.note("air-left", 100 - self.committed.elapsed - self.tick + self.start)

    def assessment(self, subject):
        outcome = self.play()
        self.account()
        alive = any(t.awake for t in self.party[:4])
        extra = examine(self, outcome) if alive and outcome["clear"] and not outcome["met"] else Counter()
        joined = int(bool(alive and (outcome["allied"] or extra["force"])))
        self.goods.check()
        require(self.start_bottles - sum(self.goods.bottles) == self.record["dose"], "bottle count")
        data = Counter(
            {
                k: outcome[k]
                for k in (
                    "court",
                    "roof",
                    "clear",
                    "met",
                    "norUp",
                    "norDying",
                    "norDead",
                    "withdrawn",
                    "outAll",
                    "combatRounds",
                )
            }
        )
        data.update(
            {
                k: self.record[k]
                for k in (
                    "dose",
                    "escapeCheck",
                    "escape",
                    "departed",
                    "wounded",
                    "overrun",
                    "noAmmo",
                    "relieved",
                    "fly",
                    "shot",
                )
            }
        )
        data.update(
            joined=joined,
            force=extra["force"],
            window=int(outcome["stop"] == "window"),
            deployed=len(self.escorts),
            patrolLoss=sum(h.life.dead for h in self.escorts),
            casualties=sum(h.life.dead for h in self.party[:4]),
            newDeaths=sum(h.life.dead and not self.prior[h.i][1] for h in self.party[:4]),
            fighterDead=int(self.party[subject].life.dead),
            healthy=sum(h.awake for h in self.party[:4]),
            stablePC=sum(h.life.stable for h in self.party[:4]),
            dyingPC=sum(h.life.dying for h in self.party[:4]),
            slots=sum(len(h.used) - self.prior[h.i][2] for h in self.party[:4]),
            atRisk=int(self.roofAt is not None and self.committed.elapsed + self.roofAt - self.start < 100),
            stationed=sum(h.active for h in self.party[:4]),
            reserveUsed=int(self.record["dose"] > 0),
            stockEnd=sum(self.goods.bottles),
            ran=int(outcome["stop"] == "offsite"),
            reach=self.committed.range_ft,
        )
        require(
            data["patrolLoss"] + data["departed"] <= data["deployed"]
            and joined <= data["clear"] <= data["roof"] <= data["court"],
            "bad continuation",
        )
        for h in self.party[:4]:
            if not h.active:
                require(ledger_summary(h) == self.prior[h.i], "offsite action")
        return data


def ledger_summary(q):
    return (q.hp, q.life.dead, len(q.used), tuple(q.slots), tuple(sorted(q.stock.items())), q.life.stable)


def resume(
    g,
    crew,
    hero,
    seed,
    panel,
    departure,
    *,
    order="cover",
    terrain="hill",
    care="prayer",
    flight="expired",
    trace=False,
    controller=Station,
):
    actors, relief = assemble(g, departure, seed, care)
    time = g.tick + departure.rounds + relief.rounds
    route = observe(seed, terrain, progress=70, turns=time)
    f = controller(crew, seed, g.mode, panel, route, metabolism=True, trace=trace)
    f.party = actors
    f.attach(g, departure, order, flight)
    for p, prior in zip(f.party[:4], g.team, strict=True):
        if p.active and prior.focus and prior.focus[0] == "Spirit Guardians":
            remaining = prior.focus[3] - f.committed.elapsed
            if remaining > 0:
                p.focus = ("Spirit Guardians", prior.focus[1], (), f.start + remaining)
    data = f.assessment(hero)
    data.update(
        continued=1,
        four=int(len(departure.walking) == 4),
        partial=int(len(departure.walking) < 4),
        handoff=departure.handoff,
        watch=len(departure.reserved),
        mobilized=len(departure.walking),
        careTurns=relief.rounds,
        arrive=f.committed.elapsed,
        prayer=relief.count["prayer"],
        spentDice=relief.count["spentDice"],
        careSlots=relief.count["careSlots"],
    )
    return data, f
