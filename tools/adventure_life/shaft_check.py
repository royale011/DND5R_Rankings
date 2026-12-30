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
from strength.adventure.rescue_targets import Casualty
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


def injured(row, maximum):
    """Reconstruct recorded condition before the first local action, including earlier saves."""
    hp, stable, dead, passed, failed = row[2], row[4], row[5], row[8], row[9]
    require(
        type(hp) is int
        and 0 <= hp <= maximum
        and type(stable) is type(dead) is bool
        and int(hp > 0) + stable + dead <= 1
        and type(passed) is type(failed) is int
        and 0 <= passed <= 2
        and 0 <= failed <= 2
        and (not (hp or stable or dead) or not (passed or failed)),
        "injury at entry",
    )
    life = Casualty(maximum, max(1, hp), True, character=True)
    life.hp, life.stable, life.dead = hp, stable, dead
    life.passed, life.failed = passed, failed
    return life


def audit_ground(leg, post):
    """Replay only the signed lower-corridor events. No dice, search policy or second turn."""
    (
        start,
        recovered,
        stop,
        helper,
        waited,
        owner,
        holder,
        manifest,
        bill,
        mask,
        events,
        before,
        after,
    ) = post
    tick, second, third, loose, party = leg
    require(
        tick == start and len(before) == len(after) == len(party) == 4, "initial party"
    )
    here = {r[0] for r in party if r[1] == "inside" and r[6][2] == 0}
    outside = {r[0] for r in party if r[1] == "outside"}
    absent = {r[0] for r in party if r[1] == "absent"}
    pos = [r[6][0] for r in party]
    hp = [injured(r, b[1]) for r, b in zip(party, before, strict=True)]
    require(
        all(party[i][6] == [-30, 0, 0] and hp[i].hp for i in outside)
        and all(party[i][6][1:] == [0, 0] and -30 < pos[i] <= 5 for i in here)
        and not (here & outside)
        and (helper == -1 or helper in outside),
        "wrong ground approach",
    )
    # The helper is activated for care at the threshold. After returning, a
    # search can take that SAME person back inside. Both exits need witnesses.
    if helper >= 0:
        outside.remove(helper)
    walkers = sorted(here)
    local = here | ({helper} if helper >= 0 else set())
    saved = set()
    since = {}
    used = set()
    hours = 0
    earlier = start
    searching = False
    looked = None
    steps = set()
    for at, k, action, *args in events:
        require(type(k) is int and k in local and type(at) is int, "unavailable person")
        if action == "look" and not searching:
            require(k == helper and k in outside and pos[k] == -30, "search departure")
            outside.remove(k)
            searching = True
        require(k not in outside, "already outside")
        person = hp[k]
        if at != earlier:
            if hours:
                require(at == earlier + hours * 600 + 1, "wait time")
                hours = 0
            else:
                require(at == earlier + 1, "missing round")
            if earlier > start:
                require(
                    all(not hp[i].dying or (earlier, i) in saved for i in here),
                    "missing death save",
                )
            earlier = at
        if action not in ("wait", "death"):
            require(person.hp > 0 and not person.dead, "incapacitated")
        if action == "move":
            a, b, _, _ = args
            require(pos[k] == a and (at, k) not in steps, "movement order")
            steps.add((at, k))
            require(
                not any(
                    i != k
                    and i not in outside
                    and not hp[i].dead
                    and min(a, b) <= pos[i] <= max(a, b)
                    and pos[i] != a
                    for i in local
                ),
                "blocked passage",
            )
            if b < a:
                require(
                    not any(hp[i].dying or hp[i].stable for i in here),
                    "unfinished care",
                )
                since.setdefault(k, at - 1)
            else:
                require(k == helper and k not in since, "wrong direction")
                if searching:
                    require(b == a + 5 and looked == (at, a), "skipped search square")
            pos[k] = b
        elif action == "outside":
            require(
                pos[k] == -30
                and args == [since.pop(k, at)]
                and ((at, k) in steps or (k == helper and not searching)),
                "exit without movement",
            )
            outside.add(k)
        elif action == "death":
            face, bonus, new, stable, dead = args
            require(
                k in here and (at, k) not in saved and type(bonus) is int,
                "duplicate death save",
            )
            saved.add((at, k))
            person.death_save(face, bonus)
            require(
                [person.hp, person.stable, person.dead] == [new, stable, dead],
                "death result",
            )
        elif action in ("heal", "medicine"):
            require(
                k == helper and at not in used and not searching and k not in since,
                "aid action",
            )
            used.add(at)
            if action == "medicine":
                patient, face, score = args
                require(
                    patient in here
                    and hp[patient].dying
                    and type(score) is int
                    and type(face) is int
                    and 1 <= face <= 20
                    and abs(pos[k] - pos[patient]) <= 5,
                    "medical care",
                )
                if score >= 10:
                    hp[patient].stabilize()
            else:
                old, new = args
                require(
                    old == [hp[x].hp for x in walkers] and len(new) == len(old),
                    "changed injury",
                )
                for i, u, v in zip(walkers, old, new, strict=True):
                    if u == v:
                        continue
                    require(
                        hp[i].dying and hp[i].heal(v - u) and hp[i].hp == v,
                        "unearned healing",
                    )
        elif action == "wait":
            (n,) = args
            require(
                k in here
                and person.stable
                and not person.dead
                and not person.hp
                and not any(hp[i].dying for i in here)
                and type(n) is int
                and 1 <= n <= 4,
                "not stable for wait",
            )
            hours = max(hours, n)
            person.heal(1)
        elif action in ("look", "second", "third"):
            require(
                searching and k == helper and pos[k] == args[0] and k not in since,
                "search route",
            )
            if action == "look":
                looked = (at, args[0])
            if action == "second":
                require(
                    hp[second].dead
                    and second in here
                    and args[1] == second
                    and pos[second] == pos[k],
                    "unavailable second",
                )
                second = k
            if action == "third":
                require(loose == [pos[k], 0, 0], "unavailable third")
                loose = []
                third = k
        else:
            raise ValueError("unknown corridor action")
    require(
        not hours
        and waited == max((e[3] for e in events if e[2] == "wait"), default=0)
        and not since
        and earlier == recovered
        and events[-1][2] == "outside",
        "return clock",
    )
    require(
        sorted(outside) == manifest
        and not loose
        and (second, third) == (owner, holder)
        and {second, third} <= outside
        and all(pos[i] == -30 and hp[i].hp for i in outside)
        and all(hp[i].dead or i in outside for i in here),
        "unproven exit",
    )
    for life, old, now in zip(hp, before, after, strict=True):
        require(
            now[:6] == [life.hp, life.maximum, life.dead, life.stable, *old[4:6]]
            and old[8:] == now[8:],
            "ending injury",
        )
    # Travel costs and elapsed time for a completed walk were checked by
    # blast_review.follow. Without supplies there is no trip or crossing.
    crossed = not bill["missingStores"]
    require(
        (
            crossed
            or (
                recovered == stop
                and not any(bill[k] for k in ("hours", "water", "food"))
            )
        )
        and bill["delivered"] == crossed
        and bill["pieceOut"] == 1
        and bill["dead"] == sum(h.dead for h in hp),
        "unproven delivery",
    )
    bits = exit_masks.bits
    require(
        mask
        == [
            bits(outside),
            bits(i for i, h in enumerate(hp) if h.hp),
            bits(i for i, h in enumerate(hp) if h.stable),
            bits(i for i, h in enumerate(hp) if h.dead),
            bits(outside) if crossed else 0,
            bits(absent),
        ],
        "return roster",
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
    audit_ground(leg, post)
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
        and orig[2] == exit_masks.bits(q[0] for q in people if q[4])
        and orig[5] == exit_masks.bits(q[0] for q in people if q[1] == "absent")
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
            and new[7] == old[7]
            and new[8] == (0 if new[5] else old[8])
            and new[9] == notice[6]
            and new[10:] == old[10:],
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
            grounded = [x[0] for x in after[4] if x[1] == "inside" and x[6][2] == 0]
            require([a[0] for a in v["alone"]] == grounded, "incomplete unaided record")
            for i, rolls, hp, stable, dead in v["alone"]:
                # With no treatment and zero initial HP the only possible recovery is 1 HP.
                life = injured(after[4][i], 1)
                require(life.hp == 0, "mobile at entry")
                for face in rolls:
                    life.death_save(face)
                require(
                    (life.hp, life.stable, life.dead) == (hp, stable, dead),
                    "unaided outcome",
                )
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
