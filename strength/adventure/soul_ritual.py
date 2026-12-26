"""Finite stone-table operations. Exact skill/DC and payment branches, never a rest on failure."""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from .chain_catalog import require
from .soul_seats import C, W, recover, restored


@dataclass(frozen=True)
class Rule:
    self_cast: bool = True
    higher: bool = False
    help: bool = True
    guidance: bool = True
    rest: str = "none"
    study: bool = True
    awake: bool = True
    cap: int = 1
    reserve: bool = False
    window: int = 14400

    def __post_init__(self):
        require(
            self.rest in ("none", "highest", "aimed")
            and self.cap in (1, 2, 3, 4)
            and type(self.window) is int
            and self.window >= 0,
            "unknown ritual",
        )


RULES = {
    "one": Rule(),
    "outside": Rule(self_cast=False),
    "rest": Rule(rest="aimed"),
    "top": Rule(rest="highest"),
    "rest-outside": Rule(rest="aimed", self_cast=False),
    "high": Rule(higher=True),
    "high-outside": Rule(higher=True, self_cast=False),
    "no-help": Rule(help=False),
    "no-patient-help": Rule(guidance=False),
    "alone": Rule(guidance=False, help=False),
    "no-self-aid": Rule(self_cast=False, guidance=False),
    "pay-again": Rule(cap=4),
    "twice": Rule(cap=2),
    "keep": Rule(cap=4, reserve=True),
    "repeat-with-rest": Rule(rest="aimed", cap=4),
    "short-window": Rule(window=1199),
    "missing-scroll": Rule(study=False),
    "not-returned": Rule(awake=False),
}


@lru_cache(None)
def odds(mod, helped, blessed):
    # Ability checks have no automatic success or failure on a natural face.
    trials = list(
        product(
            range(1, 21),
            range(1, 21) if helped else (0,),
            range(1, 5) if blessed else (0,),
        )
    )
    return F(sum(max(a, b) + mod + d >= 15 for a, b, d in trials), len(trials))


def offer(team, rule, p):
    if not (
        p.ready
        and p.can_cast
        and p.where == "table"
        and (p.name != C or rule.self_cast)
    ):
        return None
    allowed = range(3, 6) if rule.higher else (3,)
    payment = next(
        (
            i
            for i in allowed
            if len(p.slots) >= i
            and p.slots[i - 1] > (1 if rule.reserve and i == 3 else 0)
        ),
        None,
    )
    if not payment:
        return None
    company = [
        a for a in team.values() if a.ready and a.where == p.where and a.name != p.name
    ]
    guide = next((a.name for a in company if rule.guidance and a.guidance), None)
    helper = next(
        (a.name for a in company if rule.help and a.trained and a.name != guide), None
    )
    chance = odds(p.arc, bool(helper), bool(guide))
    return (chance, payment, p.name, helper, guide)


def simulate(start, rule):
    require(start[C].fallen, "repeat restoration")
    team = restored(start) if rule.awake else dict(start)
    ops = []
    now = 0
    ready = team[C].ready and rule.study
    if ready and rule.rest != "none" and team[W].recovery and team[W].ready:
        p = team[W]
        if rule.window >= 3600:
            now = 3600
            choice = (3, 2, 1, 5, 4) if rule.rest == "aimed" else (5, 4, 3, 2, 1)
            team[W] = recover(p, choice)
            ops.append([now, "short-rest", W, p.slots, team[W].slots])
        else:
            ready = False
    tries = []
    remaining = F(1)
    while ready and len(tries) < rule.cap and now + 1200 <= rule.window:
        offers = [x for p in team.values() if (x := offer(team, rule, p))]
        if not offers:
            break
        chance, cost, actor, helper, guide = min(
            offers, key=lambda x: (-x[0], x[1], x[2])
        )
        p = team[actor]
        before = p.slots
        team[actor] = p.pay(cost)
        end = now + 1200
        ops.append([now, "begin", actor, cost, before, team[actor].slots])
        if guide:
            ops.append([end - 6, "guidance", guide, actor, "Arcana", end + 54])
        if helper:
            ops.append([end, "help-before-check", helper, actor, "Arcana", end + 6])
        ops.append([end, "skill", actor, p.arc, helper, guide, str(chance)])
        # Later trials exist only in the failure branch. On success the
        # target loses all Hit Dice; no hit points or slots are refreshed.
        tries.append(
            {
                "operator": actor,
                "cost": cost,
                "start": now,
                "end": end,
                "helper": helper,
                "guide": guide,
                "p": chance,
                "mass": remaining * chance,
                "reach": remaining,
                "hdIfSuccess": 0,
                "targetSlots": team[C].slots,
                "casterSlots": team[actor].slots,
            }
        )
        now = end
        remaining *= 1 - chance
    require(sum((a["mass"] for a in tries), remaining) == 1, "branch weighting")
    return {
        "chance": 1 - remaining,
        "actions": tries,
        "log": ops,
        "unresolved": remaining,
        "expended": sum((a["reach"] for a in tries), F(0)),
        "levels": sum((a["reach"] * a["cost"] for a in tries), F(0)),
        "targetHD": team[C].hd,
        "failedSlots": {i: p.slots for i, p in team.items()},
        "elapsed": now,
    }


