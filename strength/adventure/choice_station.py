"""Keep the remnant on the road, cover at the fort, and the final handoff distinct."""

import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from . import choice_people as people
from . import relay_march, secure_portal
from . import timely_station as timing
from . import timely_trials as base
from .chain_catalog import require
from .fort_access import test_force as force_lock
from .fort_access import test_ray as open_by_magic
from .fort_map import STONE, shortest
from .fort_units import G
from .station_trials import dispatch

PRAYER = "Prayer of Healing"
AURA = "Aura of Vitality"
CAGE = "Forcecage"
SCENARIOS = ("ordinary", "ten", "ruby")
FIELDS = (
    "patrol",
    "arrived",
    "clear",
    "alliance",
    "delivery",
    "safe",
    "dead",
    "home",
    "spell",
    "scroll",
    "slots",
    "focalCast",
    "courier",
    "pickup",
    "carryRounds",
    "direct",
    "lock",
    "ray",
    "nor",
    "rounds",
    "window",
    "prayer",
    "aura",
    "restored",
    "focus",
    "dice",
    "wall",
    "dust",
    "cost7",
    "sponsored",
)
STANDARD = relay_march.Rest.treat


def serve(service, original, payments, allow):
    # The same muster and Divine Intervention policies for both parties.
    # Charging 100 rounds is conditional on a known quiet break.
    def injured():
        return [q for q in service.crew if 2 * q.hp <= q.life.maximum]

    priest = any(q.divine and q.level("Cleric") == 13 for q in service.crew)
    if not allow or not injured() or priest:
        return STANDARD(service, original)
    caster = next(
        (
            p
            for p in service.crew
            if p.awake
            and PRAYER in p.available
            and not p.rage
            and not p.silenced
            and not p.focus
            and 2 <= p.slot(2) <= 3
        ),
        None,
    )
    if caster is not None:
        require(not service.targets and not service.used_by and len(service.crew) <= 4, "second benefit")
        service.used_by.add(caster.i)
        service.rounds += 100
        require(caster.pay(PRAYER, 2) in (2, 3), "unpaid long cast")
        amount = service.rng.dice("choice/prayer", 2, 8)
        for q in service.crew:
            service.heal(q, amount)
            service.rest(q)
        caster.spent = False
        payments["prayer"] += 1
    elif any(injured()):
        caster = next(
            (
                p
                for p in service.crew
                if p.awake
                and AURA in p.available
                and not p.focus
                and not p.rage
                and not p.silenced
                and p.slot(3) == 3
            ),
            None,
        )
        if caster:
            require(caster.pay(AURA, 3) == 3, "unpaid aura")
            payments["aura"] += 1
            for j in range(10):
                hurt = [q for q in service.crew if q.hp < q.life.maximum]
                if not hurt:
                    break
                q = min(hurt, key=lambda t: (t.hp / t.life.maximum, t.i))
                service.heal(q, service.rng.dice(f"choice/aura/{j}", 2, 6))
                service.rounds += 1
            caster.spent = False
    payments.update(
        restored=service.count["restoredHP"], focus=service.count["focus"], dice=service.count["spentDice"]
    )
    return STANDARD(service, original)


def approach(game, p, start, goal):
    result = shortest(game.mode, start, 1, goal, 1, 5, limit=game.path_limit, floor=game.floor)
    if not result or not game.sight_at(result[0][-1], 1, goal, 1, 5):
        return None
    # A conservative unopposed walking cost. No Dash and no falling back
    # into a location from another branch of the trial.
    cost = 0
    from .fort_map import travel

    for a, b in zip(result[0], result[0][1:]):
        # One step per turn is always affordable on this clear board.
        require(travel(game.mode, (a, b), floor=game.floor)[0] <= p.speed, "impassable step")
        cost += 1
    return result[0][-1], cost


def retrieve(game):
    # Only after the last hostile is gone. An absent original recipient
    # requires an actually reachable pack. Keep the stone out of conjured hands.
    owner = game.party[game.keeper]
    require(owner.active and owner.vanish is None, "absent courier")
    alternatives = []
    for h in game.party[:4]:
        if not h.awake or not h.can_move:
            continue
        first = (h.pos, 0) if h is owner else approach(game, h, h.pos, owner.pos)
        if first is None:
            continue
        onward = approach(game, h, first[0], STONE)
        if onward is None:
            continue
        turns = first[1] + onward[1] + int(h.life.prone) + int(h is not owner) + 1
        alternatives.append((int(h is not owner), turns, h.i))
    return min(alternatives) if alternatives else None


