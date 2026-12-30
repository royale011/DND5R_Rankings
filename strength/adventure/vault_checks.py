"""Check that access, the declaration, the individual turn and the payment all agree."""

from collections import Counter

from . import horizon_check as prior
from . import rejoin_check as team
from .chain_catalog import require


def common(v):
    require(
        v["rankEligible"] is False and not v["problem"] and v["at"] < 28800,
        "unexpected scope",
    )
    if not v.get("west"):
        team.check_care(v)
    team.verify_support(v)
    prior.arrival(v)
    casting = [e for e in v["watch"] if e[2] == "cast-banishment"]
    require(
        len(casting) == sum(d["kind"] == "exile-attempt" for d in v["banish"]),
        "incomplete effect",
    )
    prior.exile(v | {"watch": casting})
    if v["q"].get("boost"):
        team.verify_early(v)
    for when, hero, action, rank, route, _ in v["spells"]:
        require(
            route in ("slot", "cantrip") and bool(rank) == (route == "slot"),
            "invalid casting resource",
        )
    totals = Counter(
        (t, i)
        for t, i, op, n, via, target in v["spells"]
        if via == "slot" and op != "cast-shield"
    )
    require(all(n == 1 for n in totals.values()), "shared own-turn spell slot")
    if not v.get("dutyTime"):
        for (id_, hp, current), (name, hd, start, con, speed), body in zip(
            v["actors"], v["stock"], v["final"], strict=True
        ):
            require(
                id_ == name == body["id"]
                and body["hp"] == hp
                and 0 <= hp <= body["maxHp"]
                and hd == v["q"]["level"],
                "wrong actor",
            )
            used = Counter(
                n
                for t, i, op, n, via, target in v["spells"]
                if i == id_ and via == "slot"
            )
            require(
                len(current) == len(start)
                and sum(start) - sum(current) == sum(used.values())
                and all(
                    a - used[rank] == b >= 0
                    for rank, (a, b) in enumerate(zip(start, current, strict=True), 1)
                ),
                "unmatched expenditure",
            )


def verify_news(v):
    q = v["q"]
    require(
        q["exile"] == "blocked" and len(v["news"]) == 1 and len(v["invested"]) <= 1,
        "missing information",
    )
    (n,) = v["news"]
    require(n["at"] == n["when"] and n["actor"] == "cleric", "unheard report")
    spell = [s for s in v["spells"] if s[2] == "cast-banishment"]
    if q["notice"] == "briefed":
        require(
            n["source"] == "briefing"
            and n["point"] == "gatehouse"
            and n["at"] == 6
            and not spell,
            "missed briefing",
        )
    elif q["notice"] == "warned":
        require(
            n["source"] == "at-barracks"
            and n["point"] == "area35"
            and not spell
            and any(
                z[:5] == [n["at"], "cleric", "walk", "movement", "area35"]
                for z in v["turns"]
            ),
            "unavailable warning",
        )
    else:
        require(
            q["notice"] == "discovered"
            and n["source"] == "spell-denied"
            and spell == [[n["at"], "cleric", "cast-banishment", 4, "slot", "troll35"]]
            and len(v["banish"]) == 1
            and v["banish"][0]["sealed"],
            "free insight",
        )
    payments = [s for s in v["spells"] if s[2] == "cast-aid"]
    require(
        len(v["watch"]) == len(spell) + len(payments)
        and len(v["invested"]) == len(payments),
        "unpaid fallback",
    )
    for w in v["watch"]:
        require(
            w[1] == "cleric"
            and w[3:5] == ["main", 4]
            and "prepared" in w[5]
            and (
                w[2] == "cast-aid"
                and "Aid" in w[5]
                or w[2] == "cast-banishment"
                and "Banishment" in w[5]
            ),
            "missing preparation",
        )
    for e in v["invested"]:
        require(
            e["known"]
            and e["at"] >= n["at"] + (6 if spell else 0)
            and e["end"] == e["at"] + 28800
            and e["point"] == n["point"]
            and e["targets"] == ["wizard", "cleric", "warlock"]
            and e["places"] == [e["point"]] * 3
            and payments[0][:5] == [e["at"], "cleric", "cast-aid", 4, "slot"],
            "foreknowledge",
        )
        require(
            len(e["covered"]) == 3 and [z["id"] for z in e["covered"]] == e["targets"],
            "lost recipient",
        )
        for z in e["covered"]:
            require(
                z["before"]["hp"] > 0
                and all(z["before"][h] + 15 == z["after"][h] for h in ("hp", "maxHp")),
                "wrong increase",
            )