def audit(start, rule, trial):
    # Reconcile against integer distributions and an independent slot ledger.
    log = list(trial["log"])
    slots = {k: list(p.slots) for k, p in start.items()}
    tail = F(1)
    clock = 0
    if log and log[0][1] == "short-rest":
        t, _, i, before, after = log.pop(0)
        delta = [b - a for a, b in zip(before, after, strict=True)]
        require(
            t == 3600
            and i == W
            and start[i].recovery
            and tuple(slots[i]) == tuple(before)
            and all(
                x >= 0 and (k < 6 or x == 0) and after[k - 1] <= start[i].maximum[k - 1]
                for k, x in enumerate(delta, 1)
            )
            and sum(i * n for i, n in enumerate(delta, 1)) <= 5,
            "bad recovery",
        )
        slots[i] = list(after)
        clock = t
    for x in trial["actions"]:
        require(
            rule.awake
            and rule.study
            and clock == x["start"]
            and x["reach"] == tail
            and x["hdIfSuccess"] == 0,
            "unearned attempt",
        )
        i, n = x["operator"], x["cost"]
        p = start[i]
        require(
            p.can_cast
            and (rule.self_cast if i == C else p.ready)
            and (n == 3 or rule.higher and 3 < n <= 5)
            and slots[i][n - 1] > 0,
            "wrong slot",
        )
        before = tuple(slots[i])
        slots[i][n - 1] -= 1
        require(
            log.pop(0) == [clock, "begin", i, n, before, tuple(slots[i])]
            and x["targetSlots"] == tuple(slots[C]),
            "double pay",
        )
        clock += 1200
        h, g = x["helper"], x["guide"]
        require(
            clock == x["end"] <= rule.window and i not in (h, g) and not (h and h == g),
            "simultaneous jobs",
        )
        if g:
            require(
                rule.guidance
                and start[g].guidance
                and (g == C or start[g].ready)
                and log.pop(0) == [clock - 6, "guidance", g, i, "Arcana", clock + 54],
                "guide",
            )
        if h:
            require(
                rule.help
                and start[h].trained
                and start[h].ready
                and log.pop(0)
                == [clock, "help-before-check", h, i, "Arcana", clock + 6],
                "help",
            )
        miss = sum(
            F(min(20, max(0, 14 - p.arc - d)), 20) ** (2 if h else 1)
            for d in (range(1, 5) if g else [0])
        ) / (4 if g else 1)
        require(
            x["p"] == 1 - miss
            and x["mass"] == tail * (1 - miss)
            and log.pop(0) == [clock, "skill", i, p.arc, h, g, str(1 - miss)],
            "bad probability",
        )
        tail *= miss
    require(
        not log
        and len(trial["actions"]) <= rule.cap
        and trial["chance"] == 1 - tail
        and trial["unresolved"] == tail
        and {i: tuple(s) for i, s in slots.items()} == trial["failedSlots"]
        and trial["targetHD"] == start[C].hd,
        "lost terminal state",
    )
