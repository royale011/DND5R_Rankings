"""L7 conditional handoff. Resolve protected windows against actual event order.
The number of turns to board and the time a ship needs are separate inputs.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import frost_response as fx
from strength.adventure import frost_survey as survey
from strength.adventure import spire_delivery as delivery
from strength.adventure import spire_link as link
from strength.adventure import spire_store as store
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/rampart-20261226"
TARGET = frozenset([2])
HELPER = 1
CREW = delivery.ALL


def sources():
    survey.run()
    require(
        digest(read("actions.json", "/action/6"))
        == "321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc",
        "new Dash",
    )
    return {
        "rankEligible": False,
        "code": sha(Path(__file__).read_bytes()),
        "checkout": store.verify(),
        "vendor": sha(Path(store.__file__).read_bytes()),
        "passage": sha(Path(delivery.__file__).read_bytes()),
        "survey": sha((survey.PUBLIC / "evidence.json").read_bytes()),
        "goal": delivery.tasks.current(16, "spire").signature,
    }


def purchase(owners, spent=(), *, cash=200, available=4, delivered=False):
    """Pre-fight roster, before allocating the casualty and the acting seat.
    All requested vials are paid once by the courier, then physically handed over.
    """
    require(
        all(type(q) is tuple and len(set(q)) == len(q) for q in (owners, spent))
        and set(owners) <= CREW
        and set(spent) <= set(owners)
        and type(cash) is int,
        "unknown assignment",
    )
    for p in owners:
        store.member(p)
    s = store.Stock(cash * 100, (available, 0, 0, 0), 0)
    if not owners:
        return s
    p = store.Progress(False, True, True, True, True, delivered)
    s = s.purchase(0, ("heal",) * len(owners), p, store.Visit(0, 60, True, True))
    for i, who in enumerate(owners[: len(s.paid)]):
        if who:
            s = s.handoff(i, 0, who, at=s.clock + 6, verified=True)
        if who in spent:
            s, _ = s.healing(i, who, at=s.clock + 6, gap=65, touch=True, bonus=True)
    return s


def on_hand(s):
    return frozenset(
        actor for k, actor, price in s.paid if k == "heal" and actor is not None
    )


def availability(ready, held):
    """Known individuals. Never apply a pooled teammate rate to a named holder."""
    require(
        type(held) is frozenset
        and held <= CREW
        and all(type(a) is int for a in held)
        and type(ready) is tuple
        and len(ready) == 4
        and all(type(v) is bool for v in ready),
        "identify each actor",
    )
    return F(
        sum(a in held or ready[a] for a, b, c in survey.ORDERS), len(survey.ORDERS)
    )


@lru_cache(None)
def label(q):
    # Choose by ordinary healing options before the incident. The second
    # component is used later to resolve a specific position, never to buy.
    blank = fx.Tools()
    immediate = bool(fx.methods(q, blank, survey.WINDOWS["near"]))
    require(
        fx.methods(replace(q, potion=True), blank, survey.WINDOWS["near"]),
        "remeasure actual vial",
    )
    quick = bool(fx.bonus(q, spent=False) or q.mercy and q.focus)
    return bool(fx.healing(q, 0)), immediate, quick


@lru_cache(None)
def supply_test(team):
    ready = tuple(y for x, y, quick in team)
    rows = {}
    for n in range(5):
        options = tuple(combinations(sorted(CREW), n))
        best = min(sum(team[i][0] for i in arm) for arm in options)
        best_bonus = min(sum(team[i][2] for i in arm) for arm in options)
        grants = {arm: on_hand(purchase(arm)) for arm in options}
        require(all(set(x) == set(y) for x, y in grants.items()), "checkout changed")
        values = {arm: availability(ready, held) for arm, held in grants.items()}
        fav = [s for arm, s in values.items() if sum(team[i][0] for i in arm) == best]
        if n in (1, 2, 3):
            rows["any" + str(n)] = sum(values.values()) / len(values)
            rows["priority" + str(n)] = sum(fav) / len(fav)
            urgent = [
                s
                for arm, s in values.items()
                if sum(team[i][2] for i in arm) == best_bonus
            ]
            rows["quick" + str(n)] = sum(urgent) / len(urgent)
        if n == 0:
            rows["without"] = values[()]
        if n == 1:
            rows["seat"] = values[(0,)]
        if n == 3:
            rows["trio"] = values[(1, 2, 3)]
        if n == 4:
            rows["enough"] = values[(0, 1, 2, 3)]
    for k, used in (("prior", (0,)), ("empty", (0, 1, 2, 3))):
        rows[k] = availability(ready, on_hand(purchase((0, 1, 2, 3), used)))
    return rows


def supplies(root):
    pop, roles = survey.population(root)
    compact = {}
    for ident, profiles in pop.items():
        b = Counter()
        for t, q in profiles.items():
            b[label(t)] += q
        compact[ident] = b
    trios = survey.checks.bin_companions(compact)

    @lru_cache(None)
    def part(person):
        val = Counter()
        for trio, mass in trios.items():
            for k, m in supply_test((person, *trio)).items():
                val[k] += mass * m
        return val

    rows = []
    for item in data(survey.PUBLIC / "positions.csv.gz"):
        ident = item["identity"], item["variant"]
        require(roles[ident] == item["role"], "other actor")
        q = Counter()
        for tag, mass in compact[ident].items():
            for k, v in part(tag).items():
                q[k] += mass * v
        require(
            q["without"] == F(item["near"])
            and q["enough"] == 1
            and q["prior"] == q["trio"]
            and q["without"] == q["empty"],
            "unverified holder",
        )
        for n in (1, 2, 3):
            share = F(n, 4)
            require(
                q["any" + str(n)] == share + (1 - share) * q["without"],
                "asymmetric uniform control",
            )
        rows.append(
            dict(
                identity=ident[0],
                variant=ident[1],
                role=roles[ident],
                **q,
                rankEligible=False,
            )
        )
    ref = next(z for z in rows if z["role"] == "replacement")
    history = data(survey.PUBLIC / "history.csv")
    comparisons = []
    for a, b in (
        ("without", "seat"),
        ("without", "trio"),
        ("without", "any1"),
        ("any1", "any2"),
        ("any2", "any3"),
        ("any3", "enough"),
        ("enough", "prior"),
        ("any1", "priority1"),
        ("any2", "priority2"),
        ("any3", "priority3"),
        ("priority1", "quick1"),
        ("priority2", "quick2"),
        ("priority3", "quick3"),
    ):
        scope = "16/vial/" + a + "/" + b
        signs = Counter()
        for v in rows:
            if v is ref:
                continue
            z = ledger.flow(
                scope,
                v["identity"],
                v["variant"],
                v["role"],
                "awake in time",
                "Ref",
                (v[a], v[b], ref[a], ref[b]),
                lambda x: (x, x),
            )
            comparisons.append(z)
            signs[z["known"]] += 1
        history.append(
            dict(
                scope=scope,
                n=sum(signs.values()),
                **{k: signs[k] for k in ledger.LABELS},
            )
        )
    return {"holders": rows, "changes": comparisons, "history": history}


@lru_cache(None)
def falling(n, successes=0, failures=0):
    """One final creature remains, in Maze. Ordinary death saves only.
    No ongoing damage or modifiers. Return awake, stable, still down, dead.
    """
    require(
        type(n) is int and n >= 0 and 0 <= successes < 3 and 0 <= failures < 3,
        "no current saves",
    )
    if not n:
        return F(0), F(0), F(1), F(0)
    result = [F(0)] * 4
    for die in range(1, 21):
        state, a, b = fx.death(
            die, 30, present=False, successes=successes, failures=failures
        )
        if state == "down":
            for j, t in enumerate(falling(n - 1, a, b)):
                result[j] += t / 20
        else:
            result[("awake", "stable", "down", "dead").index(state)] += F(1, 20)
    return tuple(result)


def turns(distance, first, later):
    require(
        type(distance) is int
        and distance >= 0
        and distance % 5 == 0
        and first >= 0
        and later > 0,
        "no approach",
    )
    return 1 + max(0, (distance - first + later - 1) // later)


@dataclass(frozen=True)
class Passage:
    kind: str
    speed: int = 30
    patient: int = 30

    def walking(self, distance):
        # Straight unobstructed equivalent lanes, one turn per six seconds.
        # Everyone can step onto the deck when abreast of it; mooring is separate.
        # Turn 1: wizard casts Maze, helper acts, then patient, then escort.
        require(
            type(self.speed) is type(self.patient) is int
            and min(self.speed, self.patient) >= 20
            and self.speed % 5 == self.patient % 5 == 0,
            "speed",
        )
        leader = turns(distance, 30, 60)
        if self.kind == "drag":
            # Attack to grapple, thereafter Dash. The patient agrees to stay
            # with the helper if they happen to wake. No healing assumed.
            x = turns(distance, (self.speed // 10) * 5, self.speed)
            return max(x, leader)
        if self.kind == "wind":
            require(self.speed == 55, "unconfirmed Step")
            # Two focus points now: Hand of Healing plus a single paid Step.
            require(distance <= 110, "longer transit not reviewed")
            return leader
        require(self.kind in ("action", "bonus"), "unknown rescue")
        own = turns(
            distance,
            self.speed if self.kind == "action" else 2 * self.speed,
            2 * self.speed,
        )
        stand = (self.patient // 2 + 4) // 5 * 5
        fellow = turns(distance, 2 * self.patient - stand, 2 * self.patient)
        return max(own, leader, fellow)


def witness(*, turn, needed, journey, condition, arrived):
    """An explicit successful safety window is necessary. The ship does
    not move everyone to P1 when boarding starts. Times are scenario inputs.
    """
    require(
        type(turn) is type(needed) is type(journey) is int
        and turn >= 1
        and needed >= 0
        and journey > 0
        and type(arrived) is bool
        and condition in ("healed", "carried", "died", "interrupted"),
        "bad terminal branch",
    )
    begin = [delivery.Event(0, "down", TARGET)]
    if condition in ("died", "interrupted"):
        require(not arrived, "no crossing")
        if condition == "died":
            begin.append(delivery.Event(turn * 6, "dead", TARGET))
            # Death prevents the four-person crossing, not the mooring.
            begin.append(delivery.Event(6 * (turn + needed), "clear"))
        return delivery.evaluate(begin)
    if condition == "healed":
        begin.append(delivery.Event(6, "up", TARGET))
    carrying = TARGET if condition == "carried" else frozenset()
    finish = 6 * (turn + needed)
    begin += [
        delivery.Event(finish, "clear"),
        delivery.Event(finish, "board", CREW, carrying),
    ]
    if arrived:
        begin.append(delivery.Event(finish + journey, "ship", CREW, carrying))
    return delivery.evaluate(begin)


@lru_cache(None)
def survival(before, medicine=2, successes=0, failures=0):
    """Another ally may try to stabilize once per turn after boarding.
    Start with the next such action before the patient's next saving throw.
    No action from that ally during the earlier forced transit.
    """
    require(
        type(before) is int
        and before >= 0
        and (medicine is None or type(medicine) is int),
        "invalid aid",
    )
    aid = (
        F()
        if before or medicine is None
        else F(sum(d + medicine >= 10 for d in range(1, 21)), 20)
    )
    alive = F()
    for die in range(1, 21):
        state, a, b = fx.death(
            die, 30, present=False, successes=successes, failures=failures
        )
        if state == "down":
            alive += survival(max(before - 1, 0), medicine, a, b) / 20
        elif state != "dead":
            alive += F(1, 20)
    return aid + (1 - aid) * alive


def windows():
    # The actual quest does not prescribe any fixed number of boarding rounds.
    for distance, delay, mode in product(
        (15, 30, 35, 45, 55, 60, 75, 90),
        (0, 1, 3, 10),
        (Passage("drag"), Passage("action"), Passage("bonus"), Passage("wind", 55)),
    ):
        n = mode.walking(distance)
        absent = fx.clear_window(n - 1 + delay)
        # For drag the roll is before the escort completes this turn. The
        # approach is continuous and there is no invented safe long rest.
        standing = mode.kind != "drag"
        up, safe, down, died = (F(1), F(), F(), F()) if standing else falling(n + delay)
        require(up + safe + down + died == 1, "missing patient")
        dock = absent * (up + safe + down)
        upper = absent * (up + safe)
        # Down, not stabilized, is a real unresolved need for help. In
        # particular, the forced, no-help comparison is not a player choice.
        no_help = absent * (1 - falling(n + delay + 30)[3]) if not standing else absent
        aid = absent * survival(n + delay) if not standing else absent
        require(upper <= no_help <= aid <= dock <= absent <= 1, "incorrect bounds")

        # Given the quiet ride and the specified safety horizon, only a real
        # arrival can complete the other half. Failed containment stays open.
        def achieved(action, arrival, n=n, delay=delay):
            return witness(
                turn=n, needed=delay, journey=180, condition=action, arrived=arrival
            ).score.low

        full = achieved("healed", True)
        require(
            full == achieved("carried", True)
            and achieved("died", False) == achieved("carried", False),
            "mispriced transit",
        )
        earned = aid * full + (absent - aid) * achieved("died", False)
        require(
            earned == (absent + aid) / 2 and achieved("interrupted", False) == 0,
            "imaginary delivery",
        )
        yield {
            "method": mode.kind,
            "distance": distance,
            "expectedExtra": delay,
            "moves": n,
            "study": n + delay - 1,
            "absent": absent,
            "aliveToBoard": dock,
            "awake": absent * up,
            "stable": absent * safe,
            "awaitingCare": absent * down,
            "quietWithoutCare": no_help,
            "quietWithCare": aid,
            "securedDock": absent,
            "confirmedThroughThisPath": earned,
            "knownSafePassage": upper,
            "rankEligible": False,
        }


def restored():
    p = link.Stock(True, (), 3, 3)
    for count, mode, kind in product(
        range(4), ("individual", "off"), ("none", "greater", "superior")
    ):
        user = replace(p, pact=count)
        initial = store.Stock(200000, (0, 0, 1, 1), 0)
        bag = initial
        if kind != "none":
            bag = bag.purchase(
                HELPER, (kind,), store.Progress(), store.Visit(0, 60, True, True)
            )
        use = kind == "superior" and count < 3
        if use:
            bag, user = bag.mana(
                0, HELPER, at=66, before=user, full=p, rank=5, pact=True, bonus=True
            )
        team = (
            link.Stock(False, ()),
            user,
            link.Stock(False, ()),
            link.Stock(False, ()),
        )
        site = link.Site(mode, 120)
        journey = link.best(team, site)
        require(
            not journey
            or delivery.evaluate(delivery.crossing(team, site, journey)).ascent
            == journey.seconds,
            "no certified journey",
        )
        yield {
            "remaining": count,
            "site": mode,
            "kind": kind,
            "budgetCP": initial.coins,
            "coinsCP": bag.coins,
            "used": use,
            "afterDose": user.pact,
            "arrives": bool(journey),
            "paidDoor": journey.door_casts if journey else 0,
            "rankEligible": False,
        }


def run(root=None, out=None):
    meta = sources()
    if out is not None:
        require(
            not out.exists()
            and not any(
                v.resolve().is_relative_to(ROOT.resolve()) for v in (root, out)
            ),
            "external run",
        )
        tabs = supplies(root) | {
            "prices": list(store.prices()),
            "journey": list(windows()),
            "mana": list(restored()),
        }
        out.mkdir()
        meta["tables"] = [
            save(out, k, t, compress=k in ("changes", "holders"))
            for k, t in tabs.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print([(k, len(t)) for k, t in tabs.items()])
        return
    saved = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = saved.pop("tables")
    require(saved == meta, "unverified inputs")
    for (k, n, h), (name, limit) in zip(
        tables,
        (
            ("holders.csv.gz", 548),
            ("changes.csv.gz", 7111),
            ("history.csv", 2165),
            ("prices.csv", 84),
            ("journey.csv", 128),
            ("mana.csv", 24),
        ),
        strict=True,
    ):
        require(
            k == name
            and n == limit == len(data(PUBLIC / k))
            and sha((PUBLIC / k).read_bytes()) == h,
            "changed receipt",
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
