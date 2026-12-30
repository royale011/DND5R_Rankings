"""Read only committed records. Reprice each approach and resolve custody from events."""

import json
from functools import lru_cache
from hashlib import sha256
from itertools import pairwise

from . import grid_audit as trace
from . import harbor_receipts as delivery
from . import harbor_report as old
from .field_profiles import require
from .grid_policy import consistent
from .reach_edition import BARD, HAND, WIZARD, choice

SOURCES = {
    True: {
        WIZARD: "3d97f691560983931df792fd7b40677c091e14fbd125576154e84162e0177e90",
        BARD: "7f9fc2dc1cf8ae8fc044d521ec277ca548267551f437acc533b360f6840213b0",
    },
    False: {
        WIZARD: "d49137f32150ef4fd08a5f22d1fe4674b56b7fbefe6a1a835e6ac86a2deeca46",
        BARD: "ccc2ded9252ff597632251b1a602d18833f8a79fe81b71d9d5bc8259a9f5dbce",
    },
}
ITEM = "B13-gem"
ENTRY = "B13-entry"
HOARD = "B13-hoard"
DD = "cast:Dimension Door"
CAST = "cast:Mage Hand"


@lru_cache(1)
def registry():
    v = old.load(old.earlier.PUBLIC)
    return old.earlier.sources(v["registry"], v["coverage"])


