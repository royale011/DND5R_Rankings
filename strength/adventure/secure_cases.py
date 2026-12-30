"""Emergency exit controls, same roster and actual road costs before every station plan."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import secure_portal as portal
from . import secure_trials as existing
from .chain_catalog import require
from .relay_march import depart
from .relay_trials import BASE, settle
from .roles_loadout import Member, choose
from .roles_rescue import SUB
from .station_trials import dispatch

base = existing.t
CANDIDATES = (*base.trials.teams.OPTIONS, SUB[0])
COLUMNS = (
    "safe",
    "dead",
    "joined",
    "slots",
    "active",
    "issued",
    "carrierTravels",
    "pressure",
    "position",
    "approach",
    "stopped",
    "attempt",
    "actor",
    "when",
    "previouslyDown",
    "travellers",
    "slot",
    "spentScroll",
    "interrupted",
    "pendingAtDeparture",
    "home",
    "off",
    "similar",
    "mishaps",
    "miles",
    "direction",
    "saves",
    "ownSlot",
    "ownScroll",
    "onList",
    "couldPay",
    "hasSlot",
    "canCast",
    "arrivedWithSeven",
    "ownAlive",
    "switched",
)


class Reserve(Member):
    # Protect only the seventh-level slot of a character who actually
    # prepared Teleport. Lower slots, including other upcasts, stay usable.
    def slot(self, minimum, *, up=False):
        value = super().slot(minimum, up=up)
        if value == 7 and minimum < 7 and portal.TELEPORT in self.available:
            lower = [i + 1 for i, q in enumerate(self.slots[:6]) if q and minimum <= i + 1]
            return (max(lower) if up else min(lower)) if lower else 0
        return value


def path(crew, forms, slot, seed, mode, panel, cost, kind):
    cls = existing.day.CONTROLLERS[existing.day.NORMAL][0]
    g = cls(crew, seed, mode, panel)
    for i, card in enumerate(crew):
        g.party[i] = kind(i, g.party[i].pos, card, cost[base.profile.key(card)], forms[i])
    g.team = g.party[:4]
    g.play()
    _, s = settle(g, BASE, slot)
    return s, depart(s) if s.finished == "cleared" else None


def one(case, jobs, choices, cost, maps, policies, *, transfer=portal.run):
    seed, seats, trio = case
    slot = seats.index(0)
    random = base.Stream(seed)
    crew = [random.hand(choices[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    out = {}
    for identity in CANDIDATES:
        card = crew[slot] = random.hand(jobs[identity], slot)
        forms[slot] = choose(identity, card)
        for m, panel in maps.items():
            try:
                # Take an actual post-road branch without using the later
                # station result to choose a policy or a reserve.
                normal = path(tuple(crew), forms, slot, seed, m, panel, cost, Member)
                reserved = path(tuple(crew), forms, slot, seed, m, panel, cost, Reserve)
                key = identity, m
                outcomes = {}
                for method in policies:
                    game, route = reserved if method.startswith("keep") else normal
                    if route and route.ready:
                        log = transfer(game, tuple(crew), slot, seed, panel, route, method)
                    else:
                        f, slots = portal.frame(None, game)
                        log = Counter(safe=f.safe, dead=f.dead, slots=slots)
                    log["onList"] = int(any(portal.TELEPORT in q.available for q in game.team))
                    log["couldPay"] = int(
                        any(
                            portal.TELEPORT in q.available and len(q.slots0) > 6 and q.slots0[6]
                            for q in game.team
                        )
                    )
                    log["hasSlot"] = int(
                        any(
                            portal.TELEPORT in q.available and len(q.slots) > 6 and q.slots[6]
                            for q in game.team
                        )
                    )
                    log["ownAlive"] = int(game.team[slot].awake)
                    outcomes[method] = [log[k] for k in COLUMNS]
                out[key] = outcomes
            except Exception as error:
                raise ValueError((seed, identity, m, trio)) from error
    return seed, [[*k, v] for k, v in sorted(out.items())]


FIRST = (
    "stay",
    "keep",
    "keepStay",
    "keepBoth",
    "stationary",
    "step",
    "decline",
    "read",
    "both",
    "familiar",
    "once",
    "last",
    "first",
    "hurt",
)


def work(args):
    first = args[0] == "initial"
    if first:
        args = args[1:]
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = base.trials.load(folders, base.trials.SIGNATURE)
    choices = base.trials.teams.choices(cards)
    cost = base.profile.catalogue(health, cards)
    maps, _ = base.trials.day.fields()
    jobs = {k[0]: v for k, v in base.pick(cards, "compare") if k[0] in CANDIDATES}
    require(len(jobs) == len(CANDIDATES), "missing actor")
    records = []
    for case in list(base.independent())[i::n]:
        data = one(case, jobs, choices, cost, maps, FIRST if first else portal.PLANS)
        records.append(data)
        tmp = out / f"{case[0]}.pending"
        tmp.write_text(json.dumps(data), encoding="utf8")
        tmp.rename(tmp.with_suffix(".done"))
    (out / f"{i}.json").write_text(json.dumps(records, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("secure_cases", sys.argv[1:-1], int(sys.argv[-1]))
