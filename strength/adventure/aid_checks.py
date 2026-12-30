"""Reconstruct observed consequences, one target at a time, before pairing."""

import json
from collections import Counter

from . import recovery_report
from . import relief_ledger as prior
from . import response_value as value
from .field_profiles import require
from .live_pilot import ROOT
from .response_value import Action, Point, Trigger, causes
from .validation import digest

PEOPLE = ("pinned", "unconscious", "kitchen")
MEMBERS = ("cleric", "rogue", "warlock", "wizard")
WATER = "Create or Destroy Water"
DOOR = "Dimension Door"
EYE = "Arcane Eye"
CREDIT = prior.BASE + "#/adventureData/0/data/1/entries/5/entries/"
RULES = (
    Trigger(CREDIT + "5", "rally", "volunteer", "attempt"),
    Trigger(CREDIT + "5", "rain", "volunteer", "paid"),
    Trigger(CREDIT + "5", "rally", "water", "pass"),
    Trigger(CREDIT + "4", "onsite", "water", "attempt"),
)


def chapter():
    entries = json.loads((ROOT / prior.BASE).read_bytes())["adventureData"][0]["data"][
        1
    ]["entries"]
    require(
        all(digest(entries[k]) == v for k, v in prior.PINS.items())
        and digest(entries[7])
        == "15bda6aefa45b4cdcf7ed65f76e24f0a4431b7b4f276a5612f635e009cfb8867",
        "review changes to the chapter",
    )
    return {str(i): digest(entries[i]) for i in (5, 6, 7)}


def payments(row, arm):
    w = row["witness"]
    require(w["kind"] == arm and arm in ("Ref", "Warlock"), "seat identity")
    members = w["crew"]
    require(
        [m[0] for m in members] == list(MEMBERS)
        and [m[1] for m in members] == ["Cleric", "Rogue", arm, "Wizard"]
        and all(m[2] and m[3] > 0 for m in members),
        "wrong people",
    )
    ref = arm == "Ref"
    stocks = {
        "cleric": [4, 3, 3, 3, 2, 0, 0, 0, 0],
        "wizard": [4, 3, 3, 3, 2, 0, 0, 0, 0],
        "rogue": [],
        "warlock": [] if ref else [0, 0, 0, 0, 2],
    }
    before = w["fireAt"]
    require(
        before == 28806 and w["at"] >= 61200 and w["sales"] == 4190,
        "changed clock or equipment",
    )
    for who, when, zone, pay in w["offers"]:
        require(not ref or who != "warlock" or pay is None, "phantom pact")
    for actor, name, rank, at in w["spells"]:
        require(
            (actor, name, rank)
            in {
                ("cleric", WATER, 3),
                ("wizard", EYE, 4),
                ("wizard", DOOR, 4),
                ("warlock", DOOR, 5),
            }
            and before <= at < 61200
            and len(stocks[actor]) >= rank
            and stocks[actor][rank - 1] > 0,
            "wrong caster or spell slot",
        )
        stocks[actor][rank - 1] -= 1
        before = at
        if name == DOOR:
            require(
                any(
                    who == actor
                    and zone == "cove"
                    and when <= at
                    and pay
                    and rank in pay
                    for who, when, zone, pay in w["offers"]
                ),
                "unavailable transport",
            )
    require(w["stocks"] == stocks, "unpaid spell or inherited slots")
    require(
        [s[3] for s in w["spells"] if s[1] == WATER]
        == [
            e["at"]
            for e in row["flow"]
            if e["act"] == "rain" and e["id"] == "cleric" and e["rank"] == 3
        ],
        "missing payment",
    )
    short = [b for b in w["book"] if b[0] == "short-rest"]
    require(
        len(short) == int(w["rest"] is not None) and w["book"][0][0] == "long-rest",
        "study outside recovery",
    )
    if w["rest"] is not None:
        require(
            row["brief"] is not None and w["rest"] >= w["fireAt"] + row["brief"] + 3600,
            "invalid short rest",
        )


