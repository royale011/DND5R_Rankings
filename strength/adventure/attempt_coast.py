"""Observe the real end of combat, finish any outward delivery, then settle 2D."""

from fractions import Fraction as F

from . import contest_report
from . import grid_policy as grid
from . import split_audit as scene
from . import split_boundary as shore
from .attempt_score import Checkpoint, Goal, Member, decide
from .field_profiles import require

NAMES = ("wizard", "cleric", "warlock", "rogue")
STILL = "nobody standing, remaining occupants stable or dead"
DEAD = "all four dead"


def medical(r):
    """Read assistance in its original order. The older health-only verifier
    sees deaths through the end of the fight before it reads post-combat aid.
    Check the original events against the chronological examination receipts."""
    b = r["battle"]
    observed = r["stopEvidence"]["examined"]
    ledger = b["aid"]
    checks = [e for e in ledger if e[1] == "medicine"]
    require(len(checks) == len(observed), "unmatched first aid")
    if not checks:
        return {}, 0
    c = b["combat"]
    require(c and c["victory"], "post-combat help without a victory")
    first = r["stopEvidence"]["boundaries"][0]
    require(first["reason"] == "all defenders defeated", "different first-aid phase")
    prior = {e[0]: e for e in first["people"]}
    positions = {e[0]: e[6] for e in c["final"]}
    cursor = first["index"]
    when = first["at"]
    tape = c["tape"]
    actions = set()
    assists = []
    later = 0
    for check, w in zip(checks, observed, strict=True):
        t, _, helper, target, die, mod, success, token = check
        order = w["index"]
        require(
            when <= t
            and (t - first["at"]) % 6 == 0
            and cursor <= order <= len(tape)
            and w["at"] == t
            and w["action"] == token
            and (t, helper) not in actions
            and token not in actions
            and w["prior"] == [0, False, False]
            and w["helperHP"] > 0
            and w["actor"] == helper != target == w["patient"]
            and w["mod"] == mod
            and type(die) is int
            and 1 <= die <= 20
            and success is (die + mod >= 10),
            "invalid rescue chronology",
        )
        require(
            not prior[target][2]
            and not prior[target][1]
            and not prior[target][3]
            and not any(
                a[2] == "death" and a[3] == target and (a[5] or a[6] >= 3 or a[8])
                for a in tape[first["index"] : order]
            )
            and not any(x[3] == target and x[6] for x in assists),
            "not a living unstable patient",
        )
        grid.consistent(
            scene.raid.distance(positions[helper], positions[target], r["mode"])
            == w["feet"]
            <= 5,
            "remote first aid",
        )
        if any(x[0] == target and x[3] for x in c["final"]):
            require(
                not success
                and any(
                    a[2] == "death" and a[3] == target and a[8] for a in tape[order:]
                ),
                "death did not follow treatment",
            )
            later += 1
        actions.update([token, (t, helper)])
        assists.append(check)
        cursor = order
        when = t
    return {e["action"]: e for e in observed}, later


