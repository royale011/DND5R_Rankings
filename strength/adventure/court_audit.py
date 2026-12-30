"""Independent checks for the search, relief roster, handoffs and V9 beat."""

from collections import Counter

from . import court_watch as court
from . import handoff_audit as history
from . import truce_audit as talk
from .chain_catalog import require
from .validation import digest

HOMES = ("cell32b", "cell32c", "cell32se", "cell32sw")
SQUAD = {f"{species}35-{j}" for species in ("orc", "gnoll") for j in range(1, 6)}
LEAD = "relief-orc35-1"
SCOUTS = {LEAD, "relief-gnoll35-1"}
RESERVE = {"relief-" + g for g in SQUAD}


def events(v, kind, table="research"):
    return [e for e in v.get(table, []) if e["kind"] == kind]


def response_die(q, g):
    mask = (1 << 32) - 1
    tag = ["vault/approach/v2", q["seed"], q["level"], "cell", g]
    x = int.from_bytes(bytes.fromhex(digest(tag))[:4], "little")
    x = ((x ^ (x >> 16)) * 0x85EBCA6B) & mask
    x = ((x ^ (x >> 13)) * 0xC2B2AE35) & mask
    x = (x ^ (x >> 16)) or 1
    x ^= (x << 13) & mask
    x ^= x >> 17
    x ^= (x << 5) & mask
    return 1 + (x >> 30)


def muster(v):
    q = v["q"]
    roster = list(court.HOMES)
    require([e["id"] for e in v["residents"]] == roster, "missing occupied cell")
    alarms = events(v, "court-response", "responses")
    moves = events(v, "court-awake", "responses")
    require(
        not alarms
        and not moves
        or len(alarms) == 4
        and {t["guard"] for t in alarms} == set(roster)
        and len({t["at"] for t in alarms}) == 1,
        "partial alert",
    )
    for e in alarms:
        g = e["guard"]
        require(
            response_die(q, g) == e["die"]
            and e["home"] == HOMES[roster.index(g)]
            and e["due"] == e["at"] + (1 + e["die"]) * 6
            and (e["reason"] == "visible intrusion") == (q["deployment"] == "count"),
            "unearned dispatch",
        )
        came = [z for z in moves if z["guard"] == g]
        require(len(came) == int(e["due"] <= v["at"]), "absent or premature sleeper")
        if came:
            post = (
                "mouth" + str(roster.index(g))
                if q["deployment"] == "doors"
                else "post32"
            )
            require(
                came[0]["foot"] == post
                and came[0]["origin"] == e["home"]
                and came[0]["at"] == e["due"] == came[0]["due"],
                "early fire",
            )
    shots = Counter()
    for when, who, n, parts in v["salvos"]:
        shots[who] += 1
        require(
            shots[who] == n
            and 1
            <= len(parts)
            <= (3 if who == "troll35" else 2 if who.startswith("thayan") else 1),
            "volley",
        )
        if who in roster:
            require(any(e["guard"] == who and e["at"] <= when for e in moves), "asleep")
        for j, (target, hp, amount, left, critical) in enumerate(parts):
            require(hp > 0 and amount >= 0 and left == max(0, hp - amount), "damage")
            if j:
                require(
                    (parts[j - 1][0] == target) == bool(parts[j - 1][3]), "lost target"
                )
            if who in roster:
                k = (1 + int(critical)) * (3 if who == "evoker" else 1)
                require(
                    not critical and amount == 0 or k <= amount <= k * 10,
                    "wrong fire bolt",
                )


def gate(v):
    # The old verifier requires one specific key and the old assembly point.
    # Verify its unchanged channels separately, never substitute a fictitious key.
    require(not v["rankEligible"] and not v["problem"], "missing coverage")
    talk.speech(v | {"books": events(v, "reading-complete")})
    talk.flight(v)
    if "tokens" not in v:
        history.gate({k: x for k, x in v.items() if k != "salvos"})
    else:
        item = v["key"]["id"]
        require(
            item in ("rebel-key", "key-35")
            and v["key"] == next(e["position"] for e in v["tokens"] if e["id"] == item),
            "different object",
        )
        if v["passed"]:
            require(
                v["proof"]["key"] == item
                and v["reusable"]
                and v["proof"]["custodian"] == v["key"]["holder"] == "follow-lead"
                and {
                    e[1]
                    for e in v["receipts"]
                    if e[2] == "cross-black"
                    and e[1].startswith("follow-")
                    and e[0] <= v["proof"]["at"]
                }
                == {"follow-lead", "follow-partner"}
                and any(
                    e[2] == "give" and e[5:7] == ["follow-lead", item]
                    for e in v["receipts"]
                ),
                "no real receipt",
            )
        require(v["passed"] == bool(v["proof"]), "false receipt")
        # All other gate rules are independent of the identity of the pendant.
        # Check the actual record, including the faces and support windows.
        require(all(p["id"] == "wizard" for p in v["phases"]), "unexpected replacement")
        attempts = [e for e in v["receipts"] if e[2] == "disrupt"]
        seen = Counter()
        for event, (t, actor, g, mod, floor, faces, adv, total) in zip(
            attempts, v["rolls"], strict=True
        ):
            seen[g] += 1
            expected = [
                history.draw(
                    [
                        "vault/transfer/v1",
                        v["q"]["seed"],
                        v["q"]["level"],
                        g,
                        seen[g],
                        "arcana",
                        k,
                    ],
                    "little",
                )
                for k in range(1 + int(adv))
            ]
            require(
                event[:4] == [t, "wizard", "disrupt", "main"]
                and event[5] == g
                and actor == "wizard"
                and adv
                == any(
                    e[2] == "cast-dispel-magic" and e[5] == g and 0 <= t - e[0] <= 60
                    for e in v["receipts"]
                )
                and faces == expected
                and mod == 9
                and floor == 1
                and total == mod + max(faces),
                "wrong check",
            )
        require(
            {e[2] for e in v["rolls"] if e[-1] >= 15} == set(v["halted"]),
            "unsupported node",
        )


