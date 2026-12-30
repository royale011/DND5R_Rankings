"""Verify evidence without giving the deployment policy any outcome fields."""

from collections import Counter
from math import dist

from .chain_catalog import require
from .formation_metrics import check_order
from .road_trials import INFORMATION
from .validation import digest

CAST = ("wizard", "cleric", "warlock", "rogue")
MOD = {"wizard": (7, 5, 13), "warlock": (2, 5, 4), "rogue": (13, 10, 10)}
TESTS = {
    "Hide": ("Stealth", 15),
    "Search floor": ("Perception", 15),
    "Search wall": ("Perception", 20),
    "Study barrel image": ("Investigation", 15),
    "open-door": ("Athletics", 10),
}
FIELDS = ("Stealth", "Perception", "Investigation")


def face(seed, actor, at, index=0, size=20):
    seat = CAST.index(actor)
    turn = 1 + (at - 3630) // 6
    path = [
        "adventure/group/v1",
        "3A",
        seed,
        "3A",
        f"turn/{turn}/{seat}",
        seat + 1,
        index,
    ]
    return 1 + int.from_bytes(bytes.fromhex(digest(path))[:4], "little") * size // 2**32


def confirm_check(seed, e, actor):
    key, dc = TESTS[e["action"]]
    roll = face(seed, actor, e["at"])
    if "pairedAt" in e:
        require(
            e["discarded"] == roll
            and key == "Investigation"
            and actor == "warlock"
            and e["at"] == e["pairedAt"] + 6
            and "guidance" in e,
            "changed investigation turn",
        )
        roll = face(seed, actor, e["pairedAt"])
    floor = 10 if actor == "rogue" and key in FIELDS else 1
    mod = MOD[actor][FIELDS.index(key)] if key in FIELDS else -1
    total = max(floor, roll) + mod
    if "guidance" in e:
        require(
            actor == "warlock"
            and key == "Investigation"
            and e["unassisted"] == total
            and e["guidance"] == face(seed, actor, e["at"], 1, 4),
            "wrong Guidance",
        )
        total += e["guidance"]
    require(
        e["skill"] == key
        and e["dc"] == dc
        and e["faces"] == [roll]
        and e["modifier"] == mod
        and e.get("floor", floor) == floor
        and e["total"] == total
        and e["passed"] == (total >= dc),
        "unexpected check " + str([seed, actor, key, e["at"], total, e["total"]]),
    )


def walk(events, seat=None):
    last = {}
    costs = Counter()
    for record in events:
        at = record[0]
        if seat is None:
            _, who, a, b, d, c, left, _ = record
        else:
            _, a, b, d, c, left, _ = record
            who = seat
        require(
            last.get(who, a) == a
            and 0 < d <= c + 1e-6
            and c <= left + 1e-6
            and left <= 30 + 1e-6
            and abs(dist(a, b) - d) < 1e-6,
            "bad local movement",
        )
        last[who] = b
        costs[at, who] += c
    require(all(n <= 30 + 1e-6 for n in costs.values()), "duplicate movement")


def camp(r):
    s = r["spec"]
    a = INFORMATION[s["case"]]
    require(a == s["info"], "changed briefing")
    q = s["q"]
    m = r["message"]
    reply = a["ask"] and a["local"] and a.get("shared", True)
    source = "map" if a["map"] else "guide" if reply else None
    require(
        abs(m["feet"] - dist([602.5, -897.5, 0], [610, -900, 0])) < 1e-8
        and m
        == dict(
            speaker="cleric",
            heard=a["ask"],
            reply=reply,
            recipients=[{"id": actor, "source": source} for actor in CAST],
            feet=m["feet"],
            asked=a["ask"],
            at=3624,
            completed=3630 if a["ask"] else 3624,
        ),
        "unsourced directions",
    )
    moves = r["moves"]
    require(
        len(set(v["id"] for v in moves)) == len(moves)
        and all(
            source
            and v["heard"]
            and v["id"] in CAST[2:]
            and (
                (s["plan"] == "posts" and v["at"] == 3630 and not v["seen"])
                or (s["plan"] == "rotate" and v["at"] == 4530 and "force1" in v["seen"])
            )
            for v in moves
        ),
        "undiscovered turning or deployment",
    )
    if s["plan"] == "posts":
        require(len(moves) == (2 if source else 0), "missing assignment")
    require(
        {i for _, i, *_ in r["walks"]} == {d["id"] for d in moves}
        and all(
            0 < n <= cost + 1e-6 and cost <= budget + 1e-6
            for _, _, n, cost, budget in r["walks"]
        ),
        "unwalked post",
    )
    check_order(q, "post", r["prefix"]["ledger"])
    require(
        r["prefix"]["at"] == 4530
        and r["mark"]["at"] == 10230
        and r["mark"]["ledger"] == r["prefix"]["ledger"],
        "time or order",
    )
    return source


