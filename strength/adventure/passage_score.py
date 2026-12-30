"""4D: award access once. Only the actual history owns later consequences."""

import json
from dataclasses import dataclass
from fractions import Fraction

from . import exit_audit as audit
from . import passage_trials as trials
from .field_profiles import require
from .live_pilot import HERE
from .validation import digest

TARGETS = json.loads((HERE / "passage_targets.json").read_bytes())
PARTS = {k: Fraction(n, d) for k, (n, d, _) in TARGETS["4D"].items()}
DOOR = PARTS["retreat"]
require(
    sum(PARTS.values()) == 100
    and set(PARTS) == {"workshop", "retreat", "mage"}
    and [
        (day, k)
        for day, parts in TARGETS.items()
        for k, (_, _, mode) in parts.items()
        if mode == "replay"
    ]
    == [("4D", "retreat")],
    "unreviewed capability grant",
)


@dataclass(frozen=True)
class Award:
    # There is intentionally no operation that edits the simulation or
    # replaces a player's inventory, identity, location or end of day.
    actual: Fraction
    verified: Fraction
    source: str
    history: str
    proof: str | None


def inspect(q, b):
    r = b["observation"]
    require(
        q["day"] == "4D"
        and q["mode"] == "straight"
        and not r["gap"]
        and r["stop"] in ("withdrawn", "observation-limit"),
        "not a complete workshop observation",
    )
    audit.field.check(q, r)
    people = r["objective"]
    w = r["withdrawal"]
    require(
        len(people["rooms"]) == len(people["team"]) == 4
        and all(
            type(x) is bool for x in (people["mageFree"], people["disabled"], w["all"])
        ),
        "ambiguous objective",
    )
    # Recompute who crossed and at which instant. A passenger and a carrier
    # can share an arrival, but no member can count twice.
    crossings = []
    for e in r["events"]:
        if e["type"] != "aid-route":
            continue
        require(
            e["at"] == 6 * e["round"] and 0 <= e["at"] <= r["now"],
            "wrong movement clock",
        )
        if e["room"].startswith("passage-") and e["reached"] and e["at"] < 30:
            crossings.append((e["id"], e["at"], e["room"]))
            if e.get("target"):
                crossings.append((e["target"], e["at"], e["room"]))
    require(
        crossings == [(v["id"], v["at"], v["from"]) for v in w["arrivals"]]
        and len({x[0] for x in crossings}) == len(crossings)
        and (not q["blocked"] or all(x[2] != "passage-13" for x in crossings)),
        "unverified crossing",
    )
    commands = {a[2]: a for a in r["orders"] if a[3] == "dispel-pillar"}
    counter = {x[0] for x in r["reactions"] if x[1:3] == ["Dispel Magic", "countered"]}
    rolled = {x["actionId"]: x for x in r["checks"]}
    require(
        len(rolled) == len(r["checks"])
        and not counter.intersection(rolled)
        and set(rolled) | counter == set(commands),
        "unresolved cast",
    )
    for uid, x in rolled.items():
        a = commands[uid]
        require(
            x["actor"] == a[1]
            and x["at"] == 6 * a[0]
            and a[4:] == [x["target"], x["rank"]]
            and x["dc"] == 19
            and 1 <= x["face"] <= 20
            and x["total"] == x["face"] + x["modifier"]
            and x["success"] == (x["total"] >= 19),
            "changed check",
        )
    first = min((x["at"] for x in rolled.values() if x["success"]), default=None)
    require(
        first == w["workshopDisabledAt"]
        and people["disabled"] == (first is not None and first < 30),
        "unearned suppression",
    )
    require(
        people["mageFree"] == (r["freedom"]["freedom"] == "free")
        and (people["mageFree"] or people["disabled"]),
        "body outcome not established",
    )
    return {
        "workshop": people["disabled"],
        "retreat": w["all"],
        "mage": not people["mageFree"],
    }


