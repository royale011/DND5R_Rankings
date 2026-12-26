"""Validate the pre-removal rescue, costs and the exit after each additional touch."""

from collections import Counter
from itertools import pairwise

from strength.adventure import engine_retry as trial
from strength.adventure.chain_catalog import require
from strength.adventure.ironrot_grid import gap


def inherits(old, now):
    require(
        len(old) == len(now) == 5
        and old[0] < now[0]
        and old[1:3] == now[1:3]
        and old[4] == now[4],
        "invalid regroup",
    )
    for a, b in zip(old[3], now[3], strict=True):
        require(
            0 <= b[0] <= b[1] == a[1]
            and not (b[2] and b[0])
            and b[6][: len(a[6])] == a[6]
            and all(0 <= v <= u for u, v in zip(a[7], b[7], strict=True))
            and all(0 <= v <= dict(a[8])[k] for k, v in b[8]),
            "refresh during wait",
        )
        if a[2]:
            require(a == b, "dead actor charged")


def hand(base, entry):
    arm, stop, t, payer, roll, owner, hp, harm, when, contact, result = entry
    require(
        arm in trial.ORDER
        and t == base[0]
        and stop in ("needs-care", "bloodied", "failed", "removed"),
        "timing",
    )
    inherits(base, contact)
    spent = payer >= 0
    rank = 0
    if spent:
        require(arm == "dispel" and payer not in base[2] and payer < 4, "invalid payer")
        fees = [
            t[1]
            for t in contact[3][payer][6][len(base[3][payer][6]) :]
            if t[0] == "Dispel Magic"
        ]
        require(len(fees) == 1 and fees[0] in (3, 4, 5), "invalid payment")
        rank = fees[0]
    else:
        require(payer == -1 and roll == 0, "unfunded roll")
    safe = spent and roll >= 14
    active = owner >= 0
    require(
        active == (stop in ("failed", "removed")) and (not safe or stop == "removed"),
        "missing touch",
    )
    if active:
        require(
            owner not in contact[2]
            and hp > 0
            and contact[3][owner][0] == hp - harm
            and (safe or 2 * hp > contact[3][owner][1])
            and (
                harm == 0
                if safe
                else 1 <= harm <= 10
                if stop == "removed"
                else 2 <= harm <= 20
            ),
            "unpaid harm",
        )
    else:
        require(owner == -1 and not harm and hp is None, "attempt by absent actor")
    info = Counter(
        paid=spent,
        third=int(rank == 3),
        fourth=int(rank == 4),
        fifth=int(rank == 5),
        suppressed=safe,
        attempted=active,
        harm=harm,
        pendingAid=stop == "needs-care",
        reserve=stop == "bloodied",
        miss=stop == "failed",
        pickup=stop == "removed",
        delay=contact[0] - t,
    )
    require(
        (stop == "removed") == (result is not None) == (when is not None),
        "premature blast",
    )
    if result is not None:
        end = dict(
            zip(
                (*trial.FIELDS, "heroOut", "heroDead", "slot", "receipts"),
                result,
                strict=True,
            )
        )
        actual = trial.exit_masks.verify(end["receipts"], end["slot"], end)
        require(
            when == contact[0]
            and 0
            <= end["delivered"]
            == int(end["crossed"] > 0)
            <= end["atDoor"]
            <= end["pieceOut"]
            <= end["acquired"]
            == end["engine"]
            == 1
            and 0 <= end["crossed"] + end["dead"] <= 4
            and end["heroDead"] <= end["dead"]
            and end["arrived"] <= end["paid"]
            and end["totalSlots"] >= sum(len(p[6]) for p in contact[3]),
            "invalid exit",
        )
        info.update(
            sent=end["delivered"],
            piece=end["pieceOut"],
            safe=actual["selfSafe"] + actual["friends"],
            through=end["crossed"],
            dead=end["dead"],
            unknown=actual["open"],
            selfSafe=actual["selfSafe"],
            friends=actual["friends"],
        )
    return info


def receipt(base, first, series):
    if first[3] < 0:
        require(not series, "free reroll")
        return [hand(base, first)]
    require(
        len(series) == 20
        and first in series
        and all(
            x[3] == first[3] and x[4] == series[0][4] + i for i, x in enumerate(series)
        ),
        "missing face or outcome-selected payer",
    )
    return [hand(base, x) for x in series]


def recovery(mode, base, evidence, condition):
    victim, allies, near, rolls, hours, why, after = evidence
    inherits(base, after)
    require(
        why in ("dead", "wake", "wait", "expiry")
        and allies == 3 - len(base[2])
        and victim not in base[2]
        and base[3][victim][0] == 0
        and (hours == 0 or 1 <= hours <= 4 and after[0] >= base[0] + 600 * hours)
        and (why == "dead") == after[3][victim][2]
        and (why == "dead" or after[3][victim][0] == 1),
        "unverified patient",
    )
    if condition == "natural":
        require(all(d[0] == "death" for d in rolls), "intervention without help")
    used = set()
    steps = 0
    for j, d in enumerate(rolls):
        kind, turn, person, die, value = d[:5]
        require(
            1 <= die <= 20 and (turn, person) not in used and person not in base[2],
            "invalid turn",
        )
        used.add((turn, person))
        if kind == "death":
            require(person == victim, "foreign save")
            continue
        require(
            kind == "medicine"
            and person in near
            and person != victim
            and (value < 10 or j == len(rolls) - 1 and why == "wait"),
            "unbound aid",
        )
        origin, patient = base[4][person], base[4][victim]
        if condition == "adjacent":
            require(gap(mode, origin, patient) <= 5, "remote stabilization")
        if condition == "step":
            cost, trip = d[5:]
            blocked = [
                p for k, p in enumerate(base[4]) if k != person and k not in base[2]
            ]
            diagonal = sum(a[0] != b[0] and a[1] != b[1] for a, b in pairwise(trip))
            require(
                trip == trip[::-1]
                and origin == trip[0]
                and all(p in base[4] and p not in blocked for p in trip)
                and gap(mode, trip[len(trip) // 2], patient) <= 5
                and all(gap(mode, a, b) == 5 for a, b in pairwise(trip))
                and cost
                == 5
                * (len(trip) - 1 + (diagonal // 2 if mode == "alternating" else 0)),
                "bad rescue path",
            )
            steps += cost
    return Counter(
        n=1,
        death=int(why == "dead"),
        natural=int(why == "wake"),
        wait=int(why == "wait"),
        alone=int(not allies),
        hours=hours,
        accessible=int(bool(near)),
        walk=steps,
        paidWalk=int(steps > 0),
    )


def continued(base, entry, chain):
    total = hand(base, entry)
    for j, next_ in enumerate(chain):
        require(
            entry[1] == "failed"
            and next_[0] == "touch"
            and next_[3] < 0
            and next_[1] in ("failed", "removed")
            and next_[2] == entry[9][0]
            and next_[9][0] == next_[2] + 1,
            "unpaid retry or rerolled removal",
        )
        info = hand(entry[9], next_)
        total["miss"] -= 1
        total.update(info)
        total["additional"] = j + 1
        entry = next_
    if entry[1] == "failed":
        require(
            all(
                2 * p[0] <= p[1]
                for i, p in enumerate(entry[9][3])
                if i not in entry[9][2]
            ),
            "stopped while healthy",
        )
    return total
