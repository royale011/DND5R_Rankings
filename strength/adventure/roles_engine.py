"""A bounded common L28 checkpoint. Nothing here presumes a fresh party reached it."""

from collections import Counter
from dataclasses import dataclass
from math import ceil
from types import SimpleNamespace

from .chain_catalog import require
from .fort_aid import Aid
from .ironrot_grid import gap
from .landro import Engine, act
from .landro_return import Opening, Stream, tie
from .relay_profile import key
from .roles_defence import Defence
from .roles_exit import descend, feather, ledge
from .roles_loadout import Member, uses


@dataclass(frozen=True)
class Plan:
    mouth: bool = False
    upgrade: bool = False
    transfer: bool = False
    spent: bool = False
    high: bool = False
    force: bool = False
    care: bool = True


PLANS = {
    "print": Plan(),
    "stop": Plan(care=False),
    "stopModern": Plan(upgrade=True, care=False),
    "modern": Plan(upgrade=True),
    "mouth": Plan(mouth=True),
    "modernMouth": Plan(mouth=True, upgrade=True),
    "noMagic": Plan(mouth=True, spent=True),
    "deep": Plan(mouth=True, high=True, force=True),
    "id": Plan(mouth=True, transfer=True),
    "mouthFirst": Plan(mouth=True, force=True),
}


class Traveller(Member):
    def prepare(self, spent):
        self.h = self.aid.hand
        self.climbing = self.ran = self.flying = self.end_drop = self.floating = self.ring = False
        self.path = 0
        self.life.hp = ceil(self.life.maximum / 2)
        self.prone = False
        if spent:
            self.used.extend(("prior", i) for i, n in enumerate(self.slots, 1) for _ in range(n))
            self.slots = [0] * len(self.slots)
            self.pact_left = 0
        self.spent = False
        self.prior = len(self.used)
        self.check()


