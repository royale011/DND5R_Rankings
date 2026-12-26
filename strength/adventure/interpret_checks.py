"""Reconstruct which requests were intelligible, answered and witnessed, in initiative order."""

from collections import Counter
from functools import lru_cache

from . import interpret_fight as f
from . import lifeline_grid as board
from . import lifeline_requests as old
from .chain_catalog import require
from .field_challenges import Check
from .fort_map import cells, ray
from .grid_policy import RangeConflict, consistent


@lru_cache(30000)
def link(mode, a, n, b, m, feet, limit):
    src, dst = cells(a, n), cells(b, m)
    distances = [(board.feet(mode, x, y), ray(x, y, board.TRACK) is not None) for x in src for y in dst]
    consistent(
        all(t in board.TRACK for t in src + dst)
        and min(d for d, _ in distances) == feet
        and feet > 0
        and any(clear and d <= limit for d, clear in distances),
        "invalid message range",
    )


def validate(mode, row, arm, hero, *, speaker=None, fluent=0):
    v, note, messages, _, order = row
    z = dict(zip(f.FIELDS, v, strict=True))
    out = Counter(old.profile(z, hero))
    f.play.reconcile(Counter(z), note)
    require(len(order) == len(set(order)) == 10 and set(range(7)) <= set(order), "missing initiative")
    policy = f.ARMS[arm]
    owner = z["actor"] - 1
    if z["trip"]:
        require(
            owner == note["operator"] == note["owner"]
            and z["present"] == sum(1 << (i - 4) for i, *_ in note["passengers"] if i >= 4),
            "wrong caster",
        )
    start = (z["signal"], order.index(note["call"][1])) if z["signal"] else None
    require(
        (start is not None) == ("call" in note) and (not start or note["call"][0] == start[0]),
        "signal mismatch",
    )
    stop = (note["round"], order.index(owner)) if z["trip"] else (61, 0)
    out.update(
        call=int(bool(start)),
        ezSafe=int(bool(z["patrol"] & 4)),
        ezDead=int(bool(z["patrolDead"] & 4)),
        ezAboard=int(bool(z["present"] & 4)),
        laterSlot=z["laterSlot"],
        laterScroll=z["laterScroll"],
    )
    offers = set()
    actions = set()
    votes = {}
    awaiting = None
    previous = start
    confirmed = 0
    heard = set()
    by_actor = {}
    mind = {(t, i, j): (die, before, after) for t, i, j, die, before, after in note.get("mind", ())}
    require(len(mind) == len(note.get("mind", ())), "duplicate retry")
    for t, pos, i, kind, at, people, data in messages:
        when = t, pos
        require(
            start and 1 <= t <= 60 and 0 <= pos < 10 and order[pos] == i and previous <= when < stop,
            "message outside turn",
        )
        previous = when
        listeners = [q[0] for q in people]
        who = listeners[0]
        require(
            i in range(7) and len(set(listeners)) == len(listeners) and i not in listeners, "bad listeners"
        )
        for j, point, d in people:
            require(
                j in range(7)
                and (
                    kind == "reply"
                    or f.understands(i, j, policy)
                    or (speaker is not None and (i, j) == (speaker, 6))
                    or (j == 6 and i < 4 and fluent >> i & 1)
                ),
                "missing language",
            )
            link(
                mode,
                tuple(at),
                1 + (i == 6),
                tuple(point),
                1 + (j == 6),
                d,
                60 if kind == "reply" else policy.radius,
            )
        if kind == "offer":
            require(
                i in policy.speakers and not policy.introduced and all(j < 4 for j in listeners),
                "unverified offer",
            )
            offers.update((j, i) for j in listeners)
            out["offer"] = 1
            continue
        if kind == "reply":
            require(
                not policy.instant
                and i in votes
                and votes[i][0] < when
                and data == [votes[i][1]]
                and all(h < 4 for h in listeners),
                "no prior decision",
            )
            if data[0]:
                for h in listeners:
                    require((i, h) not in heard, "same answer twice")
                    heard.add((i, h))
                    if h == owner:
                        confirmed |= 1 << (i - 4)
            if i == 6 and not out["answer"]:
                out.update(answer=1, nod=data[0], sameRound=int(t == votes[i][0][0]))
            continue
        if kind == "repeat":
            require(
                awaiting
                and not policy.direct
                and i in awaiting[1]
                and listeners == [6]
                and awaiting[0] < when
                and data == [int(policy.cost == "action")]
                and 6 not in votes,
                "late relay",
            )
            votes[6] = when, awaiting[2]
            out.update(
                relayed=1,
                yaris=int(i == 4),
                tilda=int(i == 5),
                sameRelay=int(t == awaiting[0][0]),
                relayRounds=t - awaiting[0][0],
                paidRelay=data[0],
                ezPassed=awaiting[2],
            )
            awaiting = None
            if not data[0]:
                continue
        require(when not in actions, "duplicate paid action")
        actions.add(when)
        if kind == "repeat":
            continue
        require(kind in ("request", "peer", "send"), "unknown action")
        peer = kind == "peer"
        if peer:
            require(
                policy.cost in ("peer", "trusted")
                and i in policy.speakers
                and listeners == [6]
                and list(data[0]) == list(Check(0, advantage=policy.cost == "trusted")),
                "borrowed persuasion",
            )
            out["peer"] = 1
        else:
            require(i < 4, "unknown persuader")
            out["pcActions"] += 1
            out["ownActions"] += i == hero
        test, a, b, ok = data
        success = f.ask.willing(Check(*test), "single", a, b)
        target = 6 if kind == "send" else who
        if (t, i, target) in mind:
            die, before, after = mind.pop((t, i, target))
            require(
                kind == "request" and not success and 1 <= die <= 10 and 1 <= before <= 4,
                "invalid Tactical Mind",
            )
            success = max(test[1], a, b) + test[0] + die >= 15
            require(after == before - int(success), "invalid wind payment")
            out.update(mind=1, wind=int(success), ownMind=int(i == hero), ownWind=int(success and i == hero))
        require(
            ok == int(success) and target in f.ask.ROSTER and target not in by_actor, "duplicate or bad check"
        )
        by_actor[target] = i
        if kind == "send":
            require(
                policy.cost in ("brief", "action")
                and all(j in policy.speakers and (policy.introduced or (i, j) in offers) for j in listeners),
                "unconfirmed interpreter",
            )
            awaiting = when, listeners, ok
            out["sent"] = 1
        else:
            require(listeners == [target], "one appeal per person")
            votes[target] = when, ok
            if ok and policy.instant:
                confirmed |= 1 << (target - 4)
            if target == 6:
                out["ezPassed"] = ok
    require(
        not mind and not (z["present"] & ~confirmed) and not (z["present"] & ~z["patrol"]),
        "missing permission",
    )
    out.update(
        rolls=len(votes),
        passes=sum(q[1] for q in votes.values()),
        attempts=len(by_actor),
        any=int(bool(votes)),
        agreements=confirmed.bit_count() if z["trip"] else 0,
        ownOK=sum(q[1] for j, q in votes.items() if by_actor[j] == hero),
        allWilling=int(all((i, hero) in heard for i in f.ask.ROSTER))
        if not policy.instant
        else int(confirmed == 7),
        pending=int(bool(awaiting)),
        unanswered=int(6 in votes and not out["answer"] and not policy.instant),
        seenByCaster=int(bool(z["trip"] and confirmed & 4)),
    )
    board.audit(mode, note)
    return out


def checked(mode, row, arm, hero, **kwargs):
    try:
        return validate(mode, row, arm, hero, **kwargs), None
    except RangeConflict as error:
        return Counter(old.profile(dict(zip(f.FIELDS, row[0], strict=True)), hero)), str(error)
