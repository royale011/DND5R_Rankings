"""Reconcile H8 communication against actual initiative, individual turns and travel."""

from . import niche_proof as earlier
from . import turn_road_review as day
from .chain_catalog import require
from .cordon_grants import roll
from .return_verify import meeting
from .validation import digest

PEOPLE = day.SEATS


def room(x):
    return next(c for c in x["turnLedger"] if c["name"] == "h8")["turns"]


def events(x):
    return x["chiefState"]["calls"]


def where(t):
    return t["rd"], t["ord"]


def when(t):
    return (t["at"], *where(t))


def preflight(orig, x, mode):
    require(
        x["q"] == orig["q"] | {"handcall": mode} and not x["rankEligible"],
        "different departure",
    )
    require(
        all(
            x[k] == orig[k]
            for k in (
                "road",
                "roadFacts",
                "h6last",
                "survey",
                "look",
                "obstacles",
                "contact",
                "firstWest",
                "west",
            )
        )
        and meeting(x) == meeting(orig),
        "changed earlier duty",
    )

    def before(v):
        return [
            t
            for t in v["trace"]
            if t["type"] not in ("breach", "contact", "exchange", "finish")
            and t["time"] < earlier.entry(v)[0]
        ]

    t, start = earlier.entry(orig)
    require(
        earlier.entry(x) == (t, start) and t and before(x) == before(orig),
        "changed approach",
    )
    old = next(d for d in orig["trace"] if d["type"] == "breach")
    cue = next(d for d in x["trace"] if d["type"] == "breach")
    intent = next(z for z in orig["trace"] if z["type"] == "rim-decision")
    require(
        intent["study"]["found"]
        and intent["study"]["route"] == "contact"
        and cue == old | {"brief": intent["study"]["view"]["members"]},
        "not an exposed approach",
    )
    require(
        orig["turnLedger"][:-1] == x["turnLedger"][:-1]
        and x["turnLedger"][-1]["name"] == "h8",
        "changed previous round",
    )
    require(
        [v for v in x["receipts"] if v["at"] < t]
        == [v for v in orig["receipts"] if v["at"] < t],
        "lost previous signature",
    )
    require(
        [d["at"] for d in x["receipts"] if d["id"] == "hand-over"]
        == ([x["cargo"]] if x["cargo"] else [])
        and (x["objectives"][1][2] is True) == x["delivered"],
        "unearned receipt",
    )
    day.timeline.episodes(x)
    return t, old["order"], intent["study"]["view"]["members"]


def reply(view, mode):
    code = view["message"]
    if code in ("help", "up"):
        return "up"
    if code == "back":
        if view["seenReturn"]:
            return "lower"
        if view["visibleDown"] or view["expired"]:
            return "check"
        if mode == "stay":
            return "hold"
        return "up" if mode in ("noise", "react") and view["afterOrder"] else "lower"
    if view["expired"] or view["visibleDown"]:
        return "check"
    if mode == "wait" or not view["clash"]:
        return "hold"
    return "up" if mode == "advance" else "look"


def order(report, mode):
    if mode == "aid" or report["joined"] or report["slow"]:
        return "help"
    urgency = report["bloodied"] or report["beside"] >= 2
    weak = report["fit"] < 3 or not report["hasWord"]
    if urgency or weak and report["known"] >= max(2, report["fit"]):
        return "back"
    return "help" if report["beside"] or report["known"] >= 2 else "up"


def clear(t, mode, level):
    start = t["start"]
    occupied = [
        u["depth"] for u in start if u["id"] != t["id"] and u["stage"] == "shaft"
    ]
    free = 30 - t["rise"]
    at = t["from"]
    limit = 25 if at == 0 or any(p["stage"] == "base" for p in start) else 30
    candidates = range(at + 5, limit + 1, 5)
    canDash = (
        not t["atRisk"]
        or mode == "hurry"
        or (PEOPLE[t["seat"]] == "rogue" and level >= 2)
    )
    require(
        t["base"] == free
        and t["rise"] in (0, 15)
        and bool(t["canDash"]) == bool(canDash),
        "wrong movement budget",
    )
    for dash in range(1 + int(canDash)):
        legal = [
            y
            for y in candidates
            if y not in occupied
            and (mode == "edge" or y > 5)
            and 2 * (y - at) <= free + 30 * dash
            and (mode != "tight" or all(not (at < d < y) for d in occupied))
        ]
        if legal:
            return max(legal), bool(dash)
    return at, False


