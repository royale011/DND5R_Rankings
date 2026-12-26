"""Count the separate observed endpoints; never impute unresolved battles."""

from hashlib import sha256
from itertools import product
from pathlib import Path

from strength.adventure.field_profiles import require

from .routine_runner import load


def verify_gift(r):
    """A closed gift and an open branch must never share a zero or a payment."""
    q = r["supply"]
    if r["received"] is None:
        require(
            all(v is None for v in q.values()) and r["delivered"] is None,
            "open outcome counted as a resolved gift",
        )
        return
    receipt = q["receipt"]
    require(
        receipt["at"] == r["received"]
        and receipt["actor"] in {"wizard", "cleric", "warlock", "rogue"}
        and receipt["witness"]
        and q["points"] == 32.5
        and q["pressure"] == 0,
        "wrong grant or deadline",
    )
    o = q["onward"]
    require(
        o["receiptEvent"] == receipt["witness"]
        and o["tarakAt"] == r["delivered"]
        and o["elapsed"] == o["through"] - receipt["at"] >= 0
        and all(
            type(o[k]) is int and o[k] >= 0
            for k in ("walks", "hpLost", "hitDiceSpent", "payments", "slotsSpent")
        ),
        "unverified return",
    )
    if r["delivered"] is not None:
        require(
            o["through"] == r["delivered"]
            and o["deliveredBy"] in {"wizard", "cleric", "warlock", "rogue"}
            and q["verified"] == {"gift": 1, "midnight": 0.675},
            "inconsistent closed achievements",
        )
    else:
        require(o["deliveredBy"] is None, "no handoff to Tarak yet")


def award_rows(work):
    rows = load(work / "seagrow.json.gz")["results"]
    for r in rows:
        verify_gift(r)
        q = r["supply"]
        receipt, trip = q["receipt"] or {}, q["onward"] or {}
        yield {
            **{k: r[k] for k in ("pursuit", "geometry", "policy", "armor", "seed", "part", "key")},
            "receivedAt": r["received"],
            "recipient": receipt.get("actor"),
            "proof": receipt.get("witness"),
            "points": q["points"],
            "midnightPoints": q["pressure"],
            **{
                k: trip.get(k)
                for k in (
                    "tarakAt",
                    "deliveredBy",
                    "elapsed",
                    "walks",
                    "hpLost",
                    "hitDiceSpent",
                    "slotsSpent",
                    "payments",
                )
            },
        }


def summarize(work):
    now = load(work / "seagrow.json.gz")
    before = load(work / "prior-cave.json.gz")

    def tag(r):
        return (r["geometry"], r["armor"], r["policy"], r["seed"], r["key"])

    previous = {tag(r): r for r in before["results"]}
    groups = {(r["pursuit"], *tag(r)): r for r in now["results"]}
    require(
        all(not x["rankEligible"] for x in (before, now)) and len(groups) == 4096 and len(previous) == 2048,
        "wrong comparison size",
    )
    require(
        now["script"] == sha256(Path(__file__).with_name("seagrow_trial.mjs").read_bytes()).hexdigest(),
        "changed flight conditions",
    )
    for addr, r in groups.items():
        verify_gift(r)
        orig = previous[tag(r)]
        require(
            r["missiles"] <= 3 - int(r["armor"]) and (r["key"] == "regular" or not r["missiles"]),
            "invalid shot",
        )
        if r["pursuit"] == "hold":
            # Only post-combat behavior changes. Check end-of-combat facts,
            # surviving fatalities and all actually verified former deliveries.
            require(
                all(orig[k] == r[k] for k in ("missiles", "damage", "ray", "opened", "verified", "rounds"))
                and [x["dead"] for x in r["hp"]] == [x["dead"] for x in orig["hp"]],
                "changed historical fight",
            )
            if orig["route"]:
                require(orig["delivered"] == r["delivered"], "lost established return")
        if r["recovery"]:
            require(r["verified"] and not r["active"] and r["opened"] is not None, "premature recovery")
        seen = set()
        for y in r["recovery"]:
            require(
                y["id"] not in seen and y["hp"] == 1 and y["prone"] and 1 <= y["hours"] <= 4,
                "illegal recovery",
            )
            seen.add(y["id"])
        require(
            (r["received"] is None or r["received"] == 18 * 3600)
            and (r["delivered"] is not None) == r["deliveredBySurvivors"],
            "different gift clock or invalid row",
        )
        if r["route"]:
            require(r["deliveredBySurvivors"] and not any(x["dead"] for x in r["hp"]), "lost party")
        if r["deliveredBySurvivors"]:
            require(
                r["verified"]
                and not r["active"]
                and r["received"] is not None
                and r["delivered"] >= r["received"]
                and all(a["dead"] or a["hp"] > 0 for a in r["hp"])
                and any(a["hp"] > 0 for a in r["hp"]),
                "unpaid delivery",
            )
    result = []
    for pursuit, geometry, armor, policy, part, k in product(
        ("whole", "hold", "active"),
        ("near", "deep"),
        (True, False),
        ("rush", "sweep"),
        (0, 1, 2),
        ("regular", "translation"),
    ):
        rows = [
            r
            for r in (previous.values() if pursuit == "whole" else groups.values())
            if (pursuit == "whole" or r["pursuit"] == pursuit)
            and r["geometry"] == geometry
            and r["armor"] == armor
            and r["policy"] == policy
            and (not part or r["part"] == part)
            and r["key"] == k
        ]
        require(len(rows) == (64 if part else 128), "missing pair")
        result.append(
            dict(
                pursuit=pursuit,
                geometry=geometry,
                armor=armor,
                policy=policy,
                batch=part,
                prep=k,
                pairs=len(rows),
                missiles=sum(r["missiles"] for r in rows),
                opened=sum(r["opened"] is not None for r in rows),
                combatUnresolved=sum(not r["verified"] for r in rows),
                allDown=sum(r["verified"] and all(x["hp"] == 0 for x in r["hp"]) for r in rows),
                fatalities=sum(x["dead"] for r in rows for x in r["hp"]),
                wizardDeaths=sum(r["hp"][0]["dead"] for r in rows),
                zeroDeaths=sum(not any(x["dead"] for x in r["hp"]) for r in rows),
                recovered=sum(len(r.get("recovery", [])) for r in rows),
                beforeMidnight=sum(r["received"] is not None and r["received"] < 12 * 3600 for r in rows),
                openedAndDown=sum(
                    r["opened"] is not None and r["verified"] and all(x["hp"] == 0 for x in r["hp"])
                    for r in rows
                ),
                deliveredAfterWaiting=sum(
                    r["delivered"] is not None and bool(r.get("recovery")) for r in rows
                ),
                scoredReceipts=(
                    sum(r["supply"]["points"] == 32.5 for r in rows) if pursuit != "whole" else ""
                ),
                openReceipts=sum(r["supply"]["points"] is None for r in rows) if pursuit != "whole" else "",
                received=sum(r["received"] is not None for r in rows),
                delivered=sum(r["delivered"] is not None for r in rows),
                allFourReturned=sum(r["route"] for r in rows),
                survivorDelivery=(
                    sum(r.get("deliveredBySurvivors", False) for r in rows) if pursuit != "whole" else ""
                ),
            )
        )
    return result
