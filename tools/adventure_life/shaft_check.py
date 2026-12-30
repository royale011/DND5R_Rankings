"""Independent receipt checks for the level 13 colossus. Gate and safe exit stay separate."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from linked13 import ROLES
from power_grants import check
from strength.adventure import blast_corridor, blast_review, choice_giant, exit_masks
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from support_check import MASS, read, table
from support_report import ordered, profile_trace
from support_trial import sha

import shaft13


def valid(mask, delivered):
    require(
        len(mask) == 6 and all(type(t) == int and t in range(16) for t in mask),
        "invalid mask",
    )
    outside, hp, stable, lost, door, absent = mask
    require(
        not hp & stable
        and not lost & (hp | stable)
        and not outside & absent
        and not absent & ~lost
        and not door & ~outside
        and not outside & ~(hp | stable)
        and bool(door) == bool(delivered),
        "contradictory exit",
    )
    return outside, door, lost


def tally(mask, slot, delivered):
    safe, crossed, dead = valid(mask, delivered)
    hero = 1 << slot
    return Counter(
        safe=safe.bit_count(),
        heroSafe=int(bool(safe & hero)),
        allySafe=(safe & ~hero).bit_count(),
        crossed=crossed.bit_count(),
        heroThrough=int(bool(crossed & hero)),
        allyThrough=(crossed & ~hero).bit_count(),
        outsideOnly=(safe & ~crossed).bit_count(),
        dead=dead.bit_count(),
        unknown=4 - (dead | safe).bit_count(),
        heroDead=int(bool(dead & hero)),
        allyDead=(dead & ~hero).bit_count(),
        delivered=int(delivered),
    )


def settle(leg, post, actions, payments):
    # Interpret only the actual methods seen in the verified lighted passage.
    # New methods need their own payment witness before adding a lower-bound credit.
    who = post[3]
    ledgers = post[11]
    now = post[12]
    state = leg[4]
    locations = {p[0]: p[6][0] for p in state}
    left = leg[1]
    right = leg[2]
    loose = leg[3]
    payment = []
    receipts = Counter()
    healers = [e for e in actions if e[0] == "rescue"]
    learned = None
    slots = [list(x[7]) for x in ledgers]
    cast = [list(x[6]) for x in ledgers]
    awake = {p[0] for p in state if p[2]}
    lost = {p[0] for p in state if p[5]}
    local = [p[0] for p in state if p[1] == "inside" and p[6][2] == 0]
    for at, k, action, *data in post[10]:
        if action == "move":
            start, target, _, _ = data
            require(locations[k] == start and k in awake, "motion")
            locations[k] = target
        elif action == "look":
            require(locations[k] == data[0] and k in awake, "no searcher")
            learned = (k, data[0], at)
        elif action in ("second", "third"):
            require(
                learned == (k, locations[k], at - 1)
                and k == who
                and locations[k] == data[0],
                "no prior search",
            )
            if action == "second":
                require(
                    data[1] == left
                    and left in lost
                    and locations[left] == locations[k],
                    "second absent",
                )
                left = k
            else:
                require(loose and loose == [locations[k], 0, 0], "third absent")
                right = k
                loose = []
        elif action == "outside":
            require(locations[k] == -30 and k in awake, "not outside")
        elif action == "death":
            n, bonus, hp, stable, dead = data
            require(
                k in local and k not in lost and 1 <= n <= 20 and hp in (0, 1),
                "saving throw",
            )
            if hp:
                awake.add(k)
            if dead:
                lost.add(k)
        elif action == "medicine":
            patient, face, score = data
            require(
                k == who
                and patient in local
                and abs(locations[patient] - locations[k]) <= 5
                and 1 <= face <= 20,
                "invalid care",
            )
            receipts["checks"] += 1
        elif action == "wait":
            require(
                k in local and 1 <= data[0] <= 4 and k not in lost, "invalid recovery"
            )
            awake.add(k)
        elif action == "heal":
            require(
                k == who and k in awake and len(healers) == len(payments) == 1,
                "method needs review",
            )
            before, after = data
            require(len(before) == len(after) == len(local), "target count")
            victim = [
                j for j, (x, y) in enumerate(zip(before, after, strict=True)) if x != y
            ]
            require(len(victim) == 1, "ambiguous aid")
            j = victim[0]
            patient = local[j]
            action_name, actor, spell, minimum, rank = payments[0]
            require(
                action_name == "cast"
                and actor == k
                and minimum == 1
                and spell in ("Cure Wounds", "Healing Word")
                and 1 <= rank <= len(slots[k])
                and slots[k][rank - 1] > 0,
                "unpaid aid",
            )
            require(
                patient not in lost
                and before[j] == 0 < after[j]
                and patient not in awake
                and abs(locations[patient] - locations[k])
                <= (5 if spell == "Cure Wounds" else 60)
                and healers[0]
                == [
                    "rescue",
                    k,
                    patient,
                    "touch" if spell == "Cure Wounds" else "word",
                    after[j],
                ],
                "not this patient",
            )
            awake.add(patient)
            payment.append(payments[0])
            slots[k][rank - 1] -= 1
            cast[k].append([spell, rank])
            receipts["touch" if spell == "Cure Wounds" else "word"] += 1
            receipts["slot" + str(rank)] += 1
        else:
            raise ValueError("unknown corridor action")
    require(
        not loose
        and [left, right] == post[5:7]
        and all(j in awake and j in post[7] for j in (left, right)),
        "owner",
    )
    require(
        payment == payments
        and len(healers) == len(payment)
        and all(
            a[6] == b and a[7] == s for a, b, s in zip(now, cast, slots, strict=True)
        ),
        "slot ledger",
    )
    return receipts


def upper(leg, mask):
    _, a, b, loose, crew = leg
    require(
        max(crew[a][6][2], (loose or crew[b][6])[2]) == 85, "unreviewed shaft location"
    )
    return Counter(
        upper=1,
        upperOutside=bool(mask[0]),
        upperDead=mask[3] == 15,
        upperLive=mask[3] != 15,
    )


def certify(key, slot, raw, v):
    name, i, w, grid, task = key
    require(
        raw[:5] == list(key) and task == "colossus" and name in ROLES, "misplaced route"
    )
    no_road, (exit_details, cost, _) = raw[6]
    s = Counter(v["summary"])
    require(
        no_road is None
        and s["acquired"] == exit_details[6]
        and s["delivered"] == exit_details[7] == cost[5]
        and s["dead"] == exit_details[9]
        and s["totalSlots"] == exit_details[11],
        "prior completion",
    )
    choice_giant.check(s)
    orig = v["mask"]
    total = tally(orig, slot, s["delivered"])
    require(
        total["crossed"] == s["crossed"] == exit_details[8]
        and orig[4] == exit_details[12]
        and orig[3] == exit_details[13],
        "different survivors",
    )
    return outcome(key, slot, v)


def outcome(key, slot, v):
    name, i, w, grid, task = key
    s = Counter(v["summary"])
    choice_giant.check(s)
    orig = v["mask"]
    total = tally(orig, slot, s["delivered"])
    extra = Counter(
        starts=1,
        obtained=s["acquired"],
        atDoor=s["atDoor"],
        before=s["delivered"],
        affected=int(bool(s["blast"])),
        entered=s["engine"],
    )
    require(bool(v["entry"]) == bool(s["acquired"]), "pre-pickup")
    if not s["blast"]:
        require(set(v) == {"summary", "entry", "mask"}, "unearned retry")
        if s["acquired"] and not s["delivered"]:
            extra["noBlastHit"] += 1
            require(not orig[4] and (orig[0] | orig[3]) == 15, "unchecked escape")
            extra.update(upper(v["entry"], orig))
        elif not s["acquired"]:
            extra["beforeDead" if orig[3] == 15 else "beforeUnresolved"] += 1
        return total + extra
    at, a, b, loose, people = v["entry"]
    require(
        [q[0] for q in people] == list(range(4))
        and orig[0] == exit_masks.bits(q[0] for q in people if q[1] == "outside")
        and orig[3] == exit_masks.bits(q[0] for q in people if q[5])
        and orig[1] == exit_masks.bits(q[0] for q in people if q[2])
        and (sum(q[7] for q in people) == (0 if loose else 1))
        and (loose or people[b][7]),
        "origin custody",
    )
    changed = blast_review.land(people, loose, v["fall"])
    extra["fall"] = len(changed)
    extra["dropped"] = bool(v["fall"][1])
    after = v["land"]
    require(
        after[:3] == v["entry"][:3]
        and after[3] == ([*loose[:2], 0] if v["fall"][1] else loose),
        "fallen fragment",
    )
    next_mask = list(orig)
    for j, (old, new) in enumerate(zip(people, after[4], strict=True)):
        if j not in changed:
            require(old == new, "unearned change")
            continue
        notice = next(x for x in v["fall"][0] if x[0] == j)
        require(
            v["prior"][j]
            and old[6][2] > 0
            and new[6] == [old[6][0], 0, 0]
            and old[0:5] == new[0:5]
            and new[5] == notice[7]
            and new[9] == notice[6],
            "unpaid fall",
        )
        if new[5]:
            next_mask[3] |= 1 << j
            next_mask[2] &= ~(1 << j)
    extra["fallFatal"] = (next_mask[3] & ~orig[3]).bit_count()
    total = tally(next_mask, slot, s["delivered"])
    if s["delivered"]:
        require("post" not in v, "second reward")
        return total + extra
    lower = blast_corridor.eligible(after)
    require(("post" in v) == bool(lower and orig[0]), "missing ground")
    if not lower:
        require("alone" not in v, "unknown scene")
        extra.update(upper(after, next_mask))
        return total + extra
    extra["lower"] = 1
    if "post" not in v:
        require(not orig[0] and (("alone" in v) ^ ("mobileBelow" in v)), "no rescuer")
        extra["noRescuer"] = 1
        if "alone" in v:
            for i, rolls, hp, stable, dead in v["alone"]:
                require(
                    after[4][i][6][2] == 0
                    and len(rolls) <= 5
                    and int(bool(hp)) + stable + dead == 1,
                    "unearned recovery",
                )
                if dead:
                    next_mask[3] |= 1 << i
                if stable:
                    next_mask[2] |= 1 << i
                if hp:
                    next_mask[1] |= 1 << i
            total = tally(next_mask, slot, 0)
        extra["lowerDead" if total["dead"] == 4 else "lowerUnresolved"] += 1
        return total + extra
    item = v["post"]
    scope = blast_review.follow(after, next_mask, item, slot)
    check(name, slot, v["extra"], profile=i, share=w)
    extra.update(settle(after, item, v["actions"], v["extra"]))
    extra.update(
        helper=scope["rescues"],
        walk=scope["walked"],
        wait=scope["waited"],
        foundSecond=scope["second"],
        foundThird=scope["third"],
        newReceipt=scope["completed"],
        moreDeaths=scope["subsequentDeaths"],
    )
    for p, old, new in zip(after[4], item[11], item[12], strict=True):
        require(
            p[2] == old[0]
            and p[5] == old[2]
            and p[4] == old[3]
            and old[1] == new[1]
            and (not old[2] or new[2]),
            "injury after blast",
        )
    for event in v["actions"]:
        if event[0] in ("spark", "preserve"):
            require(
                event[2] == event[3] + 1 and event[1] == item[3], "no authorized owner"
            )
            extra[event[0]] += 1
    if not scope["completed"]:
        extra["lowerDead" if item[9][3] == 15 else "lowerUnresolved"] += 1
    return tally(item[9], slot, item[8]["delivered"]) + extra


def collect(src, folder, output):
    parent = table(src)
    receipt = read(folder / "accepted.json")
    require(
        not receipt["smoke"]
        and not receipt["eligible"]
        and receipt["link"] == parent[3]
        and receipt["seal"] == sha(Path(shaft13.__file__))
        and len(receipt["evidence"]) == 572,
        "scope",
    )
    sheet = defaultdict(Counter)
    population = Counter()
    examples = {}
    for expected, (j, pin) in enumerate(receipt["evidence"]):
        raw = profile_trace(src, j)
        records = json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))
        idx, signature, answers = records
        require(
            expected == idx == j
            and signature == parent[2][j]
            and digest(records) == pin
            and len(answers) == 34,
            "identity",
        )
        seen = set()
        slot = parent[0]["opening"][j][1]
        for key, starting, witness, v in answers:
            n, b, m, g, t = key
            group = (n, g, t), b
            row = raw[group][0]
            require(
                group not in seen and len(starting) == 64 and witness == digest(row),
                "changed departure",
            )
            seen.add(group)
            try:
                datum = certify(key, slot, row, v)
            except Exception:
                print(j, key, flush=True)
                raise
            for category in (
                "helper",
                "touch",
                "word",
                "checks",
                "upperDead",
                "upperOutside",
                "fall",
                "noRescuer",
            ):
                if datum[category] and (
                    category not in examples
                    or examples[category]["key"][0] != ROLES[-1]
                    and n == ROLES[-1]
                ):
                    examples[category] = dict(
                        index=j,
                        slot=slot,
                        key=key,
                        crew=parent[0]["opening"][j][-1],
                        trace=v,
                        source=witness,
                    )
            for batch in ("all", str(j // 286 + 1)):
                for a, b in datum.items():
                    sheet[g, n, batch][a] += b * m
            population.update(datum)
    for (g, n, k), v in sheet.items():
        require(
            v["starts"] == MASS * (572 if k == "all" else 286)
            and v["heroSafe"] + v["allySafe"]
            == v["safe"]
            == v["crossed"] + v["outsideOnly"]
            and v["safe"] + v["unknown"] + v["dead"] == 4 * v["starts"]
            and v["before"] + v["newReceipt"] == v["delivered"]
            and v["obtained"] == v["before"] + v["upper"] + v["lower"]
            and v["upper"] == v["upperLive"] + v["upperDead"]
            and v["starts"] == v["beforeDead"] + v["beforeUnresolved"] + v["obtained"],
            "partition",
        )
    output.mkdir()
    body = dict(
        eligible=False,
        observed=digest(receipt["evidence"]),
        source=parent[3],
        mass=MASS,
        rows=ordered(sheet),
        raw=population,
    )
    (output / "shaft-return.json").write_bytes(encode(body))
    (output / "shaft-visits.json").write_bytes(
        encode(dict(eligible=False, basis=digest(body), witnesses=examples))
    )
    print(population)
    for (g, n, b), v in sheet.items():
        if b == "all":
            print(
                g,
                n,
                *(
                    round(v[k] / v["starts"] * 100 / d, 3)
                    for k, d in [
                        ("before", 1),
                        ("delivered", 1),
                        ("safe", 4),
                        ("crossed", 4),
                        ("dead", 4),
                        ("unknown", 4),
                        ("upper", 1),
                        ("lower", 1),
                    ]
                ),
            )


if __name__ == "__main__":
    collect(*(Path(k) for k in sys.argv[1:]))