def same_state(name, main, other):
    p = trials.anchor(name, main)
    require(
        p
        and p["rank"]
        and not p["carry"]
        and p["mask"] == "111"
        and audit.signature(p.get("pre"))
        and audit.signature(p["post"]["checksum"])
        and p["post"]["dash"] is False,
        "no resolved action",
    )
    a = main["observation"]
    b = other["observation"]
    n = p["n"]
    matches = [
        x
        for x in other["points"]
        if x["n"] == n and x["id"] == p["id"] and x["t"] == p["t"]
    ]
    require(
        len(matches) == 1
        and all(
            matches[0].get(k) == p[k] for k in ("mask", "pre", "post", "rank", "carry")
        ),
        "different fork",
    )
    require(
        a["begin"] == b["begin"]
        and a["orders"][: n + 1] == b["orders"][: n + 1]
        and a["orders"][n][:2] == [p["t"], p["id"]]
        and a["orders"][n][3] == "dispel-pillar"
        and a["orders"][n][5] == p["rank"],
        "different commitment",
    )
    ids = {x[2] for x in a["orders"][: n + 1]}
    for k in ("paid", "reactions", "checks"):

        def prefix(r, k=k):
            return [
                x for x in r[k] if (x["actionId"] if k == "checks" else x[0]) in ids
            ]

        require(prefix(a) == prefix(b), "different resolution")
    uid = a["orders"][n][2]
    ok = any(x["actionId"] == uid and x["success"] for x in a["checks"])
    require(
        ok == p["post"]["stopped"] == a["objective"]["disabled"]
        and (not ok or a["withdrawal"]["workshopDisabledAt"] == 6 * p["t"]),
        "wrong success point",
    )
    return p


def verify_order(name, p, alternative, immediate):
    r = alternative["observation"]
    start = p["n"] + 1
    rest = []
    for row in r["orders"][start:]:
        if row[:2] != [p["t"], p["id"]]:
            break
        rest.append(row[3])
    require(
        not set(rest).intersection(
            (
                "withdraw-dash",
                "withdraw-disengage",
                "dispel-pillar",
                "help-main",
                "help-mass",
                "aid-check",
                "aid-lift",
            )
        )
        and ("withdraw-walk" in rest) == (immediate and p["post"]["move"]),
        "reused action or wrong continuation",
    )
    # Different actions in 11c can follow a different *local* situation.
    # The outside actor never learns from a silent pillar in 13.
    require(
        not any(
            a[3] == "dagger-body"
            and (a[1] != "rogue" or a[0] >= (2 if name == "early" else 3))
            for a in r["orders"]
        ),
        "changed distant protocol",
    )
    require(
        not p["post"]["stopped"]
        or not any(a[3] == "dispel-pillar" for a in r["orders"][start:]),
        "continued after local signal",
    )


def wait(name, main, branches):
    """One additional fixed tactic: wait to move, stop further local spending.
    It exists in the sealed original set only where 11c has the same cutoff.
    """
    p = trials.anchor(name, main)
    if name == "early" or not p or not p["post"]["stopped"]:
        return None
    if p["t"] <= 2:
        return branches["conserve"]
    if p["t"] == 3:
        alt = branches["hold"]
        if any(x.get("post") == p["post"] for x in alt["points"]):
            return alt
    return None


def compatible(actual, facts):
    # Nothing on the witness's route can supply a missing *other* goal.
    return facts["retreat"] and all(
        not actual[k] or facts[k] for k in ("workshop", "mage")
    )


def evaluate(q, name, branches, probe):
    """Evaluate a validated group. No higher-level caller may pass a ready-made success flag."""
    original = branches[name]
    earned = inspect(q, original)
    total = sum((v for k, v in PARTS.items() if earned[k]), Fraction())
    history = digest(original["observation"])

    def award(source, proof=None):
        return Award(
            total,
            total + (DOOR if proof else 0),
            source,
            history,
            digest(proof["observation"]) if proof else None,
        )

    p = trials.anchor(name, original)
    require(bool(p) == (probe is not None), "missing or extra replay")
    if p:
        same_state(name, original, probe)
        verify_order(name, p, probe, True)
        options = [
            (
                "immediate" if p["post"]["stopped"] else "last-attempt",
                probe,
                inspect(q, probe),
            )
        ]
        later = wait(name, original, branches)
        if later:
            same_state(name, original, later)
            verify_order(name, p, later, False)
            options.append(("next-turn", later, inspect(q, later)))
    if earned["retreat"]:
        return award("actual")
    if p:
        for label, branch, results in options:
            if compatible(earned, results):
                return award(label, branch)
    return award("unproved")