def fire(row, speaker, arm):
    # The historical observer stops all declined days before the mayor.
    # The new wait has its own clock, deaths and audience receipts.
    if row["label"].startswith("declined-"):
        require(
            row["rankEligible"] is False
            and row["state"] == "declined"
            and row["brief"] is not None
            and row.get("handover", {}).get("external") is not None
            and row["arrived"] == [None] * 3,
            "unproven external fire resolution",
        )
    else:
        prior.inspect(row, "tavern")
    payments(row, arm)
    w = row["witness"]
    actions = []
    rescued_by = {t: [] for t in PEOPLE}
    roll = None
    for event in row["flow"]:
        tag = event["act"]
        point = Point(event["at"], event["step"])
        require(point.at >= w["fireAt"], "activity before arrival")
        e = Action(
            event["id"],
            tag,
            point,
            event.get("passed"),
            True if tag == "rain" else None,
        )
        if tag == "rally":
            ((face, floor, bonus),) = w["checks"]
            expected = (
                ("rogue", 10, 4)
                if speaker == "delegate"
                else ("warlock", 1, 9 if arm == "Warlock" else 2)
            )
            require(
                (e.actor, floor, bonus) == expected
                and 1 <= face <= 20
                and event["total"] == max(face, floor) + bonus
                and e.passed is (event["total"] >= 12),
                "changed speaker or total",
            )
            roll = e.passed
        if tag in ("volunteer", "water"):
            require(causes(MEMBERS, RULES, actions, e), "unearned assistance")
        if tag in ("onsite", "volunteer"):
            rescued_by[event["target"]].append(point)
        actions.append(e)
    require(len(w["checks"]) == int(roll is not None), "unused roll")
    report = w["relief"]
    require(
        report["state"] == row["state"] and len(report["lost"]) == row["lost"],
        "different resolution",
    )
    results = {}
    for i, (target, arrival, proof) in enumerate(
        zip(PEOPLE, row["arrived"], w["exits"], strict=True), 1
    ):
        require(
            sum(target in report[k] for k in ("rescued", "lost", "unresolved")) == 1,
            "ambiguous casualty",
        )
        arrived = target in report["rescued"]
        require(
            (arrival is not None) == arrived == (proof is not None), "unwitnessed exit"
        )
        if arrived:
            step, mover, at = proof
            require(
                mover == target
                and at == w["fireAt"] + arrival < report["at"]
                and any(p < Point(at, step) for p in rescued_by[target]),
                "unlinked transfer",
            )
        results[f"rescues/{i}"] = (
            True if arrived else False if target in report["lost"] else None
        )
    if report["state"] == "declined":
        require(
            row["lost"] == 3 and not actions and not row["saved"], "unearned rescue"
        )
    if row["brief"] is not None:
        require(
            w["fireAt"] + row["brief"] >= report["at"]
            and not report["delayed"]
            and not report["unresolved"]
            and row["fireOut"]
            and not row["remaining"],
            "premature meeting",
        )
    if row["vane"] is not None:
        require(
            len(row["installed"]) == 2
            and row["vane"] is all(t is not None for t in row["installed"])
            and all(
                t is None or w["fireAt"] + row["brief"] <= t < 61200
                for t in row["installed"]
            ),
            "missing or late installation",
        )
    else:
        require(any(part == "vane" for part, _ in row["gaps"]), "unexplained gap")
    results["vane"] = row["vane"]
    return results, roll


def aftermath(row, job):
    w, h = row["witness"], row["handover"]
    fire = job["policy"]["fire"]
    start = w["fireAt"]
    heard = h["interviews"]
    if fire["decline"]:
        require(
            h["stance"] == "hostile"
            and h["external"] == start + fire["wait"] == w["relief"]["at"]
            and row["brief"] >= fire["wait"]
            and not heard
            and not row["flow"]
            and row["lost"] == 3
            and row["fireOut"],
            "unsupported village intervention",
        )
        require(
            (w["rest"] is not None) == job["policy"]["rest"]
            and (w["book"][0][1] == ["Invisibility", EYE])
            == (job["world"]["field"]["opening"] == "recon"),
            "borrowed preparation or rest",
        )
    else:
        require(
            h["external"] is None
            and h["stance"] == ("friendly" if row["brief"] is not None else None),
            "gratuitous response",
        )
        if row["brief"] is None:
            require(not heard, "spoke without access")
        else:
            require(
                sorted(i[0] for i in heard) == sorted(w["relief"]["rescued"]),
                "missing or duplicate interview",
            )
            at = w["relief"]["at"]
            for _, a, b in heard:
                require(
                    at <= a and b == a + 6 and b <= start + row["brief"],
                    "invented testimony",
                )
                at = b
    if row["label"] == "closing":
        require(
            all(
                e["at"] >= w["relief"]["at"] for e in row["flow"] if e["act"] == "rain"
            ),
            "rain before safe withdrawal",
        )


