"""Check motion, clocks, assignments, tool availability and result claims from the returned records."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

import assemble
import ledger
import matrix
import play

from strength.adventure import frontier_town_report as town
from strength.adventure import road_audit, roving_alert, sentinel_channel, slot_evidence
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum


def heal(q, x, journal):
    day = q.get("day")
    paid = [v for v in journal["paid"] if v["kind"] == "life"]
    expected = []
    for e in paid:
        require(
            e["rank"] >= 1
            and e["plus"] == 2 + e["rank"]
            and e["cost"] == 0
            and e["who"] == "cleric"
            and e["before"] + e["received"] == e["after"]
            and 0 <= e["received"] <= e["plus"] + e["rolled"]
            and e["now"] == e["own"] + (e["received"] if e["patient"] == e["who"] else e["self"])
            and 0 <= e["self"] <= e["plus"]
            and not (e["self"] and (e["patient"] == e["who"] or day == "2A" or e["received"] == 0)),
            "unpaid or recursive gain",
        )
        expected.append((e["at"], e["patient"], e["rank"]))
    logged = [
        (time, seen["patient"], seen["rank"])
        for name, time, seen, _ in journal["tests"]
        if name == "slot-heal"
    ]
    require(
        expected == (logged if journal["mode"] in ("fixed", "team") else []), "unmatched life count"
    )
    if day == "2A":
        events = [
            t
            for t in x["events"]
            if t["action"] in ("Healing Word", "Cure Wounds")
            and t.get("actorId", t.get("id")) == "cleric"
        ]
        require([(t["at"], t["target"], t["rank"]) for t in events] == logged, "treatment missing")
        # The original geometry verifier uses rolled as the entire healing
        # entitlement. Preserve raw dice separately and check both before
        # projecting the entitlement into its expected verification input.
        if expected:
            x = dict(x, events=[dict(r) for r in x["events"]])
            events = [
                t
                for t in x["events"]
                if t["action"] in ("Healing Word", "Cure Wounds")
                and t.get("actorId", t.get("id")) == "cleric"
            ]
            for t, e in zip(events, paid, strict=True):
                require(
                    t["rolled"] == e["rolled"]
                    and t["restored"] == e["received"]
                    and t["before"]["hp"] == e["before"]
                    and t["after"]["hp"] == e["after"],
                    "heal projection",
                )
                t["rolled"] += e["plus"]
        return x
    slots = [
        (at, target, rank)
        for at, c, k, rank, how, target in x["spells"]
        if c == "cleric" and k in ("cast-cure-wounds", "cast-healing-word") and how == "slot"
    ]
    require(Counter(slots) == Counter(logged), "room healing payment")
    for name, at, seen, options in journal["tests"]:
        if name == "reserve-second":
            require(
                seen["slots"][0] >= 2
                and seen["slots"][1] > 0
                and options["parent"] == options["fixed"] == 2
                and options["orders"] == options["team"] == 1
                and (at, seen["id"], options[journal["mode"]]) in logged,
                "not cast at reserved rank",
            )
    return x


def city(record):
    q = record["q"]
    j = record["journal"]
    x = heal(q, record["record"], j)
    priorities = [z for z in j["tests"] if z[0] == "assign-aid"]
    require(len(priorities) <= 1, "repeated preventive action")
    if priorities:
        _, at, s, options = priorities[0]
        require(
            s["wordSlots"] > 0
            and "Healing Word" in x["begin"]["prepared"][1]
            and options["fixed"] == options["parent"] == "party"
            and options["orders"] == options["team"] == "residents",
            "missing fallback",
        )
        q = dict(q, priority=options[j["mode"]])
        (action,) = [r for r in x["events"] if r["action"] == "Aid"]
        expected = s["a" if q["priority"] == "party" else "b"]
        require(
            action["at"] == at and [r[0] for r in action["changes"]] == expected,
            "wrong assigned group",
        )
    intervals, _code, arrived = town.bounds(q, x)
    view = {
        "bounds": intervals,
        "inside": arrived,
        "deaths": sum(int(v[3]) for v in x["end"]),
        "at": x["now"],
        "paid": sum(t[1] for t in (("slot", len(e[2])) for e in x["paid"])),
        "gaps": len(x["gap"]),
    }
    return view, {"input": q, "arm": j["mode"], "observation": x}


def dungeon(z):
    q = z["q"]
    x = z["record"]
    j = z["journal"]
    heal(q, x, j)
    variant = z.get("changed")
    if variant:
        turn = variant["at"]
        level = variant["level"]
        tag = roving_alert.draw(
            roving_alert.Occasion("party", "g31-g33", turn, "hall", "post", level, level, True),
            q["level"],
            q["seed"],
        )
        require(
            level in (0, 1)
            and tag["detail"] == "Wight"
            and q["returnGroup"] == sentinel_channel.patrol(q, 2)
            and x["q"] == dict(q, returnGroup=q["detail"])
            and q["detail"]["kind"] == "Wight"
            and any(
                e["kind"] == "return-check"
                and e["level"] == level
                and e["at"] == turn
                and not e["covering"]
                for e in x["boundary"]
            )
            and [a for a in variant["tests"] if a[1] < turn]
            == [a for a in j["tests"] if a[1] < turn],
            "unjustified replacements",
        )
    else:
        require(q == x["q"], "changed arrival")
    if x["passed"]:
        proof = x["proof"]
        require(
            proof
            and proof["key"] == "rebel-key"
            and proof["at"] == x["at"]
            and proof["custodian"] == x["key"]["holder"] == "follow-lead"
            and any(t[2:5] == ["give", "free", "follow-lead"] for t in x["turns"]),
            "unknown receiver",
        )
    require(
        len(set(x["halted"])) == len(x["halted"]) and set(x["halted"]) <= {"g31", "g33"},
        "wrong gates",
    )
    return {
        "halted": len(x["halted"]),
        "passed": x["passed"],
        "ready": x["reusable"],
        "complete": bool(x["passed"] and x["reusable"] and len(x["halted"]) == 2),
        "dead": sum(
            t["dead"] for t in x["final"] if t["id"] in ("cleric", "wizard", "warlock", "rogue")
        ),
        "at": x["at"],
        "stop": x["stop"],
        "alarm": x["alert"]["book"],
        "patrol": variant["to"] if variant else None,
        "first": x["actors"][1][2][:2],
        "before": x["start"]["at"],
    }


def hills(z):
    v = z["record"]
    r = v["report"]
    j = z["journal"]
    require(
        v["message"]["reply"] and all(m["heard"] and m["at"] in (3630, 4530) for m in v["moves"]),
        "unknown turning",
    )
    plan = j["tests"][0]
    require(
        plan[0] == "cover-two-roads" and plan[1] == 3630 and plan[2]["knows"],
        "declared before briefing",
    )
    started = plan[-1][j["mode"]]
    require(
        all(
            m["at"] == (3630 if started == "posts" else 4530)
            and (started == "posts" or "force1" in m["seen"])
            for m in v["moves"]
        ),
        "unknown post",
    )
    turns = set()
    for a in j["paid"]:
        require(
            a["kind"] == "light"
            and a["at"] not in turns
            and a["cost"] == len(a["faces"])
            and 0 < a["cost"] <= 2
            and all(1 <= x <= 6 for x in a["faces"])
            and 0 < a["received"] == a["after"] <= sum(a["faces"])
            and any(
                k == "rescue-light"
                and at == a["at"]
                and fields["target"] == a["target"]
                and fields["distance"] <= 60
                and picks[j["mode"]]
                for k, at, fields, picks in j["tests"]
            ),
            "missed action",
        )
        turns.add(a["at"])
    require(j["initial"] == (12 if j["mode"] not in ledger.PAIR else 0), "missing dice")
    hold = sum(bool(t["halted"]) for t in r["forces"])
    pending = sum(not (t["halted"] or t["passed"]) for t in r["forces"])
    arrived = road_audit.transfer(v)
    dead = sum(a[2] for a in r["actors"])
    low = 45 * hold + 10 * int(arrived)
    return {
        "plan": started,
        "issued": len(v["moves"]),
        "at": r["at"],
        "held": hold,
        "map": arrived,
        "dead": dead,
        "pending": pending,
        "gaps": len(r["gaps"]),
        "score": [low, low + 45 * pending + 10 * int(not arrived and dead < 4)],
    }


def bridge(z, f):
    x = z["record"]
    p = x["price"]
    j = z["journal"]
    rogue = j["mode"] in ("team", "orders")
    skill = rogue and j["mode"] == "team"
    d20 = play.bridge.faces.SEEDS.index(z["q"]["seed"]) + 1
    check = max(d20, 10) + 6 if rogue else d20 + 11
    die = f if skill and check < 20 else 0
    charged = bool(die and check + die >= 20)
    require(
        p["faces"] == [d20]
        and p["total"] == check + die
        and p["success"] == (check + die >= 20)
        and p.get("die", 0) == die
        and x["delivered"] == (750 if p["success"] else 500)
        and x["paid"] + x["delivered"] == 1000
        and x["guards"] == 2
        and len(j["paid"]) == int(bool(die))
        and j["remaining"] == j["initial"] - int(charged)
        and x["q"]["spokesperson"] == ("rogue" if rogue else "warlock"),
        "different price",
    )
    return {
        "d20": d20,
        "fee": x["paid"],
        "delivered": x["delivered"],
        "charge": charged,
        "until": x["end"],
    }


def summarize(z, f, day, buckets):
    q = z["q"]
    if day == "4C":
        return bridge(z, f)
    if day == "3A":
        return hills(z)
    if day in ("doors", "2E"):
        return dungeon(z)
    view, g = city(z)
    buckets[q["seed"]].append(g)
    return view


def group(work, day, out):
    rows = play.read(work / "catalog.json")
    tests = {}
    dur = {}
    buckets = defaultdict(list)
    panel = work / ledger.PLACES[day]
    for mode in assemble.MODES:
        path = panel / mode
        meta = play.read(path / "index.json")
        require(meta["rankEligible"] is False, "eligibility")
        dur[mode] = meta["timings"]
        for (i, m, f), (n, t, die, h) in zip(
            matrix.tests(rows, day, mode), meta["records"], strict=True
        ):
            file = ledger.file(path, i, m, f)
            require((i, m, f) == (n, t, die) and checksum(file) == h, "missing branch")
            row = play.data(file)
            require(rows[i]["request"] == row["q"] and row["journal"]["mode"] == m, "roster")
            ledger.validate(row["journal"])
            value = summarize(row, f, day, buckets)
            tests.setdefault(i, {}).setdefault(m, {})[f] = [
                ledger.identify(row),
                row["journal"],
                value,
                digest(row["record"]),
            ]
    geometry = {}
    if day == "2A":
        require(
            len(buckets) == 48 and all(len(v) == 16 for v in buckets.values()),
            "both rulers and all members",
        )
        for seed, b in buckets.items():
            geometry[seed] = slot_evidence.grid(b)
        require(
            all(v["primary"] == "square" and not v["quarantined"] for v in geometry.values()),
            "whole-batch fallback required",
        )
    result = {
        "day": day,
        "rankEligible": False,
        "cases": [[i, rows[i], t] for i, t in sorted(tests.items())],
        "timings": dur,
        "geometry": geometry,
    }
    out.write_bytes(encode(result))
    print(day, len(tests), digest(result), flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for day in sys.argv[2:]:
        group(root, day, root / (day + ".audit"))