def audience(q, t, mode):
    seed = q["seed"]
    kind = t["word"]
    voice = kind != "clash"
    faces = [roll(seed, 6, "h8-acoustic", t["who"], t["rd"], kind, i) for i in (0, 1)]
    require(t["dice"] == faces and t["reach"] == 10 * sum(faces), "different sound")
    require(
        len({s["id"] for s in t["receipts"]}) == len(t["receipts"]), "double hearing"
    )
    for s in t["receipts"]:
        far = s["depth"] == 30 or mode == "muffled"
        die = (
            roll(seed, 20, "h8-listen", t["who"], t["rd"], kind, s["id"])
            if far
            else None
        )
        expected = t["horizontal"] + s["depth"] <= 10 * sum(faces) and (
            not far or die + s["bonus"] >= 15
        )
        require(
            s["depth"] in range(5, 31, 5)
            and s["far"] == far
            and s["die"] == die
            and s["heard"] == expected,
            "unearned report",
        )
    require(voice == (t["seat"] < 4), "wrong caller")


def check_motion(t, mode, clock, q):
    i = t["seat"]
    who = PEOPLE[i]
    require(
        0 <= i <= 3
        and t["id"] == who
        and any(
            u["id"] == who and u["hp"] > 0 and u["depth"] == t["from"]
            for u in t["start"]
        ),
        "illegal move",
    )
    goal, dash = clear(t, mode, q["level"])
    trials = [name for hero, name in clock["actions"] if hero == who]
    if t["type"] == "blocked":
        require(
            goal == t["from"] and (goal != 0 or "Dodge" in trials), "unfounded wait"
        )
        return
    require(
        goal == t["to"] and t["dash"] == dash and (not dash or "Dash" in trials),
        "wrong pace",
    )
    require(not t["ward"] or "Disengage" in trials, "free Disengage")
    if t["ward"] and t["dash"]:
        require(who == "rogue" and q["level"] >= 2 and t["bonus"], "two actions")
    face = roll(q["seed"], 20, "crag-deal", "shaft", "down", who, t["attempt"])
    total = face + t["modifier"]
    move = "fall" if total <= 5 else "slow" if total < 10 else "move"
    require(
        t["die"] == face
        and t["kind"] == move
        and t["fee"] == (2 * (goal - t["from"]) if move == "move" else 0),
        "changed climbing die or fee",
    )