def doors(v):
    q = v["q"]
    seen = events(v, "court-sight")
    tries = events(v, "checked-room")
    if not tries:
        require(
            not events(v, "reading-start") and not events(v, "reading-complete"),
            "unvisited shelves",
        )
        return
    directions = (
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 0]
        if not q["seed"] % 2
        else [0, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1]
    )
    require(
        any(
            e["actor"] == "wizard"
            and e["point"] == "area32"
            and e["at"] < tries[0]["at"]
            for e in seen
        )
        and any(
            t[2] == "interview" and t[4] == "kelson" and t[0] < tries[0]["at"]
            for t in v["activity"]
        ),
        "no reason to search",
    )
    require(
        [e["door"] for e in tries] == ["d" + str(i) for i in directions[: len(tries)]],
        "used hidden map",
    )
    moves = events(v, "walk-study")
    require(
        all(m["remaining"] >= 0 and m["feet"] > 0 for m in moves), "overspent movement"
    )
    for e, n in zip(tries, directions):
        expect = {"A": "desk", "D": "library"}.get(court.KEY[n], "quarters")
        require(
            e["point"] == "survey-" + e["door"]
            and e["actor"] == "wizard"
            and e["kindSeen"] == expect
            and any(
                t[:5] == [e["at"], "wizard", "open-quarter", "main", "completion"]
                and t[-1] == e["door"]
                for t in v["expenses"]
            )
            and any(
                m["actor"] == "wizard" and m["to"] == e["point"] and m["at"] <= e["at"]
                for m in moves
            ),
            "not on site",
        )
    pending = {}
    read = set()
    hit = False
    credit = Counter()
    for e in v["research"]:
        method = e["kind"]
        if method == "checked-room":
            require(not hit, "search after discovery")
        if not method.startswith("reading-"):
            continue
        k = e["door"]
        require(
            not hit and k in ("d6", "d9") and k not in read and e["actor"] == "wizard",
            "double reading",
        )
        if method == "reading-start":
            require(
                not pending
                and any(
                    t["door"] == k and t["kindSeen"] == "library" and t["at"] <= e["at"]
                    for t in tries
                )
                and any(
                    m["actor"] == "wizard"
                    and m["to"] == "shelf-" + k
                    and m["at"] <= e["at"]
                    for m in moves
                ),
                "unopened library",
            )
            if q.get("company") == "pair":
                require("cleric" in e["companions"], "phantom escort")
            require(e.get("retained", 0) == credit[k], "invented bookmark")
            pending[e["action"]] = e
            continue
        start = pending.pop(e["action"])
        require(start["door"] == k and e["start"] == start["at"], "stale timer")
        elapsed = e["at"] - e["start"]
        broken = method == "reading-broken"
        require(
            [
                e["at"],
                "wizard",
                "read-quarter",
                "exclusive",
                "interruption" if broken else "completion",
                e["action"],
                k,
            ]
            in v["expenses"],
            "unpaid research",
        )
        if broken:
            require(
                0 < elapsed < 3600
                and any(
                    t["at"] == e["at"] for t in events(v, "patrol-contact", "patrol")
                ),
                "no actual interruption",
            )
            if q.get("company") == "resume":
                credit[k] += elapsed
        else:
            require(
                elapsed + credit[k] == 3600
                and (
                    e["before"] == e["after"]
                    or (
                        "pause" in q
                        and e["before"] == v["hours"][0]["values"]
                        and e["after"] == v["hours"][1]["values"]
                    )
                ),
                "free rest or reading",
            )
            hit = q["source"] == k
            require(
                (e["given"] == ["vault3", "vault4"]) == hit and len(e["given"]) == 2,
                "wrong shelf",
            )
            read.add(k)
    require(
        not pending and hit == ("need-disruption" in v["knowledge"]["wizard"]),
        "unearned method",
    )
    if v["phases"]:
        require(
            hit
            and any(
                m["to"] == "area31"
                and m["actor"] == "wizard"
                and m["at"] <= v["start"]["at"]
                for m in moves
            ),
            "did not return",
        )