def mountain():
    """A change of payer on the same crew is an attribution check, not a class delta."""
    cases = {}
    for r in prior.gate.read(prior.gate.PUBLIC / "scenes.jsonl"):
        if r["policy"] != "observe" or r["plan"] not in ("donor", "low"):
            continue
        recovery_report.check_scene(r)
        arm = cases.setdefault((r["choice"], r["seed"]), {})
        require(r["plan"] not in arm, "duplicate resolution")
        arm[r["plan"]] = r
    require(len(cases) == 30, "missing gatehouse openings")
    counts = Counter()
    for (choice, seed), pair in cases.items():
        a, b = pair["low"], pair["donor"]
        require(
            a["prefix"] == b["prefix"] and a["entry"] == b["entry"],
            "not the same starting point",
        )
        for x in (a, b):
            plan = x["plan"]
            for receipt in x["arrivals"].values():
                if receipt["cause"] not in ("ransom", "outside"):
                    continue
                response = Action("guards", "release", Point(receipt["deliveredAt"], 0))
                payment = Action(
                    receipt["paidBy"] or "outsider",
                    "ransom",
                    Point(receipt["at"], 0),
                    paid=bool(receipt["charge"]),
                )
                rules = (Trigger("1E/project/recovery", "ransom", "release", "paid"),)
                linked = bool(causes(MEMBERS, rules, [payment], response))
                require(
                    linked == receipt["earned"] == (plan == "low"),
                    "outside payment credited",
                )
                counts[plan + "Releases"] += 1
            credit = x["credit"]
            entry = credit["entry"] if credit["halfUnits"][1] else False
            exit_ok = credit["withdrawal"] if not x["dead"] else False
            day = value.reading(
                "1E", 3, seed, choice, {"entrance": entry, "retreat": exit_ok}
            )
            require(
                [day.low * 2, day.high * 2] == credit["halfUnits"],
                "gatehouse credit drift",
            )
            counts[plan + "Withdrawal"] += int(exit_ok is True)
        counts["sameRescued"] += int(set(a["arrivals"]) == set(b["arrivals"]))
    return {"pairs": len(cases), "rankEligible": False, **counts}


def route(row, job, tag):
    """Possession, opportunity, study, sensing, sharing and payment are separate."""
    field = job["world"]["field"]
    plan = job["policy"]
    w = row["witness"]
    rests = w["book"]
    require(
        (w["rest"] is not None) == plan["rest"]
        and plan.get("lead", "rogue") == "rogue",
        "changed plan",
    )
    morning = {
        "locks": [DOOR, "Knock"],
        "standard": None,
        "recon": ["Invisibility", EYE],
    }
    require(rests[0][1] == morning[field["opening"]], "wrong morning exchange")
    prepared = {DOOR, "Invisibility"}
    for period, swap in rests:
        if not swap:
            continue
        dropped, selected = swap
        require(
            dropped in prepared
            and selected not in prepared
            and (period == "long-rest" or field["book"] == "carried"),
            "impossible exchange",
        )
        prepared.remove(dropped)
        prepared.add(selected)
    for actor, name, _, _ in w["spells"]:
        require(actor != "wizard" or name in prepared, "spell not prepared")
    picture = [s[3] for s in w["spells"] if s[1] == EYE]
    relay = row.get("relay")
    if relay:
        require(
            tag == "grid"
            and not job["world"]["survey"]
            and job["world"]["corridor"] == "screened"
            and job["world"].get("landing", "clear") == "clear"
            and len(picture) == 1
            and relay["steps"] == 33
            and relay["offset"] == [-215, -380, 0]
            and (relay["speaker"], relay["recipient"]) == ("wizard", "warlock")
            and picture[0] < relay["pictureAt"] <= relay["at"] - 6,
            "direction leaked or stale",
        )
    if not job["world"]["survey"]:
        for actor, when, _, pay in w["offers"]:
            if pay:
                if actor == "wizard":
                    require(
                        len(picture) == 1 and picture[0] < when,
                        "no witnessed observation",
                    )
                else:
                    require(
                        relay and relay["recipient"] == actor and relay["at"] < when,
                        "secondhand sight without report",
                    )
    if tag in ("view", "grid"):
        require(
            "relay" in row
            and bool(relay) == (tag == "grid" and row["label"].endswith("-clear")),
            "missing report control",
        )
    if row["vane"]:
        require(
            len([s for s in w["spells"] if s[1] == DOOR]) == 2, "unproved return trip"
        )
