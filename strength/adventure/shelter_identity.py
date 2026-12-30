"""Only a name. Track the scout's own injury, no inherited portrait or prior attack."""

from . import shelter_trials as group
from .cove_eye_edition import install


def schedule():
    for w in group.SUBJECTS:
        yield w, "now", "linked", "observe"
    for w in group.SUBJECTS[:2]:
        yield w, "now", "linked", "defend"
        yield w, "now", "linked", "retreat"


def sample(who, gate, method, opt, n=group.prior.field.N):
    return [
        {**v, "history": "rumor", "memory": "name", "response": opt}
        for v in group.sample(who, gate, method, "west", n)
    ]


def driver():
    f = group.driver()
    install(
        f,
        "driver.mjs",
        [
            (
                "    // One disabled pillar is sufficient.",
                """    // One observer, one apparent aggressor at the slab, no other
    // incoming damage source here. Never infer identity from hostility.
    const attacked=decision==='body'&&here.body==='awake'&&m(id).actor.hp<m(id).actor.p.hp;
    if(attacked && q.response==='retreat')decision='exit';
    // One disabled pillar is sufficient.""",
            ),
            (
                "const struck=!!identification&&spend(find('dagger-body'));",
                "const struck=(!!identification||attacked&&q.response==='defend')&&spend(find('dagger-body'));",
            ),
            (
                "if(!identification && here.body!=='destroyed')spend",
                "if(!struck && !identification && here.body!=='destroyed')spend",
            ),
        ],
    )
    return f


def audit(known, b):
    from . import pursuit_audit as prior
    from .field_profiles import require

    q = b["q"]
    require(
        q["memory"] == "name"
        and b["prefix"] == {**known["prefix"], "known": []}
        and b["before"] == known["before"]
        and b["begin"] == known["begin"]
        and b["epoch"] == known["epoch"]
        and not b["reports"]
        and not b["contact"],
        "portrait leaked",
    )
    require(
        all(s[4] is None for s in b["sightings"])
        and all(
            not v["evidence"]["brief"] and v["evidence"]["clue"] == "none"
            for v in b["windows"]
        ),
        "unearned identification",
    )
    prior.expenses(b)
    injury = min(
        (
            e["at"]
            for e in b["effects"]
            if e["type"] == "mage-spell"
            and e["room"] == "11c"
            and e["target"] == "rogue"
            and any(
                t["amount"] > 0 and t["id"] == "rogue"
                for t in e["effect"].get("targets", [])
            )
        ),
        default=None,
    )
    if b["sightings"]:
        prior.clock(b)
    else:
        # An attack on the first turn can send the rogue straight out.
        # No separate recognition attempt, no fabricated evidence.
        from .passage_audit import ORDER, slot

        require(
            injury == 0
            and q["response"] == "retreat"
            and tuple(q["initiative"]) == ORDER
            and any(
                o[0] == 0 and o[1] == "rogue" and o[3] == "withdraw-disengage"
                for o in b["orders"]
            ),
            "missing initial exposure",
        )
        origins = prior.origins(b["orders"], b["effects"])
        require(
            b["watch"] == {k: t + b["epoch"] for k, t in origins.items()}
            and b["withdrawal"]["deadline"] == origins["deadline"] == 30
            and b["withdrawal"]["workshopDisabledAt"] == 0
            and b["goal"]["disabled"]
            and any(r["success"] and r["at"] == 0 for r in b["checks"])
            and b["goal"]["at"] == min(b["at"], 30),
            "wrong first turn",
        )
        for i, e in enumerate(
            e for e in b["effects"] if e["type"] == "initiative-dice"
        ):
            t, j = divmod(i, 6)
            require(
                e["id"] == ORDER[j]
                and e["at"] == t * 6
                and e["slot"] == slot(q["seed"], t, ORDER[j]),
                "wrong window",
            )
    for e in b["effects"]:
        if e["type"] == "vessel-test":
            require(
                q["response"] == "defend"
                and injury is not None
                and injury <= e["at"]
                and not e["asleep"]
                and any(
                    v[:4] == [e["round"], "rogue", "11c", "awake"]
                    for v in b["sightings"]
                ),
                "attacked by name",
            )
        if e["type"] == "panel" and e["round"] < 3:
            require(
                q["response"] == "retreat" and injury is not None and injury <= e["at"],
                "premature warning",
            )
    escape = b["finishState"]["escaped"]
    if escape:
        warning = escape["warning"]
        require(
            escape["side"] == "north"
            and escape["party"] == list(prior.IDS)
            and warning["room"] == "11a"
            and warning["speaker"] == "rogue"
            and warning["at"] < escape["when"]
            and all(v == "border-north" for v in b["sites"].values())
            and any(
                e["type"] == "panel" and e["observedNorth"] and e["closing"]
                for e in b["effects"]
            )
            and not any(e["type"] == "north" for e in b["effects"])
            and [
                escape["action"],
                "wizard",
                escape["when"] - b["epoch"],
                9,
                "Etherealness",
            ]
            in b["paid"],
            "unguarded plane shift",
        )


def geometry(b):
    from . import grid_policy as grid
    from . import outpost_trials as outer

    q = b["q"]
    grid.consistent(
        q["route11"] == outer.route(q["grid"])
        and q["deploy"] == 110
        and q["tail"] == 20,
        "different floor",
    )
    seen = [e for e in b["effects"] if e["type"] == "threshold"]
    grid.consistent(
        [e["id"] for e in seen] == ["wizard", "cleric", "warlock"]
        and all(e["used"] == 10 and e["at"] == 0 for e in seen),
        "unpaid doorway",
    )
    for e in b["effects"]:
        if e["type"] == "aid-route":
            grid.consistent(
                e["feet"]
                == {
                    "11c": 10,
                    "passage-11c": q["route11"][1],
                    "13": 20,
                    "passage-13": 20,
                }[e["room"]]
                and e["spent"]
                == min(e["feet"] - e["old"], e["available"] // 5 * 5)
                > 0,
                "wrong step",
            )
        if e["type"] == "north":
            p = e["pace"]
            grid.consistent(
                p["spent"] <= p["allowance"] <= 30
                and (not e["rank"] or (p["feet"] <= 30 and p["sees"])),
                "overreach",
            )
        if e["type"] == "pursuit":
            grid.consistent(
                e["used"] + e["approach"] <= 30
                and (not e.get("strike") or e["reach"] <= 10),
                "chase too far",
            )
        if e["type"] == "border-flight":
            grid.consistent(
                max(e["feet"]) <= 10 and len(e["feet"]) == 4, "distant ally"
            )