def patrol(v):
    q = v["q"]
    loss = events(v, "squad-lost", "patrol")
    require(len(loss) == int(len(v["scuffle"]) == 10), "false replacement")
    if not loss:
        return
    (lost,) = loss
    require(
        {i for at, i in v["scuffle"]} == set(lost["soldiers"]) == SQUAD
        and lost["at"] == max(t for t, g in v["scuffle"])
        and lost["arrival"] == lost["at"] + q["lag"]
        and 0 < q["lag"] <= 3600,
        "time of loss",
    )
    reinf = events(v, "reinforcements", "patrol")
    require(
        len(reinf) == int(lost["arrival"] <= v["at"])
        and {x[0] for x in v["shiftEnd"]} == RESERVE,
        "lost squad",
    )
    if not reinf:
        require(all(x[1] == "reserve35" for x in v["shiftEnd"]), "early return")
        return
    (arrival,) = reinf
    require(
        arrival["at"] == lost["arrival"]
        and set(arrival["ids"]) == RESERVE
        and arrival["northClosed"],
        "wrong living roster",
    )
    orders = events(v, "patrol-order", "patrol")
    active = RESERVE if q["dispatch"] == "column" else SCOUTS
    route = "entrance" if q["dispatch"] == "column" else q["dispatch"]
    require(
        orders
        and set(orders[0]["detail"]) == active
        and orders[0]["at"] == arrival["at"] + 6
        and orders[0]["route"] == route,
        "invented detail",
    )
    position = {g: "post35" for g in RESERVE}
    last = {g: arrival["at"] for g in RESERVE}
    has = None
    open_at = None
    for e in v["patrol"]:
        k = e["kind"]
        t = e["at"]
        if k == "recovered-key":
            require(
                e["id"] == LEAD
                and e["point"] == position[LEAD]
                and has is None
                and e["item"] in ("key-35", "key-troll")
                and any(y[:4] == [t, LEAD, "relief-pickup", "main"] for y in v["duty"]),
                "free pickup",
            )
            has = e["item"]
        if k == "patrol-holds":
            require(
                has
                and e["item"] == has
                and e["point"] == position[LEAD] == "white35-rim",
                "unopened field",
            )
            open_at = t
        if k == "patrol-move":
            g = e["id"]
            require(
                g in active
                and position[g] == e["from"]
                and 0 < e["feet"] <= 30
                and t >= last[g] + 6
                and [t, g, "relief-step", "movement", e["to"]] in v["duty"],
                "teleporting patrol",
            )
            if e["to"] == "white32-rim":
                require(
                    open_at == t and position[LEAD] == "white35-rim", "unheld passage"
                )
            position[g] = e["to"]
            last[g] = t
        if k == "guard-search":
            require(
                position[LEAD] == "survey-" + e["door"]
                and [t, LEAD, "patrol-look", "main", None] in v["duty"],
                "remote check",
            )
    require(
        all(position[g] == point for g, point, hp, dead in v["shiftEnd"]),
        "duplicated guards",
    )
    require(all(t >= arrival["at"] for t, *_ in v["duty"]), "early guard action")
    if has:
        key = (
            v["remnant"]
            if has == "key-35"
            else next(x["position"] for x in v["tokens"] if x["id"] == has)
        )
        require(
            key["holder"] in (LEAD, None) and key["at"] == position[LEAD],
            "foreign pendant",
        )


def token(v):
    q = v["q"]
    payment = v["retrievals"]
    collected = [x for x in payment if x[1:3] == ["rogue", "take"] and x[4] == "key-35"]
    require(len(collected) <= int(q["token"] != "leave"), "fake acquisition")
    if collected:
        t = collected[0][0]
        run = [(r[2], r[3], r[4]) for r in payment if r[0] == t and r[1] == "rogue"]
        require(
            run
            == [
                ("cunning-dash", "bonus", None),
                ("dash", "main", None),
                ("walk", "movement", "near35"),
                ("walk", "movement", "post35"),
                ("take", "free", "key-35"),
                ("walk", "movement", "near35"),
                ("walk", "movement", "area35"),
            ],
            "unpaid sprint",
        )
        require(
            len(v["access"][0]) >= 2 and "Hall of Necromancy" in v["access"][0][1],
            "not touched",
        )
    if v["key"]["id"] == "key-35":
        require(
            q["token"] in ("use", "both")
            and collected
            and any(
                e[1:] == ["rogue", "give", "free", "key-35", "wizard"]
                and e[0] > collected[0][0]
                for e in payment
            )
            and any(e[1:5] == ["wizard", "stow", "free", "rebel-key"] for e in payment)
            and not any(e[2] == "contact-stone" for e in payment)
            and len(v["access"][1]) > 1,
            "unknown keys",
        )
    for pickup in events(v, "recovered-key", "patrol"):
        require(
            not any(e[2] == "take" and e[4] == pickup["item"] for e in payment),
            "duplicate pickup",
        )


