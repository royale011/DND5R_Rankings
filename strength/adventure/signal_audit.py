"""Rebuild the declared information boundary, clock, healing, and travel from receipts."""

from collections import Counter
from functools import lru_cache

from . import bearing_audit as motion
from . import bearing_defense as defense
from . import dens_grid as board
from . import grid_policy as grid
from . import harbor_matching as guide
from . import lookout_clock as watch
from . import signal_crew as crew
from . import wing_audit, wing_staff
from .field_profiles import require
from .grasp_audit import dice
from .perch_audit import B as P
from .perch_audit import G, H
from .perch_audit import W as S

M = 111
STATIONS = (S, H, P, G)
PARTY = [S, G, P, H]


def opening(m, job, r):
    role, plan = job[:2]
    q = job[-1]["world"]
    sit = q["situation"]
    fixed = q["partner"].startswith("Bard:")
    f = r["first"]
    start = f["initial"]
    expected = [role, "Guard", "Bard" if fixed else "Ref", "Guide"]
    require(
        r["seed"] == q["seed"]
        and not f["rankEligible"]
        and not f["faults"]
        and start["roster"] == expected
        and all(
            len(part) == 4
            and [x["id"] for x in part] == list(STATIONS)
            and [x["role"] for x in part] == expected
            for part in (start["party"], r["released"], r["final"])
        ),
        "roster drift",
    )
    require(
        not q["survey"]
        and "packet" not in sit
        and start["stealth"] == start["tools"] == 7,
        "wrong guide or free map",
    )
    for p in start["party"]:
        if p["role"] in ("Guide", "Ref", "Guard"):
            require(not p["prepared"] and not p["slots"], "borrowed class ability")
    if role in ("Wizard", wing_staff.AU):
        periods = start["study"]
        require(
            [v["window"] for v in periods] == ["long-rest", "short-rest"]
            and periods[0]["after"] == periods[1]["before"],
            "no spellbook window",
        )
        change = periods[1]["choice"]
        require(
            change
            == (
                {
                    "keep": None,
                    "book": ["Teleportation Circle", "Arcane Eye"],
                    "plain": ["Invisibility", "Arcane Eye"],
                }[plan]
            ),
            "different study",
        )
        if change:
            before = periods[1]["before"]
            after = periods[1]["after"]
            require(
                periods[1]["readable"]
                and set(before) - set(after) == {change[0]}
                and set(after) - set(before) == {change[1]},
                "free preparation",
            )
    payer = P if fixed else S
    spell = sit["west"]["effect"]
    require(
        payer == start["payer"]
        and start["requested"] == spell
        and bool(spell) == start["prepared"] == bool(f["paid"]),
        "nonexistent support",
    )
    if spell:
        (paid,) = f["paid"]
        proof = f["log"]["veil"]
        person = start["party"][STATIONS.index(payer)]
        require(
            spell in person["prepared"]
            and paid[:4] == [start["start"], payer, proof["token"], True]
            and paid[4] == person["slots"]
            and paid[5] == wing_audit.spell(paid[4], 2) == f["after"]
            and proof["spell"] == spell
            and proof["who"] == payer
            and proof["until"] == paid[0] + 3600 > f["end"]
            and f["checkIn"]["con"] == spell,
            "unpaid coverage",
        )
    else:
        require(not f["log"]["veil"], "free concealment")
    tries = [e for e in f["receipts"] if e[3] == "hide"]
    require(0 < len(tries) <= 2, "incorrect number of attempts")
    value = None
    for n, event in enumerate(tries, 1):
        die = guide.face(r["seed"], "cove", "Stealth", n)
        require(not value and event[6] == die and event[1] == G, "rerolled success")
        total = die + 7 + 10 * int(spell == crew.PASS)
        value = total if total >= 15 else None
    require((value is None) == (f["stop"] == "hide-window"), "different hiding rule")
    for contact in f["log"]["contacts"]:
        require(
            contact["dc"] == value and contact["magic"] == (spell == "Invisibility"),
            "changed hidden DC or borrowed veil",
        )
    if f["stop"] == "returned":
        require(
            f["gem"]["holder"] == G
            and all(v["where"] == "cove" for v in r["released"]),
            "first gem not home",
        )
    flight = r["route"]
    require(
        bool(flight) == (f["stop"] == "returned" and role in wing_staff.GROUP),
        "unearned scout",
    )
    if flight:
        require(
            flight["before"]["identity"] == role
            and flight["before"]["slots"] == r["released"][0]["slots"]
            and not flight["rankEligible"],
            "reset after first gem",
        )
        if spell == crew.PASS:
            require(
                flight["report"]["cover"]["id"] == f["paid"][0][2]
                and flight["after"] == f["after"]
                and flight["hides"][0]["extra"] == 10,
                "double debit or lost aura",
            )
        if not flight["report"]["state"]:
            return
        watch.windows(m, (*job[:3], job[-1]), f, flight, adjacent=True)
        motion.movement(m, (*job[:3], job[-1]), {**r, "visit": None})
        motion.clearance(m, flight)
        require(
            bool(flight["lookout"]["alarm"]) == bool(r["escape"]),
            "absent alarm response",
        )


