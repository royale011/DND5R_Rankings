"""Attach public rules, shared observations and executable support conditions."""

from collections import Counter
from fractions import Fraction

from . import advance_observe as risk
from . import cordon_grants
from . import support_facts as facts
from .chain_catalog import require
from .validation import digest


def wolves(kind, side, old, v):
    q = v["q"]
    x = v["follow"]
    require(
        v["contact"]["operation"]["stop"] == x["stop"] == "controlled"
        and not v["rankEligible"]
        and (q["grid"], q["seed"], q["level"], q["driver"], q["follow"])
        == (
            old["grid"],
            int(old["seed"]),
            int(old["level"]),
            old["driver"],
            old["plan"],
        ),
        "other picket",
    )
    pos = {
        b["id"]: b["point"]
        for b in v["contact"]["operation"]["end"]["players"]
        if b["hp"] > 0
    }
    handler = x["calm"]["id"]

    def distance(a, b):
        lo, hi = sorted(abs(i - j) for i, j in zip(a, b, strict=True))
        return 5 * (hi + (lo // 2 if q["grid"] == "alternating" else 0))

    gap = distance(pos[handler], pos["cleric"])
    require(
        handler in [t["id"] for t in x["choices"]]
        and x["exit"] == int(old["exit"])
        and gap == int(old["feet"])
        and gap in (0, 10),
        "wrong roles",
    )
    witness = x.get("guidance")
    paid = int(kind != "still" or gap == 0)
    require(bool(witness) == bool(paid) and x["body"] == x["after"], "invented use")
    c = x["calm"]
    a = x["actions"]
    moves = gap == 10 and kind != "still"
    require(
        [k["key"] for k in a]
        == ["approach-handler"] * int(moves and kind == "extra")
        + ["encourage-handler"] * paid
        + ["settle-wolves", "screen-light"],
        "action accounting",
    )
    clock = x["exit"]
    for item in a:
        require(
            item["before"] == clock and 6 <= item["at"] - clock <= 11, "unpaid wait"
        )
        clock = item["at"]
    require(clock == x["closed"] == x["end"] and a[-2]["at"] == c["at"], "incomplete")
    if moves:
        w = x["walk"]
        require(
            w["start"] == pos["cleric"]
            and w["paid"] == w["need"] == 5
            and w["end"] not in pos.values()
            and w["path"] == [{"point": w["end"], "step": 5}]
            and distance(w["start"], w["end"]) == distance(w["end"], pos[handler]) == 5
            and w["at"] == a[0]["at"]
            and w["at"] <= witness["at"],
            "phantom touch",
        )
    else:
        require(not x.get("walk"), "wrong movement")
    if paid:
        win = facts.Window(
            "Guidance",
            "cleric",
            handler,
            witness["at"],
            "main",
            distance(x["walk"]["end"] if moves else pos["cleric"], pos[handler]),
            True,
            a[-3]["key"] == "encourage-handler"
            and a[-3]["id"] == "cleric"
            and witness["at"] == a[-3]["at"],
            willing=True,
            path=True,
            voice=True,
            gesture=True,
            skill=witness["skill"],
        )
        require(
            win.target == witness["target"]
            and win.feet == witness["distance"]
            and witness["expires"] == win.check()
            and win.effective(
                handler, c["at"], skill="Animal Handling", concentrating=True
            ),
            "late hand",
        )
    hostile = q["follow"] == "touched"
    face = lambda k: cordon_grants.roll(q["seed"], 20, "H3", "soothe", handler, k)
    bonus = cordon_grants.roll(q["seed"], 4, "H3", "Guidance", handler) if paid else 0
    require(
        c["die"] == face("first")
        and c["other"] == (face("second") if hostile else None)
        and c["extra"] == bonus
        and c["mod"] == int(old["bonus"])
        and c["passed"]
        == (min(c["die"], c["other"] or c["die"]) + c["mod"] + bonus >= 15),
        "not the same test",
    )
    if kind == "still":
        require(
            c["passed"] == bool(int(old["passed"])) and x["end"] == int(old["closed"]),
            "historical mismatch",
        )
    z = risk.risk(v, x)
    chance = Fraction(risk.odds(c["mod"], hostile, bool(paid)), 1600)
    return dict(
        seed=q["seed"],
        mode=q["grid"],
        entry=q["posture"],
        level=q["level"],
        side=side,
        actor=handler,
        attitude="hostile" if hostile else "ordinary",
        modeOfHelp=kind,
        startingFeet=gap,
        approach=5 * int(moves),
        paid=paid,
        elapsed=c["at"] - x["exit"],
        delay=c["at"] - (int(old["closed"]) - 6),
        initialRoll=c["die"],
        second=c["other"],
        extra=bonus,
        passed=int(c["passed"]),
        checks=z["lateChecks"],
        alone=str(chance),
        late=str(chance * (1 - Fraction(z["lateIfProvoked"]))),
        early=str(chance * (1 - Fraction(z["earlyIfProvoked"]))),
    )


def cave(mode, ref, q, r):
    case = q["label"]
    seed = q["world"]["seed"]
    init = r["initial"]
    gift = r["gift"]
    logs = r["window"]
    require(
        r["label"] == case
        and r["seed"] == seed
        and not r["faults"]
        and not r["rankEligible"]
        and init["roster"] == ["Ref" if ref else "Wizard", "Guard", "Bard", "Guide"]
        and init["name"] == "Guide",
        "wrong expedition",
    )
    fire = digest(init["fire"])
    require(len(logs) == 5 and len({v["place"] for v in logs}) == 5, "wrong schedule")
    issue = q["policy"]["giveAt"]
    for e, key, expected in zip(
        logs,
        ("square", "before", "rested", "mile", "shore"),
        ("square", "rest-stop", "rest-stop", "last-mile", "cove"),
        strict=True,
    ):
        require(
            e["place"] == key
            and e["where"] == e["patient"] == expected
            and e["paid"] == (key == issue)
            and e["committed"] == e["t"] + 6 * int(key == issue)
            and e["uses"] - e["left"] == int(key == issue)
            and e["until"] == (e["t"] if case == "separate" else e["committed"]),
            "unauthorized loan",
        )
    road = r["road"]["legs"]
    for i, here, there, leg in (
        (0, 0, 1, "rest-stop"),
        (4, 2, 3, "last-mile"),
        (8, 3, 4, "cove"),
    ):
        group = road[i : i + 4]
        require(
            {g[0] for g in group} == {"warlock", "wizard", "cleric", "rogue"}
            and all(
                g[1:4] == [logs[here]["until"], logs[there]["t"], leg] for g in group
            )
            and logs[there]["t"] - logs[here]["until"] == (3600 if not i else 2400),
            "incorrect travel",
        )
    require(
        len(road) == 12 + 4 * int(r["stop"] == "returned")
        and logs[4]["until"] == r["checkIn"]["at"] <= r["end"] < r["night"],
        "route cutoff",
    )
    before = logs[1]
    begin = before["t"]
    cap = begin + q["world"]["safeSeconds"]
    expected = {}
    for actor in ("wizard", "warlock", "rogue", "cleric"):
        start = begin if case == "separate" else before["until"]
        busy = (
            [(begin, before["committed"])]
            if before["paid"] and actor == "warlock"
            else []
        )
        end = facts.rest(start, cap, busy)
        if end is not None:
            expected[actor] = end
    require(
        len(r["rested"]) == len(expected)
        and dict(r["rested"]) == expected
        and logs[2]["t"] == max([before["committed"], *expected.values()]),
        "unearned recovery",
    )
    remaining = 5
    for event in logs:
        if event["place"] == "rested" and "warlock" in expected:
            remaining = 5
        require(event["uses"] == remaining, "reset")
        remaining = event["left"]
    require(r["checkIn"]["uses"] == remaining, "wrong final balance")
    spent = None
    eligible = False
    if issue == "none":
        require(not gift and not r["debits"], "unearned help")
    else:
        event = next(x for x in logs if x["paid"])
        require(
            len(r["debits"]) == 2
            and r["debits"][0] == [event["t"], gift["token"], 5, 5, True, False]
            and r["debits"][1] == [event["t"], gift["token"], 5, 4, False, False],
            "missing bonus",
        )
        w = facts.Window(
            "Bardic Inspiration",
            "warlock",
            "rogue",
            event["t"],
            "bonus",
            0,
            gift["source"].endswith("classFeature/28"),
            True,
            visible=True,
        )
        require(
            gift["who"] == w.actor
            and gift["target"] == w.target
            and gift["die"] == 10
            and gift["at"] == w.at
            and gift["until"] == w.check(),
            "changed use",
        )
        eligible = w.effective("rogue", r["checkIn"]["at"], failed=True)
        spent = gift["spent"]
        if spent:
            d = spent["die"]
            require(
                w.effective(
                    "rogue", spent["at"], failed=spent["original"] < spent["dc"]
                )
                and spent["total"] == spent["original"] + d
                and 1 <= d <= 10
                and any(
                    a[0] == spent["at"] and a[1] == "rogue" and a[2] == spent["action"]
                    for a in r["receipts"]
                ),
                "expired aid",
            )
    returned = r["stop"] == "returned"
    if returned:
        require(
            {u[0] for u in road[12:]} == set(("wizard", "warlock", "cleric", "rogue"))
            and all(u[1:4] == [r["end"], r["end"] + 8400, "square"] for u in road[12:])
            and r["road"]["gate"]["at"] == "square"
            and r["road"]["gate"]["holder"] == "rogue"
            and r["road"]["at"] == r["end"] + 8400,
            "return probe",
        )
    else:
        require(
            r["road"]["at"] == r["end"] and r["road"]["gate"] == r["gem"],
            "unearned exit",
        )
    require(
        returned
        == (
            r["guide"] == "cove"
            and r["gem"]["holder"] == "rogue"
            and r["gem"]["at"] == "cove"
        ),
        "not returned",
    )
    return dict(
        mode=mode,
        side="ref" if ref else "full",
        seed=seed,
        plan=case,
        at=r["checkIn"]["at"],
        rested=len(expected),
        remaining=remaining,
        valid=int(eligible),
        spent=int(bool(spent)),
        converted=int(bool(spent and spent["total"] >= spent["dc"])),
        stop=r["stop"],
        returnGem=int(returned),
        fire=fire,
        owner=init["name"],
        end=r["end"],
    )


def cask(spec, arm, v):
    require(v["spec"] == spec and not v["rankEligible"], "different party")
    seed = spec["q"]["seed"]
    track = v["examination"]["track"]
    relays = [
        e for e in track if e["action"] == "describe route" and e["to"] == "warlock"
    ]
    require(len(relays) == 1 and relays[0]["id"] == "rogue", "no public directions")
    events = [
        e for e in track if e.get("id") == "warlock" and e["at"] >= relays[0]["at"]
    ]
    checks = [e for e in events if "occurrence" in e]
    spells = [e for e in events if e["action"] == "Guidance"]
    require(
        [e["where"] for e in spells]
        == (["camp"] if arm in ("remote", "stealth", "both") else [])
        + (["barrel"] if arm in ("both", "trade") or arm == "local" and spells else []),
        "unplanned cast",
    )
    require(
        [f[:4] for f in v["treatment"]["fees"] if f[2] == "Guidance"]
        == [[e["at"], "warlock", "Guidance", 0] for e in spells],
        "spell not paid",
    )
    windows = []
    for e in spells:
        w = facts.Window(
            "Guidance",
            "warlock",
            e["target"],
            e["at"],
            e["channel"],
            0,
            True,
            e["rank"] == 0,
            skill=e["skill"],
            willing=True,
            path=True,
            voice=True,
            gesture=True,
            prior=e["before"],
            replace=arm != "local",
        )
        require(
            e["after"] == "Guidance"
            and e["until"] == w.check()
            and e["at"] >= relays[0]["at"]
            and track.index(e) > track.index(relays[0]),
            "wrong concentration or wrong time",
        )
        windows.append(w)
    seen = Counter()
    for q in checks:
        skill = q["skill"]
        seen[skill] += 1
        idx = seen[skill]
        prior_windows = [t for t in windows if t.at < q["at"]]
        useful = prior_windows and prior_windows[-1].effective(
            "warlock", q["at"], skill=skill, concentrating=True
        )

        def die(name, n):
            return facts.roll(
                ["3A/aid-v1", seed, "warlock/" + skill + "/" + name, idx], n
            )

        faces = [die("d20/" + str(i), 20) for i in range(len(q["faces"]))]
        boost = die("d4", 4) if useful else 0
        plain = max(q["floor"], max(faces)) + q["modifier"] - 2 * q["exhaustion"]
        require(
            q["occurrence"] == idx
            and q["faces"] == faces
            and boost == q["guidance"]
            and q["unassisted"] == plain
            and q["total"] == plain + boost
            and q["passed"] == (q["total"] >= q["dc"]),
            "re-rolled Study",
        )
    (test,) = [x for x in checks if x["action"] == "Study barrel image"]
    receipt = v["report"]["receipt"]
    tools = [x for x in events if x.get("interaction") == "probe apparent barrel"]
    require(
        not receipt
        or receipt["recipient"] == "camp-guide-01"
        and receipt["reliable"]
        and receipt["itemId"] == "d33-rift-map"
        and any(
            e["action"] == "read acquired map" and e["at"] < receipt["at"]
            for e in events
        ),
        "phantom discovery",
    )
    return dict(
        seed=seed,
        route=spec["q"]["window"],
        plan=arm,
        casts=len(spells),
        droppedHex=int(any(e["before"] == "Hex" for e in spells)),
        hides=sum(e["action"] == "Hide" and e["at"] < test["at"] for e in checks),
        at=test["at"],
        face=test["face"],
        bonus=test["guidance"],
        passed=int(test["passed"]),
        probe=int(bool(tools)),
        delivered=int(bool(receipt)),
        end=v["report"]["at"],
        receiptAt=receipt["at"] if receipt else None,
    )