def museum(v):
    history.gallery(v, True)
    q = v["q"]
    if not v["route"].get("departure"):
        return
    team = {"ore-guard", "ore-partner"}
    initial = q["opening"]
    posts = {who: z for t, who, phase, z in v["duty"] if phase == "post" and t == 7200}
    require(
        set(posts) == team
        and sorted(posts.values())
        == (["archaeology", "ore"] if initial == "split" else [initial] * 2),
        "changed starting patrol",
    )
    waits = [e for e in v["timeline"] if e[2] == "listen-at-door"]
    n = (
        0
        if q["decision"] in ("immediate", "delay")
        else 1
        if q["decision"] == "listen" and initial == "ore"
        else 2
    )
    departure = 7200 + 306 * (1 if q["decision"] == "delay" else n)
    require(
        len(waits) == n
        and v["route"]["departure"] == departure
        and all(
            e[0] == 7200 + 306 * (i + 1) and e[1] == v["route"]["opener"]
            for i, e in enumerate(waits)
        ),
        "wrong listener time",
    )
    if waits:
        for i, w in enumerate(waits):
            cue = next(e for e in v["duty"] if e[0] == w[0] and e[2] == "listen")
            require(
                cue[1] == w[1]
                and cue[3]
                == (q["decision"] == "listen" and initial != "split" and i + 1 == n),
                "unsupported signal",
            )
        for k in team:
            moves = [
                e
                for e in v["duty"]
                if e[1] == k and e[2] == "routine" and e[0] <= departure
            ]
            require(
                len(moves) == n
                and all(
                    e[0] == 7200 + (j + 1) * 300 and (e[3] == posts[k]) == bool(j % 2)
                    for j, e in enumerate(moves)
                ),
                "mistimed rotation",
            )
    require(
        any(e[2] == "compare-stones" and e[0] < 3600 for e in v["timeline"]),
        "map gave the substitute",
    )


def rest(v):
    q = v["q"]
    start, end = v["hours"]
    require(
        start["kind"] == "pause-before"
        and end["kind"] == "pause-after"
        and start["at"] + 3600 == end["at"]
        and start["alert"] == 1
        and end["alert"] == 2 == v["alert"]["project"]
        and v["alert"]["book"] == 0,
        "wrong alert clock",
    )
    who = set() if q["pause"] == "delay" else {"cleric", "warlock", "rogue"}
    if q["pause"] == "light":
        who.add("wizard")
    require(
        sorted(v["recovery"])
        == sorted(
            [
                [end["at"], i, "read-quarter" if i == "wizard" else "short-rest"]
                for i in who
            ]
        ),
        "unearned recovery",
    )
    first = events(v, "reading-complete")[0]
    require(
        first["at"] == end["at"]
        and first["start"] == start["at"]
        and first["before"] == start["values"]
        and first["after"] == end["values"],
        "no simultaneous study",
    )
    for a, b in zip(start["values"], end["values"], strict=True):
        require(
            a[0] == b[0]
            and 0 < a[1] <= b[1]
            and a[3] >= b[3] >= 0
            and (a == b or a[0] in who),
            "wrong reader or rest",
        )
        require(a[2] == b[2] or a[0] in ("wizard", "warlock"), "wrong spell recovery")


def substitute(v):
    for phase in v["phases"]:
        if phase["id"] != "warlock":
            continue
        require(
            phase["attempts"] and phase["stop"] != "unavailable", "lost book report"
        )
        seq = dict(phase["sequence"])
        require(
            seq["voice"]["why"]
            and seq["voice"]["how"]
            and not seq["voice"]["holds"]
            and seq["key"]["holds"]
            and seq["voice"]["at"] >= seq["initial"]["at"] + 6
            and "need-disruption" in v["knowledge"]["warlock"],
            "unpaid knowledge",
        )
        require(
            any(
                e[2] == "report"
                and e[1] == "wizard"
                and e[5] == "warlock"
                and e[0] == seq["voice"]["at"]
                for e in v["receipts"]
            ),
            "no actual report",
        )


def check(v):
    muster(v)
    gate(v)
    if "research" in v:
        doors(v)
    if "patrol" in v:
        patrol(v)
    if "tokens" in v:
        token(v)
    if "hours" in v:
        rest(v)
