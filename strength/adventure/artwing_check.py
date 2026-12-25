"""Audit live encounters, positions, payments, voices and carried equipment."""

import hashlib
from fractions import Fraction

from . import bayvisit_report as parent
from . import bayvisit_window as clock
from .chain_catalog import require
from .validation import digest, encode


def chance(bonus, appeal_die=False):
    return Fraction(
        sum(
            d + bonus >= 10 or (appeal_die and d + bonus + h >= 10)
            for d in range(1, 21)
            for h in range(1, 7)
        ),
        120,
    )


def face(sides, *parts):
    for i in range(64):
        roll = int.from_bytes(hashlib.sha256(encode([*parts, i])).digest()[:4], "big")
        if roll < 2**32 - 2**32 % sides:
            return 1 + roll % sides
    raise ValueError("no random word")


def events(v, key):
    return [s for s in v["storage"]["response"]["journal"] if s["event"] == key]


def times(v, key):
    return [t for t, action, _ in v["storage"]["events"] if action == key]


def one(v, op):
    stamps = times(v, op)
    require(len(stamps) <= 1, "duplicate " + op)
    return stamps[0] if stamps else None


def check(v, old, case):
    q = v["q"]
    r = q["expedition"]
    group = r["responseToStaff"]
    branch = r.get("encourage")
    visit = clock.CASES[case]
    s = v["storage"]
    proof = s["response"]
    original = old["storage"]
    method = r["storage"]["method"]
    guide = r["prep"]["agent"]
    runner = "three"
    outcome = v["route"]["why"]
    require(
        not v["rankEligible"]
        and proof["response"] == group
        and visit.packet() == r["storage"]["visit"]
        and s["heard"] == original["heard"]
        and s["contacts"] == original["contacts"],
        "changed staff or disclosure",
    )
    first = original["contact"]
    if not first:
        require(
            case == "blocked"
            and outcome == "V15"
            and [e for e in original["events"] if e[0] <= 7134]
            == [e for e in s["events"] if e[0] <= 7134]
            and 7134 == times(v, "examine-bay")[-1]
            and one(v, "take-post") < clock.CLOSE,
            "unjustified backup",
        )
    else:
        require(
            first == s["contact"]
            and events(v, "seen")[0]["at"] == first["at"]
            and s["events"][: len(original["events"])] == original["events"],
            "not the same interruption",
        )
        if first["at"] < clock.CLOSE:
            (leave,) = events(v, "returned")
            require(
                leave["at"] == first["at"] + 6
                and leave["actor"] == runner
                and [leave["at"], runner, "return-to-gala", [[runner, "gallery", None]]]
                in v["responseLog"]
                or leave["at"] == first["at"] + 6
                and leave["carried"]
                and any(
                    t == leave["at"]
                    and i == runner
                    and op == "return-to-gala"
                    and [runner, "gallery", None] in changes
                    and ["studded", "gallery", runner] in changes
                    for t, i, op, changes in v["responseLog"]
                ),
                "unpaid step out",
            )
            require(
                bool(events(v, "questioned")) == (group != "redirect"), "wrong guard"
            )
        else:
            (notice,) = events(v, "report")
            (arrived,) = events(v, "guard-arrives")
            t = first["at"]
            require(
                notice["at"] == t + 12
                and notice["heardBy"] == "wing-guard"
                and arrived["at"] == t + 18 == v["at"]
                and arrived["present"] == [runner]
                and arrived["armor"] == s["armor"]
                and [t + 12, None, "staff-report", [["supply-worker", "gallery", None]]]
                in v["responseLog"]
                and [t + 18, None, "check-door", [["wing-guard", "bay", None]]]
                in v["responseLog"]
                and proof["officer"] == "bay"
                and s["porter"]["at"] == "gallery"
                and v["dead"]["status"] == "after-hours-contact"
                and outcome == "contact",
                "no actual staff contact",
            )
            require(
                not events(v, "appeal") and not v["night"]["held"],
                "invented detention or appeal",
            )
            if method in ("exchange", "cache"):
                expected = clock.CLOSE + 60 + (6 if method == "cache" else 0)
                require(bool(s["fitted"]) == (v["at"] >= expected), "worn too soon")
    if events(v, "questioned"):
        (guard,) = events(v, "questioned")
        require(
            guard["face"] == face(12, "1C/roster", q["seed"])
            and guard["who"] == "wing-guard",
            "substituted officer",
        )
    if group == "appeal":
        (appeal,) = events(v, "appeal")
        shared = method == "exchange" and (
            case in ("inside", "north") or branch == "companion" and case == "interrupt"
        )
        speaker = guide if shared and not r.get("singleGuest") else runner
        mod = {"three": -1, "one": 5, "examined": 2}[speaker]
        score = face(20, "1C/check", q["seed"], speaker, "gala-persuasion", 1)
        extra = face(6, "1C/guest", q["seed"], runner) if branch == "die" else 0
        require(
            appeal["at"] < clock.CLOSE
            and appeal["at"]
            == guard["at"] + (18 if method == "exchange" and case == "inside" else 6)
            and [appeal["at"], speaker, "appeal-to-guard", []] in v["responseLog"]
            and appeal["face"] == score
            and appeal["actor"] == speaker
            and appeal["basis"]["modifier"] == mod
            and appeal["basis"]["field"] == "mod.Persuasion"
            and appeal["dc"] == 10
            and appeal.get("extra", 0) == extra
            and score + mod + extra == appeal["total"]
            and (score + mod + extra >= 10) == appeal["success"]
            and bool(events(v, "shout")) != appeal["success"],
            "different speaker or payment",
        )
        if extra:
            g = v["gift"]
            require(
                score + mod < 10
                and g["target"] == speaker == runner
                and g["given"] <= appeal["at"] < g["until"]
                and g["spent"] == [appeal["at"], "appeal", speaker, extra]
                and g["before"] - g["after"] == 1
                and r["song"]["roll"] is None
                and not any(x[2] == "augment" for x in v["transitions"])
                and not any(
                    x[1] == "spend" and x[2] == 1 for x in r["effort"]["events"]
                ),
                "double-spent inspiration",
            )
        require(
            (outcome == "guard called backup") == bool(events(v, "shout")),
            "no shouted alarm",
        )
    if outcome == "V15":
        (end,) = events(v, "stall")
        start = (
            events(v, "returned")[0]["at"]
            + (12 if method == "exchange" and case == "inside" else 0)
            if first
            else times(v, "examine-bay")[-1]
        )
        require(
            end["at"] == start + 60 < clock.CLOSE == v["at"]
            and proof["guide"] == proof["runner"] == "V15"
            and any(s[1:3] == [runner, "change-shelter"] for s in v["responseLog"]),
            "stalls not reached",
        )
    if outcome != "route observation":
        require(
            outcome in ("guard called backup", "contact", "V15", "closing outside")
            and not any(
                t[2] in ("receipt", "roof-step", "recover-egg")
                for t in v["transitions"]
            )
            and all(
                v["award"][k] is None for k in ("handoff", "free", "total", "event")
            ),
            "credit on unresolved route",
        )
        return
    t = times(v, "enter-bay")[-1]
    entered = [x[0] for x in v["responseLog"] if x[2] == "enter-bay" and x[1] == runner]
    require(
        len(entered) == 2
        and entered[-1] - 6 == times(v, "quiet")[-1] >= visit.end
        and t < clock.CLOSE
        and one(v, "take-post") < clock.CLOSE
        and one(v, "departed") == visit.end
        and s["armor"] == r["actualArmor"]
        and v["gate"]["clearance"]
        and v["gate"]["fixed"],
        "premature return or launch",
    )
    for tm, busy, _ in s["events"]:
        if busy in ("quiet", "occupied"):
            require(
                (busy == "occupied") == (visit.arrival <= tm < visit.end),
                "invented absence",
            )
    if method in ("cache", "exchange"):
        require(
            s["fitted"]
            and s["at"]["holder"] == runner
            and s["armor"] == 15
            and one(v, "fit-suit") == 7260 + (6 if method == "cache" else 0),
            "lost armor",
        )
        if method == "exchange" and case == "inside":
            require(
                len(times(v, "fetch-suit")) == 2
                and len(events(v, "packed")) == 1
                and any(
                    op == "return-armor" and ["studded", "bay", "loan-bag"] in moves
                    for _, _, op, moves in v["responseLog"]
                ),
                "lost suit",
            )
    else:
        require(
            not s["fitted"] and s["armor"] == (16 if method == "spell" else 13),
            "wrong armor",
        )
    if method == "spell":
        require(
            v["ward"]["remaining"] == 1 and v["ward"]["payment"] == [["three", 6, 1]],
            "mage did not pay",
        )


def terminal(row, ref):
    key, first, h, v, r, b = row
    e = b["q"]["expedition"]
    parent.previous.audit.check(key, "pass", first, h, v, r, ac=e["actualArmor"])
    packet = b["q"]
    if e.get("encourage") == "die":
        # The parent verifies a single earlier spend against the token.
        # Supply the already verified earlier use, never a later roll.
        packet = packet | {
            "expedition": e | {"song": e["song"] | {"roll": b["gift"]["spent"]}}
        }
    parent.previous.audit.observe(
        key, h, v, r, packet, b, binding=(b["edition"], b["driver"])
    )
    require(
        all(
            str(value) == ref[k]
            for k, value in (
                ("end", b["at"]),
                ("hp", b["body"][-1][2]),
                ("armor", e["actualArmor"]),
                ("delivery", int(b["award"]["handoff"] == 75)),
                ("free", int(b["award"]["free"] == 25)),
                ("trace", digest([first, h, v, r])),
            )
        ),
        "unexplained change to late route",
    )
