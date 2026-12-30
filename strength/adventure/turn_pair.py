"""Compare actual healing opportunities without turning lost turns into new score terms."""

from collections import Counter

from . import turn_delay as delay
from . import turn_ledger as ledger
from .chain_catalog import require
from .validation import digest


def mark(x, site):
    return delay.offer(x, site)


def follow(item, op):
    return next(
        d
        for d in item
        if d["visit"] == op["visit"]
        and d["patient"] == op["patient"]
        and d["step"] == op["drop"]
    )


def redirection(after, op):
    t = after["turnLedger"][op["visit"]]["turns"][op["step"]]
    if not any(k[1] == "Healing Word" for k in t["spells"]):
        return ""
    require(op["where"] == "street", "unexpected deferral")
    targets = [
        v["target"]
        for v in after["events"]
        if v["action"] == "Healing Word"
        and v["at"] == op["when"]
        and v["id"] == "cleric"
    ]
    require(
        len(targets) == 1 and targets[0] != ledger.PEOPLE[op["patient"]],
        "invalid substitute",
    )
    return targets[0]


def verify(before, after, op):
    require(op and op == after["deferred"], "no such deferral")
    v, i = op["visit"], op["step"]
    left = before["turnLedger"]
    right = after["turnLedger"]
    a = left[v]["turns"]
    b = right[v]["turns"]
    require(
        left[:v] == right[:v]
        and left[v]["name"] == right[v]["name"] == op["where"]
        and a[:i] == b[:i]
        and all(
            a[i][k] == b[i][k] for k in ("at", "rd", "ord", "seat", "start", "ready")
        ),
        "different history before healing",
    )
    require(
        a[i]["seat"] == 1
        and a[i]["ready"][0] > 0
        and sum(t[1] == "Healing Word" for t in a[i]["spells"]) == 1,
        "no actual offer",
    )
    if any(t[1] == "Healing Word" for t in b[i]["spells"]):
        require(bool(redirection(after, op)), "same person immediately healed twice")
    return digest([left[:v], a[:i], a[i]["start"], a[i]["ready"]])


def link(x, y, op, left, right):
    prefix = verify(x, y, op)
    now = follow(left, op)
    late = follow(right, op)
    require(
        now["aidStep"] == op["step"]
        and now["step"] < now["aidStep"]
        and all(
            now[k] == late[k]
            for k in ("at", "rd", "ord", "patient", "cause", "hp", "selfTurn")
        ),
        "changed patient",
    )
    # A true rescue of a turn requires the same next normal turn in both
    # histories. A different outcome that removes the turn stays separate.
    paired = (
        now["nextStep"] != ""
        and late["nextStep"] != ""
        and now["nextRound"] == late["nextRound"]
    )
    saved = paired and now["status"] == "before" and late["status"] == "miss"
    require(not saved or now["nextOrder"] == late["nextOrder"], "initiative moved")
    return {
        "prefix": prefix,
        "redirect": redirection(y, op),
        "room": now["room"],
        "patient": now["who"],
        "cause": now["cause"],
        "knocked": now["at"],
        "cast": op["when"],
        "turn": now["nextAt"],
        "castRound": now["aidRound"],
        "turnRound": now["nextRound"],
        "castOrder": now["aidOrder"],
        "turnOrder": now["nextOrder"],
        "action": now["used"],
        "regular": now["status"],
        "deferred": late["status"],
        "lateCast": late["aidAt"],
        "rejoined": late["recovery"],
        "timely": int(now["status"] == "before"),
        "paired": int(paired),
        "saved": int(saved),
        "eventual": int(saved and late["late"]),
        "natural": int(late["status"] == "natural"),
        "again": int(now["status"] == "redrop"),
        "noTurn": int(now["status"] == "closed"),
        "diedAtTurn": int(late["diesOnTurn"]),
        "tied": int(now["tie"]),
        **{k: int(saved and now["used"] == k) for k in ledger.RECORDED},
        "unspent": int(saved and now["used"] == "none"),
    }


def effects(x, events):
    # One initial turn per fall. Never charge every empty round waiting for
    # the recovery clock. Repeated falls of one actor remain distinct.
    t = Counter()
    for e in events:
        t[e["status"]] += 1
        t["late"] += e["late"]
        t["ties"] += e["tie"]
        t["attacks"] += int(e["status"] == "before" and e["used"] == "attack")
        t["stood"] += int(e["status"] == "before" and e["used"] != "none")
        t["stable"] += int(e["status"] == "miss" and e["stableAtTurn"])
        t["deathSave"] += int(e["status"] == "miss" and not e["stableAtTurn"])
        t["timelyWord"] += int(e["aidStep"] != "" and not e["late"])
    require(
        t["late"] <= t["miss"]
        and t["stable"] + t["deathSave"] == t["miss"]
        and sum(t[k] for k in ledger.STEPS) == len(events),
        "bad outcomes",
    )
    return dict(
        falls=len(events),
        **{
            k: t[k]
            for k in (
                *ledger.STEPS,
                "late",
                "ties",
                "stable",
                "deathSave",
                "timelyWord",
                "attacks",
                "stood",
            )
        },
    )


def episode(receipt, v):
    return {"receipt": receipt, **v}