class Delivery(timing.Timing):
    tendency = "standard"

    def attach(self, g, departure, order, flight):
        self.keeper = departure.courier
        require(self.keeper in departure.walking, "missing courier")
        super().attach(g, departure, order, flight)
        self.logbook["courier"] = self.keeper + 1

    def offense(self, p, targets):
        # Sensitivity only: the client supplied one portion of consumed dust
        # to the original representative. No personal purchase or free item
        # in any ordinary run. The observed first rank of foes is exposed.
        if (
            p.i == self.subject
            and self.supply
            and not self.logbook["dust"]
            and not p.rage
            and not p.silenced
            and not p.focus
            and p.awake
            and not self.force
            and CAGE in p.available
            and p.slot(7)
            and sum(t.awake for t in targets) >= 2
        ):
            foe = next(
                (t for t in targets if t.i in G and t.awake and self.sight(p, t, 100) and t.size == 2), None
            )
            if foe:
                self.logbook["sponsored"] = 1
                charge = self.cast(p, CAGE, 7, "choice/contain")
                require(charge in (7, -1), "unpaid containment")
                if charge == 7:
                    self.logbook["dust"] = 1
                    # The map control assumes the immobilized large body
                    # fits exactly in the ten-foot solid box. These two
                    # targets have no teleport. Use the existing single
                    # barrier physics. Release is still needed to clear S1.
                    self.set_focus(p, "Wall of Force", charge, [foe], 600)
                    self.force = foe.i
                    self.free(foe)
                return True
        return super().offense(p, targets)

    def assessment(self, subject):
        self.subject = subject
        outcome = self.play()
        self.account()
        self.goods.check()
        book = self.logbook
        book.update(
            clear=outcome["clear"],
            nor=int(bool(self.soldiers[0].hp)),
            rounds=self.record["combatRounds"],
            window=int(self.finished == "window"),
        )
        if not book["clear"] or not self.soldiers[0].hp or not any(q.awake for q in self.party[:4]):
            return Counter()
        met = bool(outcome["met"])
        if met:
            book["direct"] = 1
        elif (
            self.room.gate.blocked
            and not any(q.life.dying for q in self.party)
            and not any(q.dying for q in self.soldiers)
        ):
            options = []
            for p in self.party[:4]:
                if p.awake and p.can_move:
                    step = approach(self, p, p.pos, STONE)
                    if step:
                        options.append((p, step[1] + int(p.life.prone)))
            self.owner = "access"
            _, success, _ = force_lock(self, options)
            if success:
                book["lock"] = 1
                met = True
            elif self.allow_magic:
                # Only pay for Disintegrate if the physical attempts actually
                # failed. In particular do not spend it for an unchosen branch.
                rank, _ = open_by_magic(options)
                book["ray"] = rank
                met = bool(rank)
        if not met:
            return Counter()
        message = self.station.report(met=True, stone=False, offered=False)
        if message["state"] != "allied":
            return Counter()
        book["alliance"] = 1
        route = retrieve(self)
        if route is None:
            return Counter()
        change, turns, holder = route
        final = self.station.report(met=True, stone=True, offered=True)
        require(final["handed"] and self.party[holder].awake, "false handoff")
        book.update(pickup=change, carryRounds=turns, delivery=1)
        return Counter(joined=1)


def finish(game, party, hero, seed, board, departure, arm):
    people_left = sum(int(bool(q.hp or q.life.stable)) for q in game.men) if game.finished == "cleared" else 0
    if not departure or not departure.ready:
        state, n = secure_portal.frame(None, game)
        return Counter(patrol=people_left, safe=state.safe, dead=state.dead, slots=n)
    charges = Counter()

    def care(service, original):
        return serve(service, original, charges, arm == "ten")

    class Hold(Delivery):
        supply = arm == "ruby"
        allow_magic = True

        def assess_spells(self):
            p = self.party[hero]
            self.logbook["wall"] = sum(name == "Wall of Force" for name, level in p.used)
            self.logbook["cost7"] = sum(level == 7 for name, level in p.used)

        def assessment(self, who):
            try:
                return super().assessment(who)
            finally:
                self.assess_spells()

    # resume looks up the treatment once, synchronously, in an isolated worker.
    with patch.object(relay_march.Rest, "treat", care):
        v = secure_portal.run(game, party, hero, seed, board, departure, "first", behaviour=Hold)
    v.update(charges)
    # Explicitly map the portal ledger. A Counter silently returns zero
    # for a missing alias, so require signed slot/scroll totals at source.
    v["spell"] = v["slot"]
    v["scroll"] = v["spentScroll"]
    if v["home"]:
        v["rounds"] = v["when"]
    require(v["spell"] + v["scroll"] == v["home"], "unpriced station departure")
    v.update(patrol=people_left, arrived=1, focalCast=v["ownSlot"] + v["ownScroll"])
    require(v["arrived"] == v["active"] == 1, "count arrivals once")
    require(
        v["joined"] == v["delivery"] <= v["alliance"] <= v["clear"] and not (v["delivery"] and v["home"]),
        "mission state",
    )
    return v


def replay(case, choices, options, boards, cost, strict=False):
    seed = case[0]
    team, hero = people.crew(case, options)
    out = []
    for key, actor in choices.items():
        team[hero] = actor
        for mode, panel in sorted(boards.items()):
            try:
                game, route = base.path(tuple(team), [""] * 4, hero, seed, mode, panel, cost, False)
                outputs = {}
                for arm in SCENARIOS:
                    if not strict and (
                        (
                            arm == "ten"
                            and all(PRAYER not in h.available and AURA not in h.available for h in game.team)
                        )
                        or (arm == "ruby" and CAGE not in game.team[hero].available)
                    ):
                        outputs[arm] = outputs["ordinary"]
                        continue
                    log = finish(game, tuple(team), hero, seed, panel, route, arm)
                    outputs[arm] = [log[k] for k in FIELDS]
                out.append([key, mode, outputs])
            except Exception as exc:
                raise ValueError((key, mode, case)) from exc
    return [seed, out]


def work(args):
    kind = args[0]
    *folders, health, books, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    inputs = people.load(folders, health, books)
    rows = [replay(c, *inputs, strict=kind == "check") for c in people.cases(kind)[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("choice_station", sys.argv[1:-1], int(sys.argv[-1]))
