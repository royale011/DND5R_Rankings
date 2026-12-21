"""Check each path twice: the initial reservation vs the prefix actually walked."""

from collections import Counter

from . import grid_policy
from . import shaft_check as old
from . import shaft_results as prior
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest


def selection(q, actor, round_, choice):
    xs = choice["peers"]
    n = roll(q["seed"], len(xs), choice["operation"], round_, actor)
    require(
        xs and xs == sorted(set(xs)) and choice["die"] == n and xs[n - 1] == choice["chosen"],
        "duplicate or shifted choice",
    )


def reservation(x):
    # Old validator checks the planned Dash distance. A real interruption
    # cannot retroactively refund it. Geometry below checks the actual prefix.
    rows = []
    for e in x["steps"]:
        s = e[4] or {}
        if s.get("action") == "emerge":
            e = [*e[:4], dict(s, feet=s["planned"]), *e[5:]]
        rows.append(e)
    return dict(x, steps=rows)


def turn_sequence(row):
    b = prior.flag(row, "breach")
    log = row["log"] if not b else row["log"][: row["log"].index(b) + 1]
    return digest([row["first"], row["asked"], row["reply"], row["start"], row["began"], log])


def inspect(x, side, tag, root, old_start):
    q = x["q"]
    prefix = prior.detail(root, side, reservation(x), old_start)
    stats = Counter()
    reactions = set()
    paid = set()
    active = None
    approach = None
    order = []
    turns = []
    enemyFirst = False
    pending = {}
    landed = set()
    first = prior.flag(x, "breach")
    initial = {i for i, b in first["below"].items() if b["ready"]} if first else set()
    for t, _, _, who, v, payment in x["steps"]:
        if not v or not v.get("action"):
            continue
        k = v["action"]
        id = v.get("id")
        rd = v.get("round")
        if k == "inner-entry":
            require(set(v["signals"]) == initial, "unavailable signal")
            landed.add(v["line"][0])
        if k == "sequence":
            order = v["order"]
        if k == "turn-seen":
            turns.append(id)
        if k == "reaction-ready":
            active = None
            reactions.discard(id)
            stats["turns"] += 1
        if k == "own-movement":
            active = id
            paid = set()
            reactions.discard(id)
            stats["own"] += 1
        if k == "gate-order":
            require(id == active and v["next"] in initial and v["next"] not in landed, "future step")
            sequence = order if q["window"] == "public" else turns
            require(sequence == v["sequence"], "unseen turn")
            if v["hold"]:
                stats["hold"] += 1
            if q["window"] == "observed" and rd == 1:
                require(v["hold"] or not v["rivals"], "unobserved order")
        if k in ("Dash", "Disengage"):
            channel = v.get("channel", "bonus" if v.get("bonus") else "main")
            require(payment and id == who == active and channel not in paid, "double payment")
            require(channel == "main" or id == "rogue" and q["level"] == 2, "missing cunning action")
            paid.add(channel)
            stats["withdraw" if k == "Disengage" else "dash"] += 1
            if k == "Disengage" and channel == "bonus":
                stats["cunning"] += 1
        if k in old.LIMITS and who in old.prior.IDS:
            require(who == active and "main" not in paid, "attack after Dash or Disengage")
            paid.add("main")
        if k == "reaction-cost" and v.get("selfTurn") and v["spell"] == "Shield":
            require(id == active and not v["previous"], "own slot already spent")
            stats["selfWard"] += 1
        if k == "parting-window":
            stats["windows"] += 1
            require(id == active and not set(v["eligible"]) & reactions, "spent reaction still active")
            if v["withdraw"]:
                stats["avoided"] += 1
            approach = v
        if k in ("opportunity", "counter-passage"):
            a = v["actor"]
            target = v["target"]
            require(a not in reactions and v["channel"] == "reaction", "repeat before actor turn")
            reactions.add(a)
            if k == "opportunity":
                require(
                    approach
                    and not approach["withdraw"]
                    and a in approach["eligible"]
                    and active == target == approach["id"]
                    and v["from"] == approach["from"]
                    and v["to"] == approach["to"],
                    "no reaction window",
                )
                tagRoll = f"lane/{a}/{target}/{v['why']}"
                ds = [
                    roll(q["seed"], 20, "den", "h8", rd, tagRoll, a, target, i)
                    for i in range(1 + int(v["adv"] != v["dis"]))
                ]
                natural = (max if v["adv"] else min)(ds)
                require(
                    v["faces"] == ds
                    and (natural == 20 or natural != 1 and natural + 4 >= v["ac"]) == v["hit"],
                    "strike mismatch",
                )
                stats["strikes"] += 1
                stats["strikesYield"] += v["why"] == "yield"
                stats["landed"] += v["hit"]
                stats["knockout"] += v["after"]["hp"] == 0
                stats["stopped"] += v["after"]["hp"] == 0 or v["prone"]
            else:
                stats["counter"] += 1
        if k == "at-lip":
            selection(q, id, rd, v["selection"])
            require(v["selection"]["chosen"] == ",".join(map(str, v["path"][-1])), "different chosen cell")
        if k == "emerge":
            require(v["prior"] in landed and id not in landed, "wrong entry")
            landed.add(id)
            stats["interrupted"] += v["planned"] != v["feet"]
            pendingCell = tuple(v["position"])
            if pending.get(pendingCell) == id:
                stats["took"] += 1
            pending = {p: k for p, k in pending.items() if k != id and p != pendingCell}
        if k == "yield-space":
            require(
                id == active
                and v["next"] in initial
                and v["next"] not in landed
                and v["ledger"]["left"] >= v["plan"]["feet"],
                "ineligible move",
            )
            selection(q, id, rd, v["choice"])
            require(
                v["plan"]["gain"] > 0
                and v["plan"]["legal"]
                and v["choice"]["chosen"] == ",".join(map(str, v["plan"]["to"])),
                "vacancy",
            )
            stats["tried"] += 1
            if v["move"]:
                stats["freed"] += 1
                if tuple(v["from"]) == old.prior.ARRIVAL:
                    stats["cleared"] += 1
                pending.pop(tuple(v["at"]), None)
                pending[tuple(v["from"])] = v["next"]
        if k == "inner-move":
            spot = tuple(v["path"][-1])
            if spot in pending:
                pending.pop(spot)
                stats["enemy"] += 1
                if spot == old.prior.ARRIVAL:
                    enemyFirst = True
    require((x["q"].get("window") != "omit") or not stats["strikes"], "disabled reaction")
    report = {
        k: prefix[k]
        for k in (
            "seed",
            "level",
            "grid",
            "part",
            "reason",
            "enter",
            "terms",
            "delivered",
            "returnedSlot",
            "returnedAllies",
            "dead",
            "seatDead",
            "liveOpen",
            "stuck",
            "separated",
            "acted",
            "shield",
            "feather",
        )
    }
    return {
        "side": side,
        "tag": tag,
        **report,
        **{k: stats[k] for k in COUNTS},
        "help": int(stats["took"] > 0),
        "rival": int(enemyFirst),
        "involved": int(stats["freed"] > 0),
        "attackDay": int(stats["strikes"] > 0),
        "prefix": turn_sequence(x),
        "witness": digest(x),
    }