def transfer(v):
    out = v["report"]
    r = out["receipt"]
    received = False
    events = out["changes"]
    require([t[0] for t in events] in ([], ["take"], ["take", "drop"]), "map copied")
    if r:
        require(
            r["itemId"] == "d33-rift-map"
            and r["recipient"] == "camp-guide-01"
            and r["reliable"]
            and len(events) == 2
            and events[0][2] == events[1][2] == r["from"]
            and events[0][1] < events[1][1] <= r["at"] <= out["at"] <= 14430,
            "unearned delivery",
        )
        received = True
    return received


def local_exchange(stream, who):
    log = {x["action"]: x for x in stream}
    key = ["meet-start", "reach-camp", "reach-front", "meet-check"]
    if "ask-survivor" in log:
        key += ["ask-survivor", "describe-fall", "inspect companion", "take-over"]
        answer, verify = log["describe-fall"], log["inspect companion"]
        require(
            answer["recipient"] == who
            and answer["id"] == "cleric"
            and answer["signal"]["at"] < log["meet-start"]["at"]
            and answer["signal"]["point"] == verify["planned"] == verify["point"]
            and answer["distance"] <= 30
            and verify["inspected"]
            and verify["dead"]
            and verify["channel"] == "main"
            and dist(verify["point"], verify["from"]) <= 5 + 1e-7,
            "invented casualty report",
        )
    times = [log[n]["at"] for n in key]
    require(
        times == sorted(times)
        and times[0] > 10230
        and log["meet-start"]["wizardVisible"] is False
        and log["meet-check"]["decision"] == "check"
        and not log["meet-check"]["witness"]["visible"],
        "remote information",
    )


def examine(v, folder):
    seed = v["spec"]["q"]["seed"]
    exp = v.get("examination")
    if exp:
        stream = exp["track"]
        walk(exp["travel"])
        if (
            folder in ("clear", "team", "touch")
            or folder == "limited"
            and v["spec"]["terrain"] == "legacy"
        ):
            local_exchange(
                stream, "rogue" if folder in ("clear", "team", "touch") else "warlock"
            )
    elif "legs" in v:
        legs = v["legs"]
        who = "rogue" if folder == "scout" else "warlock"
        stream = [e | {"id": who} for e in legs["tests"]]
        walk(legs["travel"], who)
        local_exchange(legs["meeting"], who)
    else:
        return []
    count = Counter()
    for e in stream:
        name = e["action"]
        if name in TESTS:
            require(
                "pairedAt" not in e or folder == "matched", "unapproved borrowed die"
            )
            confirm_check(seed, e, e["id"])
            count[e["id"], name] += 1
        if name == "control Mage Hand":
            require(
                e["feet"] <= 30 + 1e-7
                and (
                    e.get("received")
                    or e.get("interaction") == "open unlocked cask"
                    and folder in ("probe", "touch")
                ),
                "unreachable paper",
            )
    if exp:
        require(
            all(val <= 1 or key[1] == "Hide" for key, val in count.items()),
            "blind search again",
        )
        fees = v["treatment"]["fees"]
        for event in stream:
            name = event["action"]
            if name in ("Guidance", "Invisibility", "Mage Hand"):
                require(
                    [event["at"], event["id"], name, event.get("rank", 0)]
                    in [row[:4] for row in fees],
                    "unpaid spell",
                )
            if name == "control Mage Hand" and event.get("received"):
                require(
                    event["inventoryActionId"] == v["report"]["changes"][0][3]
                    and event["pounds"] <= 10
                    and event["itemId"] == "d33-rift-map"
                    and abs(dist(event["from"], event["to"]) - event["feet"]) < 1e-6,
                    "invalid paper",
                )
        if v["report"]["receipt"]:
            require(
                any(
                    e["action"] == "read acquired map"
                    and e["id"] == v["report"]["receipt"]["from"]
                    and e["at"] < v["report"]["receipt"]["at"]
                    for e in stream
                ),
                "unread map",
            )
    return stream
