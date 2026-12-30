"""Replay checks: anchor every derived claim to its own gate, body, spell or information."""

import itertools
from collections import Counter
from dataclasses import replace

from . import grid_policy as grid
from . import roving_alert as alert
from . import soul_journey as j
from . import soul_seats as seat
from .chain_catalog import require
from .soul_seats import C, L, R, W

RING = (
    "north",
    "d1",
    "d2",
    "d3",
    "d4",
    "d5",
    "d6",
    "d7",
    "south",
    "d8",
    "d9",
    "d10",
    "d11",
    "d0",
)
LENGTHS = (20, 10, 10, 15, 15, 15, 10, 20, 15, 10, 15, 15, 35, 15)
PATH = ["haul-area32-" + str(i) for i in range(1, 6)] + [
    "area31",
    "haul-area31-1",
    "g31-rim",
]


def anchor(original, v):
    require(
        not v["rankEligible"]
        and v["stop"] == "requested"
        and not v["passed"]
        and not v["proof"]
        and not v["halted"],
        "scored control",
    )
    for key in original:
        if key in ("driver", "code", "approachStamp", "stamp", "preCourt"):
            continue
        a, b = original[key], v[key]
        if key in ("earlier", "start"):
            a, b = (
                {k: x for k, x in d.items() if k not in ("events", "log")}
                for d in (a, b)
            )
        require(a == b, "changed anchor " + key)
    if "transfer" in v:
        t = v["transfer"]
        require(
            t["when"] == v["at"] == t["startCall"]["at"]
            and t["startCall"] == v["calls"][-1]
            and t["prefix"] == v["final"]
            and t["ledger"]["watch"] == t["at"]
            and t["alert"]["book"] == 0,
            "did not resume call",
        )
    else:
        d = v["summary"]
        require(
            d["beforeDeath"]
            == [
                h["at"] for h in v["care"] if h.get("actor") == C and h["after"]["dead"]
            ]
            and len(d["beforeDeath"]) == 1
            and d["beforeDeath"][0] < v["at"]
            and dict(d["supplies"])["wizard-book"] == W,
            "corpse or spellbook not present",
        )
        require(
            d["register"][0]["opportunity"]
            and not any(r["rests"] for r in d["register"]),
            "lost survey or prior recovery",
        )


def survey(v):
    t = v["transfer"]
    led = t["ledger"]
    moves = t["moves"]
    door = [x[3] for x in moves if x[1] == "open-quarter"]
    clockwise = (v["q"]["seed"] % 2 == 0) != (v["q"]["variant"] == "survey-reverse")
    expected = [x for x in RING if x.startswith("d")] if clockwise else ["d0"]
    require(
        door == expected
        and led["issue"]["holder"] == W
        and led["issue"]["at"] == "area31"
        and led["key"]["holder"] == W
        and not led["paid"]
        and led["appeal"],
        "foreknowledge",
    )
    require(
        [
            (op, d)
            for _, op, _, d in moves
            if op in ("open-quarter", "check-desk", "take")
        ]
        == [("open-quarter", i) for i in expected]
        + [("check-desk", "d0"), ("take", "ritual-note")],
        "skipped desk",
    )
    distances = {}
    for a, b, n in zip(RING, RING[1:] + RING[:1], LENGTHS, strict=True):
        distances[frozenset(("survey-" + a, "survey-" + b))] = n
    for x, y in (
        ("area31", "area32"),
        ("stone32", "area32"),
        ("area31", "survey-north"),
    ):
        distances[frozenset((x, y))] = 30
    spend = Counter()
    dashes = Counter()
    pos = "stone32"
    for at, op, ch, dest in moves:
        if op == "walk":
            require(ch == "movement", "unpaid step")
            spend[at] += distances[frozenset((pos, dest))]
            pos = dest
        if op == "dash":
            dashes[at] += 1
        if op in ("open-quarter", "check-desk"):
            require(pos == "survey-" + dest, "remote desk")
    require(
        pos == "area31"
        and all(dashes[x] <= 1 and n <= 30 * (1 + dashes[x]) for x, n in spend.items()),
        "movement",
    )
    return len(door), sum(spend.values())