def check_actor(row, plan, selected):
    identity, peer = [plan["world"][x] for x in ("subject", "partner")]
    reference, partner = registry()[identity], registry()[peer]
    team = row["team"]
    w = row["witness"]
    require(
        (
            team["identity"],
            team["subject"],
            team["partner"],
            team["slots"],
            team["spare"],
        )
        == (reference["id"], identity, peer, reference["slots"], partner["slots"]),
        "changed crew",
    )
    require(
        [r[1] for r in w["crew"]] == ["Guard", "Guide", partner["id"], reference["id"]],
        "wrong profile",
    )
    roles = row["reach"]["builds"]
    require(
        [r[0] for r in roles] == ["wizard", "cleric", "warlock", "rogue"]
        and [v[1] for v in roles] == [3 if identity == WIZARD else 2, 2, 2, 3],
        "unexpected initiative modifier",
    )
    for pos, k in ((0, identity), (2, peer)):
        uid = registry()[k]["source"]
        expected = []
        if k in SOURCES[selected]:
            uid = (
                "adventure-initial-class-cantrips-v1:"
                + SOURCES[selected][k]
                + "#/profile"
            )
            expected = sorted(x.split("|")[0] for x in choice(selected)[k])
        require(
            roles[pos][2:] == [expected, uid] and w["crew"][3 - pos // 2][2] == uid,
            "unconfirmed selection",
        )
    require(
        roles[0][-1] == team["reference"] and not roles[1][2] and not roles[3][2],
        "borrowed cantrip",
    )
    initial = set(reference["active"])
    if identity == WIZARD:
        require(
            w["rest"]
            and w["book"]
            == [["long-rest", None], ["short-rest", ["Invisibility", "Arcane Eye"]]]
            and any(q[0] == "Arcane Eye" for q in reference["provenance"]),
            "illegal short rest preparation",
        )
        initial.add("Arcane Eye")
    else:
        require(not w["book"], "invented spellbook")
    require(
        team["ready"] == sorted(initial) and team["support"] == partner["active"],
        "unprepared magic",
    )
    slots = {
        "wizard": team["slots"].copy(),
        "warlock": team["spare"].copy(),
        "cleric": [],
        "rogue": [],
    }
    hands = []
    for who, spell, level, when in w["spells"]:
        require(who in ("wizard", "warlock") and when < delivery.NIGHT, "invalid payer")
        if spell == HAND:
            require(
                level == 0 and HAND in roles[0 if who == "wizard" else 2][2],
                "spell list does not grant a cantrip",
            )
            hands.append((who, when))
        else:
            require(
                spell in (initial if who == "wizard" else partner["active"])
                and 4 <= level <= len(slots[who])
                and slots[who][level - 1] > 0,
                "unpaid spell",
            )
            slots[who][level - 1] -= 1
    hand = row["reach"]["hand"]
    require(
        slots == w["stocks"]
        and hands == ([(hand["actor"], hand["at"])] if hand else []),
        "unbalanced expenditure",
    )
    trace.layout.replay_guide(row)
    passed = set()
    last = -6
    for t, act, die, ok in team["rolls"]:
        require(
            t >= last + 6
            and act not in passed
            and ok is (die + 7 >= (15 if act == "hide" else 20))
            and (act != "unlock" or "pick-passage" in passed),
            "unchecked retry",
        )
        last = t
        if ok:
            passed.add(act)
    require(
        row["port"]["items"][0]["taken"] is None
        or {"pick-passage", "unlock"} <= passed,
        "closed door",
    )


def custody(row):
    reach = row["reach"]
    hand = reach["hand"]
    if not hand:
        delivery.read_port(row)
        return
    port = row["port"]
    first, second = port["items"]
    delivery.custody(first, 0, port["closed"])
    events = second["custody"]
    require(
        all(x[0] < y[0] and x[1] <= y[1] for x, y in pairwise(events)), "out of order"
    )
    legs = [tuple(t[1:]) for t in events]
    require(legs[0] == (hand["at"], CAST, HOARD, "sapphire-hand"), "unsupported grip")
    returned = row["route"]["transits"][1:]
    ends = hand["ended"]
    if ends["cause"] == "timeout":
        require(
            ends["at"] == hand["until"]
            and (not returned or returned[0]["at"] >= ends["at"]),
            "premature expiry",
        )
    else:
        require(
            ends["cause"] == "out-of-range"
            and returned
            and ends["at"] == returned[0]["at"] < hand["until"],
            "held after teleport",
        )
    if hand.get("control"):
        when = hand["control"]["at"]
        require(
            when >= hand["at"] + 6
            and when < hand["until"] == hand["at"] + 60
            and len(returned) == 1
            and returned[0]["at"] >= when + 6,
            "free second action",
        )
        take, start, home, mount = [
            second[k] for k in ("taken", "departure", "completed", "mounted")
        ]
        require(
            when <= take <= returned[0]["at"] <= start < delivery.NIGHT
            and home == start + delivery.HOME <= mount
            and second["by"] == "rogue",
            "missing physical handoff",
        )
        require(
            legs[1:]
            == [
                (when, "draw-sapphire", ENTRY, None),
                (take, "take", ENTRY, "rogue"),
                (returned[0]["at"], DD, "cove", "rogue"),
                (home, "journey", "square", "rogue"),
                (legs[5][0], "move", "vane", "rogue"),
                (mount, "install", "vane", None),
            ],
            "interrupted jewel transfer",
        )
    else:
        dropped = DD if ends["cause"] == "out-of-range" else "end-sapphire-hand"
        require(
            legs[1:] == [(ends["at"], dropped, HOARD, None)]
            and all(
                second[x] is None
                for x in ("taken", "departure", "completed", "mounted", "by")
            ),
            "phantom custody",
        )
    require(
        port["nightAt"] == delivery.NIGHT <= port["closed"]
        and row["installed"] == [first["mounted"], second["mounted"]],
        "incorrect return",
    )
    both = None not in row["installed"]
    if row["gaps"]:
        require(row["vane"] is port["strict"] is None, "unresolved contact scored")
    else:
        require(
            row["vane"] is both
            and port["strict"] is (both and max(row["installed"]) < delivery.NIGHT),
            "false delivery",
        )


def result(row, q, selected):
    require(
        (row["seed"], row["label"], row["rankEligible"])
        == (q["world"]["seed"], q["label"], False),
        "unsupported opening",
    )
    check_actor(row, q, selected)
    custody(row)
    outcome = delivery.fire(row)
    delivery.aid.aftermath(row, q)
    return dict(outcome, vane=row["vane"])


def initiative(seed, modifier):
    order = []
    for n, (role, mod) in enumerate(
        zip(
            ("Sablewing", "Darkmantles", "pilot", "guide"),
            (12, 3, modifier, 3),
            strict=True,
        )
    ):
        for retry in range(32):
            packed = json.dumps(
                ["2D/reach/initiative", seed, role, retry], separators=(",", ":")
            ).encode()
            sample = int.from_bytes(sha256(packed).digest()[:4], "big")
            if sample < 4294967280:
                break
        else:
            raise ValueError("no accepted roll")
        face = sample % 20 + 1
        order.append(
            {"role": role, "index": n, "face": face, "mod": mod, "total": face + mod}
        )
    return sorted(order, key=lambda r: (-r["total"], r["index"]))


def signals(place, mode, shielded, noise):
    origin = trace.layout.POINTS[ENTRY]
    target = trace.layout.POSITION[place][1]
    rows = []
    for i, p in enumerate((None, [135, 75, 80], [150, 85, 80], [160, 95, 80])):
        voice = (
            trace.span(trace.diff(origin, p), mode) if p else trace.dragon(origin, mode)
        )
        d = trace.span(trace.diff(target, p), mode) if p else trace.dragon(target, mode)
        rows.append(
            {
                "voice": voice,
                "target": d,
                "heard": voice <= noise * 10,
                "blind": not shielded and d <= 60,
                "sight": not shielded and i == 0 and d <= 120,
            }
        )
    return rows


def encounter(row, q, mode, place):
    state = row["reach"]
    t = row["grid"]["touch"]
    hand = state["hand"]
    alert = state["alert"]
    lead = state["pilot"]
    jumps = row["route"]["transits"]
    contact = bool(t and t[1] == "Sablewing")
    world = q["world"]
    conditions = world["situation"]
    shielded = world.get("b13Cover", "total") == "total"
    seen = signals(place, mode, shielded, conditions["noise"]) if hand else []
    if hand:
        consistent(hand["signals"] == seen, "incorrect hearing, sight or blind range")
    visual = contact or any(x["blind"] or x["sight"] for x in seen)
    spoken = any(x["heard"] for x in seen)
    consistent(bool(alert) == (visual or spoken), "unconfirmed reaction")
    if not alert:
        return
    position = trace.layout.POINTS[ENTRY]
    if contact:
        spot = (
            t[4]
            or {
                **trace.layout.POINTS,
                "B13-cover": trace.layout.POSITION[place][0],
                HOARD: trace.layout.POSITION[place][1],
            }[t[0]]
        )
        d = trace.span(trace.diff(position, spot), mode)
        samples = row["observations"]["lair"]
        a = next(s for s in samples if s[6])
        consistent(
            trace.dragon(tuple(spot), mode) == a[2] and a[0] == alert["at"],
            "contact timing",
        )
        require(not hand and alert["trigger"] == "guide", "different contact")
    else:
        d = 0
        require(
            hand and hand["at"] == alert["at"] and alert["trigger"] == "spell",
            "no paid trigger",
        )
    consistent(
        alert["signals"] == seen
        and alert["distance"] == d
        and alert["visual"] == visual
        and alert["spoken"] == spoken,
        "separation or signal",
    )
    reply = conditions["reply"]
    rolls = []
    if reply == "unknown":
        decision = "unknown-response"
    elif not visual and reply == "hail":
        decision = "warning"
    else:
        rolls = initiative(row["seed"], 3 if lead == "wizard" else 2)
        decision = (
            "separated"
            if d > 5
            else ("first-withdrawal" if rolls[0]["role"] == "pilot" else "intervention")
        )
    require(
        alert["actor"] == lead
        and alert["consent"]
        and alert["rolls"] == rolls
        and alert["decision"] == decision,
        "unsupported free turn",
    )
    if decision in ("first-withdrawal", "warning"):
        require(
            len(jumps) == 2
            and alert["at"] <= alert["departed"] == jumps[1]["at"] <= alert["at"] + 6
            and row["vane"] is False
            and row["installed"][0] is not None,
            "unproved evacuation",
        )
    else:
        require(
            len(jumps) == 1 and not alert.get("departed") and row["vane"] is None,
            "unresolved fight",
        )


def inspect(mode, key, case):
    place, chosen, plan, row = case
    data = trace.atlas(place, mode)
    consistent(
        row["grid"]["mode"] == mode and row["grid"]["layout"] == data["layout"],
        "mismatched geometry",
    )
    trace.course_reading(row, plan, data, mode)
    state = row["reach"]
    jumps = row["route"]["transits"]
    pilot = state["pilot"]
    require(
        state["closed"] == (len(jumps) == 2)
        and pilot == (jumps[0]["actor"] if jumps else None),
        "different entry",
    )
    note = state["discovery"]
    hand = state["hand"]
    method = plan["policy"]["method"]
    need = bool(jumps)
    require(
        state["lb"] == (11 if plan["world"]["situation"]["object"] == "heavy" else 1),
        "load mismatch",
    )
    require(bool(note) == need, "attempt without identified opportunity")
    if jumps:
        require(
            jumps[0]["at"] + 6 <= state["consent"]
            and all(pilot == x["actor"] for x in jumps),
            "missing agreement",
        )
    if note:
        condition = plan["world"]["situation"]["object"]
        require(
            note["finding"] == condition
            and note["at"] >= state["consent"]
            and note["actor"] == pilot,
            "false observation",
        )
        feet = trace.envelope(place, mode)[0]
        consistent(
            note["feet"] == (feet if condition in ("loose", "heavy") else None),
            "incorrect target range",
        )
        consistent(
            bool(hand)
            == (
                chosen
                and method in ("consider", "wait")
                and condition == "loose"
                and feet <= 30
            ),
            "unavailable or missing cast",
        )
    if hand:
        require(
            note
            and hand["actor"] == pilot
            and hand["at"] >= note["at"] + 6
            and hand["until"] == hand["at"] + 60,
            "impossible grip",
        )
        require(
            bool(hand.get("control"))
            == (not state["alert"] and plan["policy"]["method"] != "wait"),
            "interruption ignored",
        )
        if hand.get("control"):
            consistent(hand["control"]["feet"] == note["feet"], "wrong return cost")
    encounter(row, plan, mode, place)
    walk_trace(
        row, data, mode, plan["world"].get("b13Cover", "total") == "total", method
    )


def group_cost(data, mode, walk, budgets, stop, method):
    # Independently reconstruct the diagonal phase from individual cells.
    # A player can stop at a bend, but a second declaration during one
    # turn cannot erase a diagonal. Budget is the actual Guide's Speed.
    spent = {}
    diagonals = 0
    last = None
    for when, a, b, to in walk:
        cells = data["paths"][a, b]
        if when != last:
            require(
                last is None or when >= last + 6, "two movement budgets in one turn"
            )
            diagonals = 0
            spent[when] = 0
            last = when
        elif method == "walk":
            raise ValueError("old route compressed")
        if to != b:
            require(
                stop
                and when == stop["at"]
                and to == f"stop/{a}>{b}/{stop['step']}"
                and (a, b) == (stop["from"], stop["to"])
                and 0 < stop["step"] < len(cells) - 1
                and cells[stop["step"]] == stop["point"],
                "wrong interruption",
            )
            cells = cells[: stop["step"] + 1]
        for x, y in pairwise(cells):
            if sum(u != v for u, v in zip(x, y, strict=True)) > 1:
                diagonals += 1
                if mode == "alternating" and diagonals % 2 == 0:
                    spent[when] += 5
            spent[when] += 5
    consistent(
        budgets == [[at, 30, n] for at, n in spent.items()]
        and all(0 < n <= 30 for n in spent.values()),
        "wrong movement budget",
    )
    return sum(spent.values())


def walk_trace(row, data, mode, shield, method):
    g = row["grid"]
    hit = g["touch"]
    route = row["reach"]["walking"]
    budgets = row["reach"]["budgets"]
    if hit and hit[1] == "assassin":
        trace.walk(row, data, mode)
        require(
            not route
            and not budgets
            and not row["reach"]["hand"]
            and row["vane"] is None,
            "past B6",
        )
        return
    base = data["floor"]
    total = 2 * sum(
        trace.span(trace.diff(data["paths"][edge][0], data["paths"][edge][-1]), mode)
        for edge in base
    )
    expected = []
    if not row["reach"]["hand"] and row["route"]["transits"]:
        outbound = data["loot"]
        expected = outbound + [(b, a) for a, b in reversed(outbound)]
        dc = next(t[2] + 7 for t in row["team"]["rolls"] if t[1] == "hide" and t[3])
        seen = None
        for j, edge in enumerate(outbound):
            cells = data["paths"][edge]
            for i, p in enumerate(cells[1:], 1):
                d = trace.dragon(tuple(p), mode)
                if (not shield and d <= 60) or (d <= 30 and dc <= 21):
                    expected = outbound[: j + 1]
                    seen = (d, p if i < len(cells) - 1 else None)
                    break
            if seen:
                break
        consistent(bool(hit) == bool(seen), "missed or invented intercept")
        if seen:
            consistent(seen == (hit[2], hit[4]), "stop beyond first contact")
            if seen[1] is not None:
                consistent(
                    g["interrupted"]["point"] == seen[1]
                    and g["interrupted"]["at"] == row["reach"]["alert"]["at"],
                    "wrong stopped position",
                )
        elif row["vane"] is None:
            require(
                any("No identified" in reason for _, reason in row["gaps"]),
                "missing return",
            )
            expected = outbound
    consistent([(a, b) for _, a, b, _ in route] == expected, "wrong paid path")
    consistent(
        (bool(route) and route[-1][2] != route[-1][3]) == bool(g["interrupted"]),
        "untracked stop",
    )
    total += group_cost(data, mode, route, budgets, g["interrupted"], method)
    consistent(
        [total, 2 * len(base) + len(expected)] == [g["walk"], g["moves"]],
        "wrong walk length",
    )


def opening_count(pilot_modifier):
    """The caster must act before both monster groups. Players choose
    their own tie order. The DM resolves enemy ties first in this study."""
    require(pilot_modifier in (2, 3), "unsupported pilot")
    favorable = 0
    for face in range(1, 21):
        total = face + pilot_modifier
        n = 1
        for mod, is_ally in ((12, False), (3, False), (3, True)):
            n *= sum(
                1
                for die in range(1, 21)
                if die + mod < total or is_ally and die + mod == total
            )
        favorable += n
    return {"first": favorable, "outOf": 20**4}


def sources():
    from .live_pilot import ROOT
    from .validation import digest

    refs = [
        (
            "book/book-xphb.json",
            "/bookData/0/data/1/entries/16/entries/2/entries/2",
            "588c2015e1bf5c5d8382020fbfe2b1c4c979931807f26e56e7c9175acc0b11e6",
        ),
        (
            "book/book-xphb.json",
            "/bookData/0/data/7/entries/3/entries/6/entries/2",
            "0d5f1d582b36513eb12e9df7f914f695ff3de0b30f612098ea178e5c0bffa1e5",
        ),
        (
            "book/book-xphb.json",
            "/bookData/0/data/7/entries/3/entries/8/entries/1/entries/1",
            "0a129867279a3d10b1b981827273fd565ad3904a9cf3cbad4200caed76c59c67",
        ),
        (
            "book/book-xmm.json",
            "/bookData/0/data/0/entries/6/entries/6",
            "d148a8b4c7aa98586e86a759584e9fbcf1c23cc00db79024035f8ba4e7798c58",
        ),
        (
            "book/book-xmm.json",
            "/bookData/0/data/0/entries/6/entries/25",
            "cf0040a39767c2d53a9cb30199e6e271bceee58ccaa71e7c70af306a9dcf5de4",
        ),
        (
            "adventure/adventure-drde-bts.json",
            "/adventureData/0/data/1/entries/7/entries/6/entries/13",
            "068e8b64132985db7d04a2f692e2bb3047daa353a1d985b68133184037622a48",
        ),
        (
            "adventure/adventure-drde-bts.json",
            "/adventureData/0/data/1/entries/7/entries/6/entries/6",
            "eca571feae8d5fd1f006e84ca3c8ae3613feef99a3235f88e381af3b1e2d0964",
        ),
    ]
    for file, ptr, stamp in refs:
        row = json.loads((ROOT / "5etools-src/data" / file).read_bytes())
        for step in ptr[1:].split("/"):
            row = row[int(step) if step.isdecimal() else step]
        require(digest(row) == stamp, "changed spell, combat or story context")
    return refs