def identical(b, v):
    skip = {
        "q",
        "code",
        "driver",
        "preCourt",
        "stamp",
        "earlier",
        "start",
        "approachStamp",
    }
    require(
        all(b[k] == v[k] for k in b if k not in skip)
        and all(v["start"][k] == b["start"][k] for k in ("at", "actors", "cause"))
        and v["earlier"]["arrivals"] == b["earlier"]["arrivals"],
        "altered control",
    )


def shield(v):
    q = v["q"]
    plan = q["shield"]
    require(plan in ("off", "hidden", "open", "second"), "unknown policy")
    hits = [
        (t, actor, i, damage, crit)
        for t, actor, serial, parts in v["salvos"]
        for i, (target, hp, damage, end, crit) in enumerate(parts)
        if target == "wizard"
    ]
    require(
        v["guardHits"] == [[t, i] for t, i, _, parts in v["salvos"]], "lost main action"
    )
    charges = iter(v["counters"])
    seen = set()
    active = None
    for e, (t, g, j, amount, critical) in zip(v["windows"], hits, strict=True):
        require(
            [e["at"], e["attacker"], e["strike"]] == [t, g, j]
            and e["points"] > 0
            and e["face"] in range(1, 21),
            "unmatched hit",
        )
        require(
            e["raw"] == (e["face"] == 20 or e["face"] != 1 and e["total"] >= e["ac"]),
            "not a hit",
        )
        marker = e["marker"]
        prev = bool(active and marker == active["marker"] and t <= active["at"] + 6)
        require(
            prev == e["prior"] and (not prev or not e["allowed"]), "premature reset"
        )
        visible = {"hit": e["raw"]}
        if plan == "open":
            visible.update(ac=e["ac"], total=e["total"], twenty=e["face"] == 20)
        require(visible == e["observation"], "private total")
        if e["cast"]:
            rank = e["cast"]
            require(
                e["raw"]
                and e["allowed"]
                and not prev
                and marker not in seen
                and plan != "off"
                and (plan != "open" or e["face"] != 20 and e["total"] < e["ac"] + 5)
                and rank == (1 if e["old"][0] else 2)
                and (rank == 1 or plan == "second"),
                "unavailable response",
            )
            receipt = next(charges, None)
            require(
                receipt
                and receipt[:3] == [t, "wizard", "reaction"]
                and receipt[4] == rank
                and "prepared" in receipt[5]
                and "Shield" in receipt[5],
                "unpaid Shield",
            )
            active = e
            seen.add(marker)
        require(
            e["boosted"] == (prev or bool(e["cast"]))
            and e["stopped"]
            == (
                e["raw"]
                and e["boosted"]
                and e["face"] != 20
                and e["total"] < e["ac"] + 5
            ),
            "incorrect AC",
        )
        require(
            bool(amount) == (e["raw"] and not e["stopped"])
            and critical == (e["crit"] and not e["stopped"]),
            "wrong damage",
        )
        require(
            all(
                a - int(k == e["cast"]) == b >= 0
                for k, (a, b) in enumerate(zip(e["old"], e["slots"], strict=True), 1)
            ),
            "wrong slot",
        )
    require(
        not next(charges, None)
        and len(seen)
        == len({r[3] for r in v["counters"]})
        == sum(s[2] == "cast-shield" for s in v["spells"]),
        "unmatched reaction",
    )


def rescue(v, earlier):
    q = v["q"]
    if not q["meet"]:
        identical(earlier, {**v, "watch": v["watch"]})
    require(
        v["channels"] + len(v["sparks"]) == 3
        and len(v["sparks"]) == sum(t[2] == "divine-spark" for t in v["turns"]),
        "unaccounted divinity",
    )
    for n, e in enumerate(v["sparks"]):
        require(
            q["amulet"]
            and e["from"] == e["to"] == "g33-rim"
            and e["actor"] == "cleric"
            and e["target"] != "cleric"
            and not any(e["slot"])
            and [e["at"], "cleric", "divine-spark", "main", e["target"], None]
            in v["turns"],
            "no healing authority",
        )
        require(
            e["balance"] == 3 - n
            and e["left"] == 2 - n
            and e["level"] in (9, 10)
            and len(e["faces"]) == 2
            and all(1 <= die <= 8 for die in e["faces"])
            and e["points"] == sum(e["faces"]) + e["wis"]
            and e["wis"] == 5,
            "bad healing",
        )
        require(
            e["before"]["hp"] == 0
            and e["after"]["hp"] == e["healed"]
            and not e["held"]
            and e["prone"],
            "free stand or key",
        )
    require(
        all(
            s[3] == (40 if q["spare"] else 20) - i for i, s in enumerate(v["shots"], 1)
        ),
        "empty quiver",
    )