def hauling(v):
    q = v["q"]
    t = v["transfer"]
    d = t["ledger"]
    load = j.loadout(q["level"])
    require(
        q["load"] == load | {"liftCounts": q["variant"] == "lift"}
        and d["packing"]
        and d["loaded"]
        and d["pack"] == "area32",
        "unpaid load",
    )
    steps = [x for x in t["events"] if x["kind"] == "hauled"]
    require(
        [s["to"] for s in steps] == PATH
        and [s["from"] for s in steps] == ["area32", *PATH[:-1]]
        and all(s["feet"] == 5 for s in steps)
        and len({s["round"] for s in steps}) == 8
        and all(y["at"] - x["at"] == 6 for x, y in itertools.pairwise(steps)),
        "illegal speed",
    )
    (lift,) = [s for s in t["events"] if s["kind"] == "lifted"]
    (cache,) = [s for s in t["events"] if s["kind"] == "cache-pack"]
    require(
        cache["amount"] == load["pack"]
        and cache["at"] <= lift["at"] < steps[0]["at"]
        and lift["weight"] == load["weight"],
        "body changed",
    )
    if "formation" not in q:
        result = "gatehouse" if q["variant"] == "lift" else "g31-rim"
        require(
            d["dead"]
            and d["paid"] == (result == "gatehouse")
            and d["remains"] == d["carrier"] == d["key"]["at"] == result,
            "lift applied as carry",
        )


def crossing(v):
    hauling(v)
    q = v["q"]
    t = v["transfer"]
    form = q["formation"]
    moves = t["log"]
    states = {x["id"]: x for x in t["states"]}
    controls = [x for x in t["returnEvent"] if x["kind"] == "shelter"]
    require(
        t["ledger"]["paid"]
        and len(controls) == 1
        and controls[0]["cleared"] == q["confirmed"],
        "gatehouse not checked",
    )
    (gate,) = [x for x in t["evidence"] if x["kind"] == "gatehouse-return"]
    require(
        gate["from"] == "g31"
        and gate["actor"] == W
        and gate["key"] == "rebel-key"
        and gate["at"] < controls[0]["at"],
        "no arrival",
    )
    returned = [e for e in t["returnEvent"] if e["kind"] == "conditional-return"]
    agreed = next(
        y["released"] for y in v["decision"] if y["kind"] == "actual-departure"
    )
    if not (q["confirmed"] or agreed):
        require(
            not returned
            and states[C]["dead"]
            and states[C]["at"] == "gatehouse"
            and not t["ledger"]["bound"],
            "outside intervention",
        )
        return {"bound": 0, "arrived": 0, "closed": 0, "reaction": 0, "encounter": None}
    require(
        len(returned) == 1
        and returned[0]["place"] == "gatehouse"
        and returned[0]["slots"] == v["actors"][1][2]
        and states[C]["hp"] == 1
        and not states[C]["dead"]
        and t["ledger"]["bound"],
        "assumed free healing",
    )
    (passage,) = [x for x in t["evidence"] if x["kind"] == "portal-opened"]
    closed = [x for x in t["evidence"] if x["kind"] == "portal-closed"]
    crossing = [x for x in moves if x[2] in ("cross-black", "step-through")]
    arrival = [x for x in moves if x[2] == "entry-circle"]
    entry = arrival[0][0]
    require(
        len(arrival) == 2
        and len({x[0] for x in arrival + crossing}) == 1
        and {x[1] for x in arrival} == {W, C}
        and all(x[1] in (W, C) for x in crossing),
        "skipped g33",
    )
    mode = alert.Occasion(
        "return-detail", "gatehouse-g33", entry, "gatehouse", "outpost", 0, 0, True
    )
    draw = alert.draw(mode, q["level"], q["seed"])
    if form == "alone":
        require(
            not closed
            and [x[1] for x in crossing] == [W]
            and states[C]["at"] == "g33-rim",
            "lost field",
        )
    else:
        require(
            len(crossing) == 2
            and {x[1] for x in crossing} == {W, C}
            and len(closed) == 1
            and closed[0]["at"] == entry
            and closed[0]["portal"] == passage["id"]
            and states[C]["at"] == states[W]["at"] == "area31",
            "unverified exit",
        )
        if form == "ready":
            require(
                passage["creator"] == W
                and [x[1] for x in crossing] == [C, W]
                and crossing[0][3] == "reaction"
                and any(x[1:4] == [C, "prepare-step", "main"] for x in moves)
                and [x["kind"] for x in t["returnEvent"]][-2:]
                == ["step-ready", "step-used"]
                and t["returnEvent"][-1]["portal"] == passage["id"]
                and t["returnEvent"][-1]["opportunity"] == "on-open-" + passage["id"],
                "missing release",
            )
        else:
            require(
                passage["creator"] == R
                and passage["from"] == "g31"
                and passage["to"] == "g33"
                and any(x[1:3] == [R, "take"] and x[4] == "key-troll" for x in moves)
                and any(
                    x["id"] == "key-troll"
                    and x["position"]["holder"] == R
                    and "Dread Legion Outpost" in x["zones"]
                    for x in t["keys"]
                ),
                "unearned second key",
            )
        require(
            [entry, passage["creator"], "dash", "main", None] in moves
            and [entry, passage["creator"], "walk", "movement", "area32"] in moves,
            "portal still open",
        )
    return {
        "bound": 1,
        "arrived": int(states[C]["at"] == "area31"),
        "closed": int(bool(closed)),
        "reaction": int(form == "ready"),
        "encounter": draw["detail"],
    }