class Room(Defence, Aid):
    frame = None
    log = None

    def __init__(self, cards, forms, cost, mode, seed, paths, plan):
        self.rng = Stream(seed)
        self.mode = mode
        self.plan = plan
        self.shaft, self.mouth = paths[0], paths[1]["30" if plan.high else "15"]
        self.party = []
        self.tick = 0
        self.record = Counter()
        self.enemy = {}
        self.budget = 9
        for i, h in enumerate(cards):
            p = Traveller(i, self.shaft[i]["start"], h, cost[key(h)], forms[i])
            p.prepare(plan.spent)
            self.party.append(p)
        self.knot = False
        self.holding = None
        self.picked = False
        self.loose = False
        self.source = None

    def total(self, key, n, faces):
        return self.rng.dice(f"care/{self.owner}/{key}", n, faces)

    def roll(self, key, n=20):
        return self.rng.number(f"care/{self.owner}/{key}" if key in ("medicine", "hands") else key, n)

    def moment(self):
        return self.tick

    def shouted(self, p):
        return False

    def dist(self, p, q):
        return gap(self.mode, p.pos, q.pos)

    def sight(self, p, q, limit=500):
        return p.active and q.active and not p.life.dead and not q.life.dead and self.dist(p, q) <= limit

    def spell(self, p, name, rank):
        if not p.hp:
            return 0
        return p.pay(name, rank)

    def advance(self):
        self.tick += 1
        for p in self.party:
            p.spent = False
            p.react = True
            p.shield = False

    def wound(self, p, harm, key, kind):
        value = self.mitigate(p, harm, kind, key)
        if value >= p.hp and p.hp and value < p.hp + p.life.maximum and p.stock["nine"]:
            p.debit("nine")
            value = p.hp - 1
        p.life.harm(value)
        if (
            p.i == self.source
            and value
            and (
                not p.hp
                or not self.save(p, 2, min(30, max(10, value // 2)), key + "/con", con=True, important=True)
            )
        ):
            self.source = None
            self.record["lostFly"] += 1

    def arrange(self):
        # The decision is taken while the group is together, warned and
        # touching. Existing preparation and genuine costs still apply.
        self.knot, n = tie(self.party, 85, Opening(), self.rng)
        self.tick += n
        if self.plan.mouth:
            for p in self.party:
                if self.spell(p, "Fly", 6):
                    self.source = p.i
                    self.record["fly"] = 1
                    self.advance()
                    break
        order = sorted(self.party, key=lambda p: (-(p.saves[4] - p.aura + self.aura(p)), -p.hp))
        for bard in self.party:
            if not bard.stock["inspire"]:
                continue
            receiver = next(
                (t for t in order if t is not bard and not t.inspired and self.sight(t, bard, 60)), None
            )
            if receiver:
                bard.debit("inspire")
                receiver.inspired = (bard.i, self.tick + 600)
                self.advance()
        return order

    def release_piece(self):
        order = self.arrange()
        state = Engine(has_crystal=self.plan.transfer, consent=self.plan.transfer)
        if self.plan.transfer:
            state, _ = act(state, self.tick, "transfer")
            self.holding = order[0].i
            self.loose = True
            return state
        candidates = [
            p
            for p in self.party
            if p.h.entry.casting is not None and "Dispel Magic" in p.available and p.slot(3)
        ]
        if candidates:
            p = min(candidates, key=lambda p: (p.slot(3), -p.h.entry.casting, p.i))
            slot = self.spell(p, "Dispel Magic", 3)
            self.record["dispel"] = 1
            state, _ = act(
                state,
                self.tick,
                "dispel",
                slot=slot,
                check=self.roll("dispel/" + str(p.i)) + p.h.entry.casting,
            )
            self.advance()
        for p in order:
            if state.suppress_until is not None and self.tick < state.suppress_until:
                state, _ = act(state, self.tick, "touch")
            else:
                ok = self.save(p, 4, 15, f"touch/{p.i}", important=True)
                state, harm = act(
                    state,
                    self.tick,
                    "touch",
                    check=15 if ok else 14,
                    damage=self.rng.dice(f"psychic/{p.i}", 2, 10),
                )
                self.wound(p, harm, f"shock/{p.i}", "psychic")
                self.record["touched"] += 1
            if state.held:
                self.holding = p.i
                self.loose = not p.hp
                self.picked = True
                return state
            if not p.hp:
                self.record["interrupted"] = 1
                return None
            self.advance()
        return None

    def volley(self, p):
        # Same pressure control as the previous L28 study. Each defender
        # is already five feet from its target. No initiative claim.
        guard = SimpleNamespace(
            i=f"sentinel/{p.i}",
            pos=self.shaft[p.i]["guard"],
            card=None,
            active=True,
            life=SimpleNamespace(dead=False),
        )
        require(self.dist(guard, p) == 5, "not in reach")
        first_hit = False
        for k in range(2):
            if not p.hp:
                break
            key = f"sentinel/{p.i}/{k}"
            bad = k == 1 and uses(p, "Hunter") and first_hit
            face = self.advantage(key + "/hit", p.prone, bad)
            ac = p.ac + 5 * p.shield
            total = face + 7
            hit = face == 20 or face != 1 and total >= ac
            total = self.contest(guard, p, key, None, face, 20, total, hit)
            hit = face == 20 or face != 1 and total >= ac
            if hit and p.react and not p.shield and self.spell(p, "Shield", 1):
                p.react = False
                p.shield = True
                hit = face == 20 or total >= ac + 5
                self.record["shield"] += 1
            if k == 0:
                first_hit = hit
            if not hit:
                continue
            dice = 4 if face == 20 else 2
            value = self.rng.dice(key + "/fist", dice, 6) + 4
            if self.plan.upgrade:
                value += self.rng.dice(key + "/force", dice, 6)
            if p.react and p.level("Rogue") >= 5:
                p.react = False
                value //= 2
                self.record["dodge"] += 1
            elif p.react and p.level("Monk") >= 3:
                p.react = False
                value = max(0, value - self.roll(key + "/deflect", 10) - p.card.stats[1] - p.level("Monk"))
                self.record["deflect"] += 1
            self.wound(p, value, key, "fist")

    def alarm(self, state):
        require(state.alert and state.removed is not None, "trigger")
        for p in self.party:
            p.prone = not p.hp or not self.save(p, 1, 14, f"shake/{p.i}", important=True)
        for p in self.party:
            self.volley(p)
        who = self.holding
        p = self.party[who]
        p.carry = state.held and bool(p.hp)
        self.loose = not p.carry
        for q in self.party:
            if q is not p:
                q.carry = False
        if self.loose and all(q.hp for q in self.party):
            # On transfer the piece is on the dais. If it was actually
            # dropped, recovery also requires reaching the holder's cell.
            eligible = [q for q in self.party if q.hp and (not state.held or self.dist(q, p) <= 5)]
            if eligible:
                owner = eligible[0]
                owner.carry = True
                self.holding = owner.i
                self.picked = True
                self.loose = False
                self.record["recovered"] = int(state.held)
        require(sum(p.carry for p in self.party) == int(not self.loose), "piece duplicated")
        for p in self.party:
            p.boot = self.source is None and p.h.wings
            p.flying = self.source is not None or p.boot
            p.shield = False
            p.spent = False
            p.react = True

    def notify(self, *args):
        # No further monster decisions during this fixed one-volley comparison.
        pass

    def rescue(self):
        # No extra initiative. One actual round of care costs the party one
        # full round of movement, even if the first person gets everyone up.
        self.budget -= 1
        self.tick += 1
        for p in self.party:
            self.owner = p.i
            p.reset()
            p.main = True
            for q in self.party:
                q.spent = False
            if p.life.dying:
                p.life.death_save(self.roll(f"death/{p.i}"), self.aura(p))
            if not p.awake:
                continue
            down = sorted(
                (q for q in self.party if not q.hp and not q.life.dead),
                key=lambda q: (not q.life.dying, self.dist(p, q), q.i),
            )
            for q in down:
                if self.aid_one(p, q):
                    if q.hp:
                        self.record["raisedDuringAid"] += 1
                    break
        if all(p.hp for p in self.party):
            self.record["backOnFeet"] = 1
            if self.loose:
                self.party[self.holding].carry = True
                self.picked = True
                self.loose = False
        for p in self.party:
            p.flying = self.source is not None or p.h.wings
            p.boot = self.source is None and p.h.wings
            p.spent = False

    def escape(self):
        air = all(p.flying for p in self.party)
        can_use = self.plan.mouth and (air or (self.knot and feather(self.party)))
        # Commit only to the declared route. In the usage control, reserve
        # the mouth for parties that can fly; a known rope is still usable.
        if can_use and all(p.hp for p in self.party) and (self.plan.force or air or not self.knot):
            self.record["mouth"] = 1
            out, n, jumps, idx = ledge(
                self.party,
                self.mouth,
                self.mode,
                air=air,
                rope=self.knot,
                who=self.holding,
                loose=self.loose,
                turns=self.budget,
            )
            self.record["jumps"] = jumps
            coords = [self.mouth[i]["cells"][j] for i, j in enumerate(idx)]
        else:
            # A missing carrier and a dropped item must not grant recovery
            # at the wrong location. The adjacent pickup was resolved above.
            out, n = descend(
                self.party, self.shaft, self.rng, self.knot, self.holding, False, turns=self.budget
            )
            coords = [self.shaft[p.i]["cells"][p.path] for p in self.party]
        for p in self.party:
            p.pos = coords[p.i]
            p.active = p.i not in out
        self.record["turns"] = n
        self.record["outside"] = len(out)
        self.record["rodOut"] = int(any(p.carry and p.i in out for p in self.party))
        self.record["allOut"] = int(self.record["rodOut"] and len(out) == 4)
        return out

    def explode(self, out):
        # End of the previously declared nine full turns. The tenth
        # boundary and any rescues are separate questions. Only conscious,
        # still-inside saves are resolved in this snapshot.
        if len(out) == 4:
            return
        damage = self.rng.dice("blast", 18, 10)
        self.advance()
        hits = []
        for p in self.party:
            if not p.active:
                continue
            if not p.hp:
                self.record["unknown"] += 1
                continue
            success = self.save(p, 1, 18, f"blast/{p.i}", important=True)
            hits.append(
                (
                    p,
                    damage // (2 if success else 1) // (2 if p.h.evasion else 1)
                    if not (p.h.evasion and success)
                    else 0,
                )
            )
        for p, n in hits:
            self.record["blast"] += 1
            # Positions in different rooms do not establish sight. No
            # projected mitigation through ceilings.
            if n >= p.hp and n < p.hp + p.life.maximum and p.stock["nine"]:
                p.debit("nine")
                n = p.hp - 1
            p.life.harm(n)
            self.record["blastDown"] += int(not p.hp)

    def play(self):
        state = self.release_piece()
        if state:
            self.alarm(state)
            self.record["guardDown"] = sum(not p.hp for p in self.party)
            if self.record["guardDown"] and self.plan.care:
                self.rescue()
            if all(p.hp for p in self.party):
                out = self.escape()
                self.explode(out)
            else:
                self.record["rescuePending"] = 1
        self.record.update(trigger=int(bool(state)), collected=int(self.picked))
        for q in self.party:
            self.record["slots"] += len(q.used) - q.prior
            q.check()
        require(
            self.record["allOut"]
            <= self.record["rodOut"]
            <= self.record["collected"]
            <= self.record["trigger"],
            "wrong objective order",
        )
        return self.record