def condition(row):
    b = row["battle"]
    x = row["stopEvidence"]
    require(
        x["at"] == row["worldAt"] and not x["faults"] and type(x["pending"]) is bool,
        "missing stop evidence",
    )
    require(
        [p[0] for p in x["people"]] == list(NAMES)
        and [p[0] for p in row["slots"]] == list(NAMES)
        and all(
            z[:3] == [p[0], p[2], p[3]] and z[6] == p[6]
            for z, p in zip(x["people"], row["slots"], strict=True)
        ),
        "roster mismatch",
    )
    ending = b["ending"]
    cause = ending["reason"] if ending else "no-battle"
    seen = x["boundaries"]
    fight = b["combat"]
    pending = None
    if seen:
        f = seen[-1]
        require(
            ending == {"reason": f["reason"], "at": f["at"]}
            and f["at"] <= x["at"]
            and len(f["people"]) == 4
            and {p[0] for p in f["people"]} == set(NAMES)
            and type(f["responding"]) is bool,
            "wrong checkpoint",
        )
        pending = {e[0]: e for e in f["people"]}
        require(
            f["travelling"]
            == [
                e["id"]
                for e in row["rally"]["trips"]
                if e["departure"] <= f["at"] < e["due"]
            ]
            and (
                (
                    cause == "all defenders defeated"
                    and 0 < f["index"] <= len(fight["tape"])
                    and all(t[2] == "death" for t in fight["tape"][f["index"] :])
                )
                or f["index"] == (len(fight["tape"]) if fight else None)
            ),
            "missing in-flight delivery",
        )
    else:
        require(not ending and not fight, "no time of loss")
    contested = cause in (STILL, DEAD)
    if contested:
        require(
            fight
            and not fight["victory"]
            and b["status"] == ("lost" if cause == DEAD else "pending")
            and any(v[1] > 0 for v in f["enemies"])
            and dict(f["enemies"])
            == {n: h for n, h, *_ in fight["final"] if n in scene.raid.MONSTERS},
            "no hostile control",
        )
        require(
            all(pending[p[0]][1:6] == p[1:6] for p in x["people"]),
            "state changed after loss",
        )
        require(
            all(
                (p[2] or p[3]) if p[6] not in shore.SHELTER else True
                for p in f["people"]
            ),
            "unresolved local save",
        )
        require(
            all(z[8] == (z[1] > 0 and not z[2]) for z in f["people"]),
            "unverified ability",
        )
        require(
            (cause == DEAD) == all(z[2] for z in f["people"]), "incorrect death status"
        )
    gap = None
    if row["gap"] and not (cause == STILL and row["gap"] == ["B13: " + STILL]):
        gap = "incomplete"
    if cause == "round limit":
        gap = "round-limit"
    if x["remaining"]:
        gap = "delivery-in-progress"
    if x["pending"]:
        gap = "check-in-due"
    people = []
    for name, hp, dead, stable, bad, good, place, con in x["people"]:
        require(
            type(bad) is int and type(good) is int and min(bad, good) >= 0,
            "unknown death saves",
        )
        outside = place in shore.SHELTER
        available = pending[name][8] if contested else (False if not hp else None)
        if hp and (outside or (fight and fight["victory"])):
            available = True
        at_rest = not dead and bool(hp or stable) and outside
        people.append(Member(name, place, hp, dead, stable, available, at_rest))
    # This branch gives no independent intervention to bystanders. An
    # unresolved trip or a committed response must be resolved first.
    stamp = f["at"] if contested and not f["travelling"] else x["at"]
    return Checkpoint(
        stamp,
        NAMES,
        tuple(people),
        contested,
        False,
        bool(x["remaining"]),
        bool(x["pending"] or (seen and f["responding"] and contested)),
        bool(fight and fight["victory"] and any(p.stable for p in people)),
        gap,
    )


def settle(row):
    checkpoint = condition(row)
    old = scene.measure(row)
    actual = row["vane"]
    rescued = F(len(row["victims"]), 3)
    result = decide(
        "2D",
        {
            "rescues": Goal(rescued, rescued, False),
            "vane": (
                Goal(0, 1, True)
                if actual is None
                else Goal(int(actual), int(actual), False)
            ),
        },
        checkpoint,
    )
    require(
        result.extended == (old["day"]["low"], old["day"]["high"]),
        "different task fractions",
    )
    pirate = old["pirates"]
    # Removing the threat is its own objective. A kill survives any change
    # of personnel; no return points are inferred from it.
    threat = Goal(
        F(pirate["low"], 100), F(pirate["high"], 100), pirate["score"] is None
    )
    independent = tuple(x * 100 for x in threat.at(result.state))
    return result, independent, checkpoint


def inspect(mode, k, pair):
    row, proof = pair
    receipts, later = medical(row)
    # Keep the jump checks for both the longer and original windows.
    scene.inspect(
        mode,
        k,
        (row, proof),
        horizon=30 if row["stopEvidence"].get("extended") else 12,
        examinations=receipts,
    )
    return later


def classify(row):
    return contest_report.outcome(row)