COUNTS = (
    "own",
    "turns",
    "windows",
    "avoided",
    "strikes",
    "strikesYield",
    "counter",
    "landed",
    "stopped",
    "knockout",
    "interrupted",
    "hold",
    "tried",
    "freed",
    "cleared",
    "took",
    "enemy",
    "dash",
    "withdraw",
    "cunning",
    "selfWard",
)


def geometry(mode, key, x):
    check = grid_policy.consistent
    points = old.FOES.copy()
    active = None
    dash = False
    phase = 0
    stand = 0
    walk = 0
    plan = None
    halted = False

    def cost(p, q):
        return old.gap(mode, p, q)

    for t, _, _, who, e, _ in x["steps"]:
        if not e or not e.get("action"):
            continue
        k = e["action"]
        id = e.get("id")
        if k == "inner-entry":
            points[e["line"][0]] = old.prior.ARRIVAL
            check(
                set(e["active"]) == old.FOES.keys()
                and tuple(e["arrivals"][old.prior.IDS.index(e["line"][0])]) == old.prior.ARRIVAL,
                "bad entry",
            )
        elif k == "own-movement":
            active = id
            stand = walk = phase = 0
            plan = None
            dash = halted = False
            check(
                (e["position"] is None and id not in points)
                or (id in points and tuple(e["position"] or []) == points[id]),
                "hero continuity",
            )
            speed = e["speed"]
        elif k == "stand" and id == active:
            stand = e["feet"]
        elif k == "Dash":
            dash = True
        elif k == "at-lip":
            plan = e
            check(tuple(e["path"][0]) == old.prior.ARRIVAL and id == active, "wrong lip")
            points[id] = old.prior.ARRIVAL
        elif k in ("opportunity", "counter-passage", "parting-window"):
            if k != "parting-window":
                a = e["actor"]
                check(e["target"] in points and e["target"] != a, "unknown opponent")
                check(
                    points[a] == tuple(e["by"])
                    and cost(points[a], e["from"]) <= 5 < cost(points[a], e["to"]),
                    "not leaving reach",
                )
                check(e["range"] == cost(points[a], e["from"]), "opportunity range")
                if k == "opportunity" and (e["prone"] or not e["after"]["hp"]):
                    halted = True
        elif k == "emerge":
            check(
                plan
                and plan["path"][: len(e["path"])] == e["path"]
                and tuple(e["position"]) == tuple(e["path"][-1]),
                "wrong execution prefix",
            )
            actual = old.prior.walk(mode, "h8", e["path"])
            reserved = old.prior.walk(mode, "h8", plan["path"])
            check(
                actual + e["debt"] == e["feet"] <= e["planned"] == reserved + e["debt"]
                and e["planned"] + e["rise"] <= speed * (1 + dash),
                "entry cost",
            )
            check((e["feet"] != e["planned"]) == halted, "interruption")
            phase = sum(int(a[0] != b[0] and a[1] != b[1]) for a, b in zip(e["path"], e["path"][1:]))
            walk = e["feet"]
            points[id] = tuple(e["position"])
        elif k == "yield-space":
            led = e["ledger"]
            p = e["plan"]
            dest = p["to"]
            start = e["from"]
            check(
                points[id] == tuple(start)
                and tuple(dest) in old.prior.floors()["h8"]
                and cost(start, dest) == 5,
                "illegal step",
            )
            diagonal = start[0] != dest[0] and start[1] != dest[1]
            fee = 5 + 5 * int(diagonal and mode == "alternating" and phase % 2)
            check(
                led["phase"] == phase
                and led["paid"] == walk + stand
                and led["total"] == speed * (1 + dash)
                and led["left"] == led["total"] - led["paid"] >= p["feet"] == fee,
                "double movement or lost diagonal",
            )
            check(
                e["at"] == (dest if e["move"] else start) and halted != e["move"], "step after interruption"
            )
            points[id] = tuple(e["at"])
        elif k == "inner-move":
            check(
                points[id] == tuple(e["path"][0])
                and old.prior.walk(mode, "h8", e["path"]) == e["feet"] <= e["budget"],
                "guard movement",
            )
            points[id] = tuple(e["path"][-1])
        elif k in old.LIMITS:
            check(
                who in points
                and e["target"] in points
                and 0 < e["range"] == cost(points[who], points[e["target"]]) <= old.LIMITS[k],
                "attack range",
            )
        elif k == "Healing Word":
            check(cost(points[id], points[e["target"]]) <= 60, "aid range")