def check_home(x):
    end = x["chiefState"].get("exit")
    if not end:
        require(
            not any(t["type"] == "break-contact" for t in x["trace"]), "unearned finish"
        )
        return
    require(
        all(t["depth"] >= 10 for t in end["order"]) and not x["delivered"],
        "unsecured summit",
    )
    leave = next(t for t in x["trace"] if t["type"] == "break-contact")
    require(
        leave["clock"] == leave["time"] >= end["at"]
        and leave["order"] == sorted(end["order"], key=lambda a: -a["depth"]),
        "bad exit queue",
    )
    reach = {t["id"] for t in leave["order"] if t["reached"]}
    pending = [t for t in leave["order"] if not t["reached"]]
    log = [t for t in x["trace"] if t["type"] == "back-foot"]
    require(len(log) <= len(pending), "duplicate return")
    clock = leave["clock"] + 6
    for v, t in zip(pending, log, strict=False):
        require(
            v["id"] == t["id"] and t["begin"] >= clock and t["depth"] == v["depth"],
            "wrong foothold",
        )
        charge = 6 * ((60 - 2 * v["depth"] + 29) // 30)
        if v["due"] is not None:
            require(
                t["reason"] == "ongoing" and t["time"] == max(t["begin"], v["due"]),
                "fast slow climb",
            )
        elif v["paid"]:
            require(
                t["reason"] == "continue" and t["time"] - t["begin"] == charge,
                "repeated payment",
            )
        else:
            step = next(
                z
                for z in x["trace"]
                if z["type"] == "shaft"
                and z["direction"] == "down"
                and z["who"] == t["id"]
                and z["time"] >= t["begin"]
            )
            die = roll(
                x["q"]["seed"],
                20,
                "crag-deal",
                "shaft",
                "down",
                t["id"],
                step["attempt"],
            )
            total = die + step["bonus"]
            delay = 6 if total <= 5 else 600 if total < 10 else charge
            require(
                die == step["die"]
                and step["result"] == t["reason"]
                and t["time"] >= t["begin"] + delay,
                "missed climb",
            )
        clock = t["time"]
        reach.add(v["id"])
        require(set(t["crew"]) == reach, "teleported ally")
    if x["parley"] == "returned-from-base":
        escape = next(t for t in x["trace"] if t["type"] == "cleared-side-passage")
        require(
            escape["time"] >= clock + 36
            and x["legs"][-1]["to"] == "village"
            and x["cut"] <= 259200
            and set(escape["crew"]) <= reach
            and len(log) == len(pending),
            "incomplete return",
        )


def validate(orig, x, mode):
    start, line, brief = preflight(orig, x, mode)
    leader = line[0]
    ihead = PEOPLE.index(leader)
    turns = {(t["rd"], t["ord"]): t for t in room(x) if t["phase"] == "turn"}
    initial = [t["seat"] for t in room(orig) if t["rd"] == 1 and t["phase"] == "turn"]
    require(
        [t["seat"] for t in room(x) if t["rd"] == 1 and t["phase"] == "turn"][
            : min(1, len(initial))
        ]
        == initial[:1],
        "changed initiative",
    )
    log = events(x)
    last = (-1, -1, -1)
    messages = {}
    clash = {}
    look = {}
    calls = []
    pending = set()
    for j, t in enumerate(log):
        op = t["type"]
        key = where(t)
        require(when(t) >= last and key in turns, "undated response")
        z = turns[key]
        require(z["at"] == t["at"] and z["seat"] == t["seat"], "wrong turn")
        last = when(t)
        if t["seat"] in range(4):
            require(z["ready"][0] > 0, "unconscious action")
        if op == "word":
            facts = t["report"]
            require(
                t["id"] == leader
                and t["seat"] == ihead
                and t["revision"] == bool(calls),
                "wrong speaker",
            )
            require(
                facts["fit"] == sum(m["fit"] for m in brief)
                and facts["hasWord"] == any(m["aid"] for m in brief),
                "foreign briefing",
            )
            require(
                t["word"] == ("help" if calls else order(facts, mode))
                and (not calls or calls == ["back"]),
                "changed instructions",
            )
            calls.append(t["word"])
            require(
                log[j + 1]["type"] == "heard"
                and log[j + 1]["word"] == t["word"]
                and where(log[j + 1]) == key,
                "unheard word",
            )
        if op == "heard":
            audience(x["q"], t, mode)
            if t["word"] == "clash":
                require(
                    log[j + 1]["type"] == "strike"
                    and log[j + 1]["guard"] == t["who"]
                    and where(log[j + 1]) == key
                    and any(who == t["who"] for who, _ in z["actions"]),
                    "invented attack",
                )
            for receiver in t["receipts"]:
                if receiver["heard"]:
                    (clash if t["word"] == "clash" else messages)[receiver["id"]] = t
        if op == "look":
            require(
                t["moved"] in (10, 20) and (not t["downed"] or t["seen"]),
                "claimed sight",
            )
            look[key] = t
        if op == "answer":
            ctx = t["facts"]
            who = t["id"]
            m = messages.get(who)
            sonic = clash.get(who)
            require(
                ctx["message"] == (m["word"] if m else None)
                and ctx["clash"] == bool(sonic)
                and ctx["expired"]
                == (t["at"] - (m["at"] if m else start) >= (12 if m else 6))
                and ctx["afterOrder"] == bool(m and sonic and where(sonic) > where(m)),
                "knowledge mismatch",
            )
            plan = reply(ctx, mode)
            if key in look:
                require(
                    plan == "look"
                    and t["depth"] == 5
                    and t["moved"] == look[key]["moved"],
                    "unpaid peek",
                )
                if look[key]["downed"]:
                    plan = "check"
            require(
                t["answer"] == plan and who == PEOPLE[t["seat"]], "unsignalled release"
            )
        if op in ("descent", "blocked"):
            check_motion(t, mode, z, x["q"])
            if (
                op == "descent"
                and mode in ("correct", "react")
                and t["id"] == leader
                and t["kind"] == "slow"
            ):
                m = log[j + 1]
                require(
                    m["type"] == "word"
                    and m["word"] == "help"
                    and m["report"]["slow"]
                    and m["revision"]
                    and where(m) == key,
                    "delayed warning",
                )
            if op == "descent" and t["kind"] != "slow":
                pending.add(key)
        if op in ("lower", "landing"):
            require(key in pending, "unpaid motion")
            pending.remove(key)
        if op == "approach-lip":
            require(0 <= t["spent"] <= t["pace"], "guard movement")
            if t["atMouth"] and t["hp"] > 0:
                require(
                    any(
                        e["type"] == "strike"
                        and e["below"]
                        and e["guard"] == t["id"]
                        and where(e) == key
                        for e in log[j + 1 :]
                    ),
                    "lost strike at the lip",
                )
        if op == "descent-impact":
            face = roll(
                x["q"]["seed"], 6, "crag-deal", "fall", "down", t["id"], t["attempt"]
            )
            require(
                key in pending
                and t["face"] == face
                and t["damage"] == (0 if t["reduced"] else face),
                "changed shaft damage",
            )
        if op == "reaction-window":
            require(
                t["ward"]
                == any(
                    actor == t["id"] and act == "Disengage"
                    for actor, act in z["actions"]
                ),
                "unpaid protection",
            )
    require(not pending, "incomplete movement")
    check_home(x)
    return digest([start, line, brief, room(x)[0]])