def at_table(v, source):
    t = v["transfer"]
    survey(v)
    l = t["ledger"]
    x = t["extra"]
    p = {a["id"]: a for a in x["states"]}
    end = {i: r for i, h, r in x["resources"]}
    q = v["q"]
    group = q["group"]
    require(
        l["bound"]
        and not l["dead"]
        and p[C]["at"] == "area31"
        and p[C]["hp"] == 1
        and q["willing"]
        and q["site"],
        "unsupported consent",
    )
    require(
        x["events"][0]["kind"] == "conditional-return"
        and x["events"][0]["slots"] == list(source[C].slots)
        and x["events"][0]["hd"] == source[C].hd,
        "free restoration",
    )
    rest = group in ("rest", "aimed")
    spent = group == "aid" and source[L].stable
    if rest:
        (receipt,) = x["rest"]
        w = seat.recover(
            source[W]
            if source[W].where == "table"
            else replace(source[W], where="table"),
            (3, 2, 1, 5, 4) if group == "aimed" else (5, 4, 3, 2, 1),
        )
        require(
            receipt["completed"]
            and receipt["actorId"] == W
            and receipt["kind"] == "short-rest"
            and receipt["at"] >= t["when"] + 3600
            and w.slots == tuple(end[W])
            and t["alert"]["project"] == 2
            and any(
                z["kind"] == "patrol-post" and z["point"] == "area35"
                for z in x["events"]
            ),
            "no safe rest",
        )
    else:
        require(
            not x["rest"]
            and tuple(end[W]) == source[W].slots
            and t["alert"]["project"] == 1,
            "unearned slot",
        )
    before = source[C].slots
    require(
        tuple(end[C]) == (before[0] - spent, *before[1:])
        and tuple(end[L]) == source[L].slots
        and bool([a for a in x["moves"] if a[2] == "cast-healing-word"]) == spent,
        "unpaid treatment",
    )
    if source[L].stable:
        if group == "defer":
            require(
                p[L]["hp"] == 0 and p[L]["stable"] and p[L]["at"] == "area32",
                "unobserved help",
            )
        else:
            require(p[L]["at"] == "area31" and p[L]["hp"] > 0, "help from courtyard")
            if not spent:
                require(
                    any(
                        e["kind"] == "stable-recovery"
                        and e["actor"] == L
                        and e["at"] <= t["at"]
                        for e in x["events"]
                    ),
                    "no waking",
                )
    require(all(p[i]["at"] == "area31" for i in (C, W, R)), "party spread")
    return p


def geometry(routes):
    # The session uses authored directed edges. No off-map chord or diagonal bonus.
    cases = {}
    for k, v in routes.items():
        t = v["transfer"]
        if v["q"]["variant"].startswith("survey"):
            cases[k] = survey(v)[1]
        else:
            cases[k] = sum(x["feet"] for x in t["events"] if x["kind"] == "hauled")

    def check(mode, k, n):
        style = routes[k]["q"]["variant"]
        if style.startswith("survey"):
            expected = (
                90
                + (sum(LENGTHS[:-1]) if style == "survey-reverse" else LENGTHS[-1])
                + LENGTHS[-1]
                + 30
            )
        else:
            expected = 40
        grid.consistent(n == expected, "wrong path cost")

    outcome = grid.choose({m: cases.copy() for m in grid.MODES}, check)
    require(outcome["primary"] == "square", "batch requires review")
    return outcome