def trace(m, steps):
    return board.travel(m, steps, terrain=False)[0]


@lru_cache(maxsize=256)
def path_to(m, i, who, pos):
    if who.startswith("vault"):
        if i < 66:
            return board.span(m, pos, board.TRACK[i])
        leg = watch.distances(m, pos)[0]
        return trace(m, leg + board.TRACK[67 : i + 1])
    distances = []
    for j in range(80, 102):
        if not defense.lane(pos, board.TRACK[j]):
            continue
        path = board.TRACK[min(i, j) : max(i, j) + 1]
        paid, carry = board.travel(m, path, terrain=False)
        raw = sorted(
            (abs(x - y) // 5 for x, y in zip(pos, board.TRACK[j], strict=True)),
            reverse=True,
        )
        distances.append(
            paid
            + 5 * raw[0]
            + (5 * ((carry + raw[1]) // 2) if m == "alternating" else 0)
        )
    return min(distances)


def heard(m, job, r):
    cfg = job[-1]["world"]["situation"]["signal"]
    R = cfg["responder"]
    z = r["rescue"]
    mail = z["mail"]
    contract = mail["order"]
    first = r["first"]
    course = mail["course"]
    (chart,) = [x for x in first["receipts"] if x[3] == "signal-plan"]
    require(
        chart[:5]
        == [first["checkIn"]["at"], G, mail["chart"]["id"], "signal-plan", "exclusive"]
        and chart[0] == mail["chart"]["at"] == first["initial"]["start"] + 2412,
        "undeclared route",
    )
    records = [v for v in first["log"]["mapLog"] if v[2] == "move"][: board.COVE - M]
    grid.consistent(
        course["log"]
        == [
            [j, t, token, board.delta(board.TRACK[-j], board.TRACK[-j - 1])]
            for j, (t, i, op, token, ch) in enumerate(records, 1)
            if i == j and t >= chart[0]
        ]
        and len(course["log"]) == 21,
        "missing observed leg",
    )
    require(
        contract["from"] == G
        and contract["party"] == PARTY
        and contract["receiver"] == R
        and contract["consent"] == cfg["consent"]
        and contract["at"] == r["route"]["told"]["at"] - 6
        and contract["at"] > first["end"]
        and contract["limit"] == contract["at"] + 300
        and course["shared"]
        == {k: contract[k] for k in ("from", "at", "id", "name", "offset")}
        and contract["offset"] == [-105, -50, 0],
        "unverified rendezvous",
    )
    e = r["escape"]
    cue = mail["cue"]
    require(
        bool(cue) == bool(e["trail"] and cfg["when"] != "silent"), "call without turn"
    )
    if cue is None:
        return contract["limit"]
    t, before, after, *_ = e["trail"][0]
    i = before if cfg["when"] == "early" else after
    calls = [a for a in z["moves"] if a[3] == "signal-call"]
    require(
        calls == [[t, S, cue["id"], "signal-call", "free", None, []]]
        and cue["at"] == t
        and cue["i"] == i
        and r["route"]["report"]["active"],
        "extra or late speech",
    )
    ds = [dice(r["seed"], "lookout/own-signal", j, 6) for j in (1, 2)]
    radius = sum(ds) * 50
    require(cue["hit"] == ds and radius == cue["radius"], "different sound roll")
    occupied = r["route"]["lookout"]["alarm"]["positions"]
    expected = {friend: trace(m, board.TRACK[i:]) for friend in (P, H, G)}
    for group, (locations, _) in defense.PROFILES.items():
        for k, place in enumerate(locations):
            who = f"{group}/{k}"
            expected[who] = path_to(m, i, who, tuple(occupied.get(who, place)))
    readings = cue["readings"]
    require(
        len(readings) == len(expected)
        and {q["listener"] for q in readings} == set(expected),
        "missing listener",
    )
    for row in readings:
        who = row["listener"]
        grid.consistent(row["feet"] == expected[who], "different acoustic path")
        access = who in STATIONS or cfg["intercept"] and "crocodile" not in who
        content = "nothing" if row["feet"] > radius else "meet" if access else "noise"
        require(
            row
            == {"listener": who, "at": t, "content": content, "feet": expected[who]},
            "leaked signal content",
        )
    return min(contract["limit"], t + 6) if radius >= expected[R] else contract["limit"]


def can_see(i, j):
    if abs(i - j) <= 1:
        return True
    if 51 <= min(i, j) and max(i, j) <= 66:
        return board.segment(tuple(board.TRACK[i]), tuple(board.TRACK[j]))
    if min(i, j) >= 80 and max(i, j) < M:
        return defense.lane(board.TRACK[i], board.TRACK[j])
    return abs(i - j) <= 6 and (min(i, j) >= M or min(i, j) > 66 and max(i, j) < 80)


def sequence(job, r):
    cfg = job[-1]["world"]["situation"]["signal"]
    seed = r["seed"]
    receiver = cfg["responder"]
    hero = 1 + dice(seed, "bearing/alarm/hero", 1, 20)
    initiative = [
        [k, stats[0] + dice(seed, "dens/join/" + k, 1, 20)]
        for k, (_, stats) in defense.PROFILES.items()
    ]
    die = dice(seed, "signal/responder/" + receiver, 1, 20)
    helper = die + r["released"][STATIONS.index(receiver)]["stats"][1]
    slot = {"rolled": helper, "first": hero + 0.25, "last": hero - 0.25}[cfg["order"]]
    order = sorted([*initiative, [S, hero], [receiver, slot]], key=lambda e: -e[1])
    return {"die": die, "help": helper, "hero": hero, "slots": order}


def crossfire(m, job, r):
    seed = r["seed"]
    z = r["rescue"]
    cfg = job[-1]["world"]["situation"]["signal"]
    warning = r["route"]["lookout"]["alarm"]
    pilot = cfg["responder"]
    arms = {v[0] for v in warning["call"]["listeners"] if v[3]}
    if z["mail"]["cue"]:
        arms.update(
            v["listener"]
            for v in z["mail"]["cue"]["readings"]
            if v["content"] == "meet"
        )
    for shot in r["escape"]["log"]:
        if shot["id"].startswith("cave-"):
            require(shot["id"] in arms, "heard noise treated as a decoded order")
    seen = set()
    for shot in z["fire"]:
        origin = shot["who"]
        role, idx = origin.split("/")
        who = shot["id"]
        targets, (_, count, bonus, near, far, n, d, add) = defense.PROFILES[role]
        pos = warning["positions"].get(origin, targets[int(idx)])
        i = shot["i"]
        t = shot["at"]
        turn = shot["tick"]
        require(
            t == z["rounds"][turn - 1][1]
            and 0 <= shot["k"] < count
            and (t, origin, shot["k"]) not in seen
            and who in (S, pilot),
            "duplicate or extra turn",
        )
        seen.add((t, origin, shot["k"]))
        feet = board.span(m, pos, board.TRACK[i])
        sees = (
            watch.sees(pos, i)
            if role.startswith("vault")
            else 80 <= i < 111 and defense.lane(pos, board.TRACK[i])
        )
        grid.consistent(
            sees and shot["from"] == pos and feet == shot["feet"] <= far,
            "missing line of sight",
        )
        if shot["dim"]:
            require(
                who == pilot
                and cfg["cloak"]
                and any(
                    e["op"] == "noise" and e["at"] == t and e["range"] >= feet
                    for e in z["aid"]["bark"]
                ),
                "unobserved invisible responder",
            )
        low = (
            feet > near or feet <= 5 or shot["prone"] and feet > 5 or shot["dim"]
        ) and not (shot["prone"] and feet <= 5)
        key = f"signal/{turn}/{origin}/{who}/{shot['k']}"
        ds = [dice(seed, key + "/check", j + 1, 20) for j in range(1 + int(low))]
        face = min(ds)
        hit = face == 20 or (face != 1 and face + bonus >= shot["base"])
        normal = (
            [
                dice(seed, key + "/base", j + 1, d)
                for j in range(n * (1 + int(face == 20)))
            ]
            if hit
            else []
        )
        extra = (
            [
                dice(seed, key + "/extra", j + 1, 6)
                for j in range(6 * (1 + int(face == 20)))
            ]
            if hit and role == "vault-assassin"
            else []
        )
        damage = sum(normal) + sum(extra) + add if hit else 0
        hp, temp = shot["before"]
        require(
            hp > 0
            and [ds, normal, extra, damage]
            == [shot[k] for k in ("ds", "normal", "extra", "amount")]
            and shot["after"]
            == [max(0, hp - max(0, damage - temp)), max(0, temp - damage)],
            "lost damage",
        )


def settlement(m, job, r):
    z = r["rescue"]
    cfg = job[-1]["world"]["situation"]["signal"]
    helper = cfg["responder"]
    due = heard(m, job, r)
    require(
        z["at"] < r["first"]["night"] and not z["rankEligible"],
        "not a completed interval",
    )
    actors = {x["id"]: x for x in z["people"]}
    require(
        list(actors) == [S, helper]
        and all(not q["hp"] or not q["dead"] for q in actors.values()),
        "actor mismatch",
    )
    if r["escape"]["status"] == "down":
        require(sequence(job, r) == z["order"], "wrong initiative")
    else:
        require(
            not z["order"] and not z["rounds"] and z["status"] == "returned",
            "unscheduled intervention",
        )
    costs = iter(z["costs"])
    slots = r["released"][STATIONS.index(helper)]["slots"]
    ops = {row[2]: row for row in z["moves"]}
    require(len(ops) == len(z["moves"]), "repeated receipt")
    calendar = set()
    for row in z["moves"]:
        t, who, token, verb, ch, to, _changes = row
        require(
            who in (S, helper) and (who != helper or t >= due and not cfg["stay"]),
            "mobilised before information",
        )
        if ch in ("main", "bonus"):
            require((t, who, ch) not in calendar, "two actions")
            calendar.add((t, who, ch))
        if verb in ("signal-spell", "signal-conceal"):
            paid = next(costs)
            rank = 2 if verb == "signal-conceal" else cfg["heal"] if to == S else 4
            require(
                who == P
                and actors[who]["role"] == "Bard"
                and (t, who, "slot") not in calendar
                and paid == [t, token, True, slots, wing_audit.spell(slots, rank)],
                "spell or slot reuse",
            )
            calendar.add((t, who, "slot"))
            slots = paid[-1]
    require(
        next(costs, None) is None and actors[helper]["slots"] == slots,
        "unfunded intervention",
    )
    last = None
    home = False
    bills = Counter()
    odd = {}
    steps = set()
    tests = Counter()
    for e in z["aid"]["bark"]:
        op = e["op"]
        at = e["at"]
        if op == "turn":
            k = (e["who"], at)
            grid.consistent(
                bills[k] == e["paid"] <= e["cap"] and e["cap"] in (30, 60, 120),
                "incorrect move cost",
            )
            require(k not in steps, "second turn")
            steps.add(k)
        if op == "save":
            require(
                e["face"] == dice(r["seed"], f"call/save/{e['id']}/{e['tick']}", 1, 20)
                and e["id"] in actors,
                "death roll changed",
            )
        if op in ("stand", "rise", "ashore"):
            who = S if op == "stand" else helper
            bills[who, at] += 10 if op == "ashore" else 15
        if op == "step":
            who = e["who"]
            k = who, at
            a, b = e["from"], e["to"]
            charge, carry = board.price(
                m, board.TRACK[a], board.TRACK[b], odd.get(k, 0)
            )
            if e["drag"]:
                charge *= 2
            bills[k] += charge
            odd[k] = carry
            expected = [[who, board.ZONES[a], board.ZONES[b]]]
            if e["drag"]:
                require(
                    who == helper and b == a + 1 and z["aid"]["carried"], "missing grip"
                )
                expected.append([S, board.ZONES[a - 1], board.ZONES[a]])
            require(sorted(ops[e["id"]][6]) == sorted(expected), "unexpected passenger")
            grid.consistent(
                e["price"] == charge
                and e["odd"] == carry
                and bills[k] == e["paid"] <= e["cap"],
                "broken path",
            )
            if who == helper:
                if b == M:
                    home = True
                if b < M:
                    require(home, "skipped meeting")
        if op in ("moving", "sight", "find-dead"):
            grid.consistent(can_see(e["from"], e["found"]), "hidden patient")
            if op == "sight":
                last = e
        if op == "jump":
            require(
                cfg["jump"]
                and ops[e["id"]][3:6] == ["signal-spell", "main", board.ZONES[e["to"]]],
                "unpaid jump",
            )
            grid.consistent(
                board.span(m, board.TRACK[e["from"]], board.TRACK[e["to"]]) <= 500,
                "jump range",
            )
            if e["to"] == M:
                require(
                    e["passengers"] == [helper]
                    and e["from"] == board.COVE
                    and not home,
                    "clairvoyant landing",
                )
                home = True
            else:
                require(
                    e["to"] == board.COVE
                    and last
                    and cfg["consent"]
                    and e["passengers"] == [helper, S]
                    and board.span(m, board.TRACK[e["from"]], board.TRACK[e["start"]])
                    <= 5,
                    "unwilling or missing passenger",
                )
        if op == "heal":
            require(
                last is not None
                and ops[e["id"]][4] == "bonus"
                and e["mod"] == 5
                and e["dice"]
                == [
                    dice(r["seed"], "call/heal", i + 1, 4)
                    for i in range(2 * cfg["heal"])
                ],
                "ungrounded treatment",
            )
            grid.consistent(
                can_see(e["from"], e["target"])
                and board.span(m, board.TRACK[e["from"]], board.TRACK[e["target"]])
                <= 60,
                "unseen treatment",
            )
        if op == "medicine":
            tests[op] += 1
            require(
                last is not None
                and e["d"] == dice(r["seed"], "call/medicine/" + helper, tests[op], 20)
                and e["stable"] == (e["mod"] + e["d"] >= 10),
                "unauthorised aid",
            )
    require(
        z["aid"]["last"]
        == ({k: last[k] for k in ("at", "from", "found")} if last else None),
        "lost observation",
    )
    require(
        set(bills) <= steps
        and (
            z["status"] not in ("safe", "returned")
            or all(p["site"] == "cove" and not p["dead"] for p in z["people"])
        ),
        "phantom evacuation",
    )
    crossfire(m, job, r)


def renewal(m, r, report, approach):
    from .cove_watch_audit import die
    from .signal_restore import needed

    extra = approach.get("renewal")
    active = r["first"]["log"]["veil"]
    slots = r["final"][2]["slots"]
    require(bool(extra) == needed(r), "mismatched renewal")
    if not extra:
        require(
            active["to"] == G
            and active["until"] > approach["start"]
            and r["final"][2]["con"] == "Invisibility",
            "expired protection",
        )
        return slots, 0
    start = report["when"]
    new = extra["active"]
    require(
        extra["start"] == start
        and extra["end"] == approach["start"] == start + 42
        and new
        == {**active, "token": new["token"], "at": start + 18, "until": start + 3618}
        and new["token"] != active["token"]
        and new["to"] == G
        and new["who"] == P
        and new["spell"] == "Invisibility",
        "reused protection",
    )
    log = extra["actions"]
    require(
        len(log) == len({x[1] for x in log}) == 13
        and log[6] == [P, new["token"], "west-veil", start + 18, start + 18, G],
        "invalid recast",
    )
    for tick, dest in (
        (0, "trail-30"),
        (1, "trail-60"),
        (2, "trail-65"),
        (4, "trail-60"),
        (5, "trail-30"),
        (6, "cove"),
    ):
        t = start + 6 * tick
        for k, who in enumerate((P, G)):
            a = log[tick * 2 + k - int(tick > 3)]
            require(a == [who, a[1], "move", t, t, dest], "skipped trail")
    ds = [die(r["seed"], "voice/reset", j, 6) for j in (1, 2)]
    d = min(
        board.span(m, [440, 470, 0], pt)
        for pt in [[270, 435, 10], [275, 435, 10], [310, 460, 10]]
    )
    grid.consistent(
        extra["voice"] == {"distance": d, "heard": False, "dice": ds}
        and sum(ds) * 10 < d,
        "renewal within hearing",
    )
    paid = wing_audit.spell(slots, 2)
    require(
        extra["charges"] == [[P, new["token"], start + 18, True, slots, paid]],
        "free renewal",
    )
    return paid, 42


def relay(m, job, r):
    from . import wing_count as transfer

    v = r["visit"]
    source = r["later"] or r["escape"] or r["route"]
    report = source and (source.get("picture") or {}).get("report")
    party = r["final"]
    require(
        bool(v)
        == bool(
            report
            and report["bearing"]
            and party[2]["role"] == "Bard"
            and all(x["where"] == "cove" and x["hp"] for x in party)
        ),
        "report and entry diverge",
    )
    if not v:
        return
    party_caster = party[2]
    pilot = party[0]
    book = source["course"]["book"]
    require(
        book["receipt"]["id"] == report["id"]
        and book["stamp"]["bearing"] == report["bearing"],
        "unfunded course",
    )
    if r["later"]:
        require(
            r["escape"]["status"] == "down"
            and r["rescue"]["status"] == "safe"
            and report["when"] >= r["rescue"]["at"]
            and not r["escape"]["picture"].get("report"),
            "memory sent before retrieval",
        )
    # The original verifier expects the caster state immediately before
    # re-entry. Keep the actual rescue payments and recovery in that state.
    prior = {**r["first"], "after": party_caster["slots"]}
    observed = {
        **source,
        "after": pilot["slots"],
        "hp": pilot["hp"],
        "focus": pilot["con"],
        "temp": pilot["temp"],
    }
    approach = v.get("first", v)["prior"]["next"]
    slots, seconds = renewal(m, r, report, approach)
    require(
        approach["bardBefore"] == slots and approach["before"] == pilot["slots"],
        "resource reset",
    )
    if approach["stage"] != "arrived":
        require(
            v["after"] is None and approach["stage"] in ("no-agreement", "no-jump"),
            "unbound early failure",
        )
        return
    if not seconds:
        transfer.transfer(m, job[0], job[-1], {**r, "route": observed, "first": prior})
        return
    # A paid interval separates speaking from re-entry. Do not move the
    # time of the report or treat an earlier casting as still active.
    renewed_arrival(m, job, v, report, pilot, slots)


def renewed_arrival(m, job, v, report, pilot, slots):
    from . import dens_survey as sight
    from .wing_count import settle

    base = v.get("first", v)
    before = base["prior"]
    n = before["next"]
    renewal = n["renewal"]
    packet = n["shared"]
    require(
        packet["speaker"] == S
        and packet["report"] == report["id"]
        and packet["at"] >= renewal["end"] + 6
        and n["start"] == renewal["end"]
        and packet["feet"] == packet["offset"] == report["bearing"]
        and not n["relay"]
        and not n["eye"]["sensor"]
        and n["before"] == pilot["slots"] == n["casterSlots"]
        and n["bardBefore"] == slots
        and before["last"]["stage"] == "hand-contact",
        "wrong paid handoff",
    )
    (charge,) = n["charges"]
    (jump,) = n["jumps"]
    verbs = [x[2] for x in n["actions"]]
    require(
        charge[0] == P
        and charge[3]
        and charge[4] == slots
        and charge[5] == n["bardSlots"] == wing_audit.spell(slots, 4)
        and verbs[:3] == ["give", "compare-sapphire", "compare-directions"]
        and verbs[-2:] == ["offer-passage", "cast:Dimension Door"]
        and n["actions"][-2][0] == G
        and n["actions"][-1][7] == G
        and n["actions"][-1][1] == charge[1],
        "handoff not paid",
    )
    grid.consistent(
        jump["destination"] == list(sight.ENTRY)
        and board.span(m, jump["origin"], jump["destination"]) == jump["feet"] <= 500
        and jump["offset"] == board.delta(jump["origin"], jump["destination"]),
        "unpaid arrival distance",
    )
    actor = base["after"]["initial"]["people"][0]
    require(
        actor[:3] == [S, "cove", pilot["hp"]]
        and actor[7:] == [pilot["con"], pilot["slots"], pilot["temp"]],
        "scout reset",
    )
    # The lair verifier takes its current protection from log.veil.
    # Present the renewed, separately checked receipt to that stage only.
    at_entry = {**before, "log": {**before["log"], "veil": renewal["active"]}}
    scene = {**base, "prior": at_entry}
    settle(m, job[0], job[-1], {**v, "first": scene} if "first" in v else scene)


def fixture(r):
    # This narrower sightline control changes observation of the
    # operator at the lock, not the location of the click.
    from . import treasury_audit as floor

    first = r["first"]
    seen = {k: floor.p(point) for k, point in floor.START.items()}
    for ev in first["log"]["contacts"]:
        who = {
            q["id"]: q["cells"][-1]
            for q in first["visit"]["turns"]
            if q["at"] <= ev["at"]
        }
        if ev["point"] != [300, 230, 0]:
            continue
        for k, dist, line, *_ in ev["senses"]:
            pt = who.get(k, seen[k])
            # A guard standing at the open doorway can see its neighbour.
            if pt[0] > 300:
                continue
            grid.consistent(
                line == board.segment(tuple(pt), (300, 230, 0)), "wrong lock view"
            )


def initial_alarm(m, job, r):
    from .lookout_outcome import challenge

    if not r["escape"]:
        return
    cue = r.get("rescue") and r["rescue"]["mail"]["cue"]
    f = r["route"]
    alarm = f["lookout"]["alarm"]
    outcome = r["escape"]
    old = alarm["call"]["listeners"]
    informed = {k for k, *_, heard in old if heard}
    if cue:
        # The prior panel only knew the cave's original warning.
        # Validate the actual later contact first, including the square
        # where the new listeners could first understand the appeal.
        targets = {
            x["listener"]
            for x in cue["readings"]
            if x["listener"].startswith("cave-") and x["content"] == "meet"
        }
        if targets:
            require(
                f["i"] < 80 and targets <= {x[0] for x in old},
                "unregistered cave listener",
            )
            t, start, end, *_ = outcome["trail"][0]
            require(
                t == cue["at"] and start < 80 and cue["i"] in (start, end),
                "out-of-turn warning",
            )
            release = 80 if informed else max(80, cue["i"])
            if start < 80 <= end and release >= 111:
                require(
                    not any(e["post"] == "cave" for e in outcome["contacts"]),
                    "late call summoned guards",
                )
            else:
                # The old combat audit groups the whole crossing into
                # one turn, at its threshold. There is no interrupt or
                # attack within that movement. Pass the turn and speaker
                # set only after checking the real contact time and place.
                joined = [e for e in outcome["contacts"] if e["post"] == "cave"]
                if end >= 80:
                    require(
                        joined == [{"post": "cave", "i": release, "turn": 1, "at": t}],
                        "early cave response",
                    )
                if release != 80:
                    outcome = {
                        **outcome,
                        "contacts": [
                            {**e, "i": 80} if e["post"] == "cave" else e
                            for e in outcome["contacts"]
                        ],
                    }
                heard = [[k, a, b, flag or k in targets] for k, a, b, flag in old]
                alarm = {**alarm, "call": {**alarm["call"], "listeners": heard}}
    challenge(m, (*job[:3], job[-1]), f, outcome, alarm)
