"""Predeclared native party trials. No inferred mixture across distinct conditions."""

from pathlib import Path

from . import day_evidence, route_trials, steading_reassessment

HERE = Path(__file__).resolve().parent
BATCHES = (946721, 978461)
SIZES = {"1E": 64, "3A": 4, "3D": 32, "4B": 32}
ADDRESSES = {
    "1E": "a57541f6a8f69f1f070b725126c25a16cff96b30a99662687e7fcfc9efba6773",
    "3A": "0dbc624b12620f40228569d630972971d7447f763f0d301d8202032de13ca789",
    **{day: row[1] for day, row in day_evidence.DAYS.items()},
}
PROGRAMS = {
    "1E": HERE / "mission_mountain.mjs",
    "3A": steading_reassessment.WORKER,
    "3D": day_evidence.WORKER,
    "4B": day_evidence.WORKER,
}
WEIGHTS = {
    "1E": {"entrance": 50, "withdrawal": 50},
    "3A": {"force1": 45, "force2": 45, "locator": 10},
    "3D": {"opener": "55/2", "extraction": "55/2", "origin": "45/2", "seal": "45/2"},
    "4B": {"trade": 25, "hostage": 25, "truce": 50},
}


def mountain():
    return {
        label: {"variant": variant, "pace": pace, "returnFixture": body}
        for label, variant, pace, body in (
            ("card", "card", "fast", "expedition"),
            ("ordinary", "card", "ordinary", "expedition"),
            ("early", "early", "fast", "expedition"),
            ("book", "book", "fast", "expedition"),
            ("heavy", "card", "fast", "heavy"),
            ("light", "card", "fast", "light"),
        )
    }


def breach():
    # The fourth traveller deliberately stays behind in the negative control.
    return {
        p: {"policy": p, "world": {}}
        for p in ("protected-trip", "without-fourth", "without-fold", "without-screen")
    } | {
        "no-hearing": {"policy": "protected-trip", "world": {"deaf": ["Wizard", "Fighter", "Bard", "Rogue"]}},
        "lasting-threat": {"policy": "protected-trip", "world": {"persistentThreat": True}},
    }


def parley():
    base = {
        "night": "alarm",
        "office": "delegate",
        "release": "renege",
        "border": "outside",
        "brief": "lock",
        "attitude": "hostile",
        "tradeTruce": "keep",
        "hostageTruce": "keep",
    }

    def visit(visitor=None, bonds=True, **conditions):
        return {"visitor": visitor, "bringBonds": bonds, "horizon": "end", "world": base | conditions}

    return {
        "reneged": visit(),
        "honored": visit(release="honor"),
        "lock-wizard": visit("Wizard"),
        "exchange-wizard": visit("Wizard", brief="exchange"),
        "tools": visit("Rogue"),
        "withdrawn": visit("Rogue", hostageTruce="withdraw"),
        "revoked": visit("Rogue", office="revoked"),
        "incursion": visit("Rogue", border="incursion"),
        "both-bonds": visit(release="honor", attitude="indifferent"),
        **{
            "no-bonds-" + a: visit(bonds=False, release="honor", attitude=a)
            for a in ("friendly", "indifferent", "hostile")
        },
    }


def conditions(day):
    if day == "1E":
        return mountain()
    if day == "3A":
        return {w["variant"] + "-" + w["access"]: w for w in route_trials.crossed_worlds(day)}
    if day == "3D":
        return breach()
    if day == "4B":
        return parley()
    raise ValueError("unknown native mission")


def request(day, label, seed):
    c = conditions(day)[label]
    if day in ("1E", "3A"):
        return dict(**c, seed=seed)
    return {**c, "id": label, "world": dict(**c["world"], seed=seed)}


def design(day):
    return [
        (label, seed)
        for first in BATCHES
        for seed in range(first, first + SIZES[day])
        for label in conditions(day)
    ]
