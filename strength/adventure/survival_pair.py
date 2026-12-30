"""Separate actual survival, confirmed exit, the rescue order and replacing a party member."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F

from . import recovery_report as gate
from . import split_audit as cove
from . import split_boundary as shore
from . import survival_score as scoring
from .field_profiles import require

NAMES = gate.CREW


@dataclass(frozen=True)
class Outcome:
    codes: str
    outside: tuple
    patient: tuple
    healed: int
    assists: int
    spent: int
    witnessed: tuple
    task: tuple
    role: str

    def report(self, subject):
        stats = scoring.facts(NAMES, self.codes, self.outside, subject)
        stats["task"] = self.task
        return stats

    def living(self):
        return scoring.bounds(
            sum(c in "AH" for c in self.codes), sum(c in "US?" for c in self.codes), 4
        )

    def endpoints(self):
        return [
            self.role,
            self.codes,
            "".join(
                "Y" if x is True else "N" if x is False else "?" for x in self.outside
            ),
            *self.task,
            *self.living(),
            self.healed,
            self.assists,
            self.spent,
            len(self.patient),
            sum(self.outside[NAMES.index(p)] is True for p in self.patient),
        ]


def mountain(r, arm):
    gate.check_scene(r)
    require(
        r["plan"] == "stand"
        and r["at"] == r["start"]
        and r["reason"] == r["first"]
        and not r["resumed"]
        and not r["after"],
        "different continuation",
    )
    role = r["role"]
    require(
        arm in ("reference", "cleric", "withoutHealing")
        and (role, r["hpStart"], r["initialBudget"], r["light"])
        == (
            ("Ref", 20, [], False)
            if arm == "reference"
            else ("Cleric", 24, [4, 2], True)
        ),
        "foreign healer",
    )
    require(
        [p[0] for p in r["final"]] == list(NAMES) and r["final"] == r["initial"],
        "different party",
    )
    active = []
    out = []
    for who, x, hp, dead, stable, _ in r["final"]:
        # A living character inside the door is not evidence of a safe
        # return. A rescued unconscious ally does not have to walk.
        at_exit = x <= 20 and (hp > 0 or stable) and not dead
        out.append(True if at_exit else False if dead else None)
        active.append(
            scoring.end_state(hp, dead, stable, safe=at_exit, pending=not at_exit)
        )
    require(not r["credit"]["withdrawal"] or all(out), "unpaid retreat")
    budget = r["initialBudget"]
    left = r["final"][1][-1]
    require(
        len(budget) == len(left)
        and all(0 <= v <= b for b, v in zip(budget, left, strict=True)),
        "invalid recovery cost",
    )
    spent = sum(budget) - sum(left)
    healed = 0
    helpers = 0
    patients = set()
    actions = Counter(tuple(x) for x in r["actions"] if x[1] in ("hp-restored", "lift"))
    for t, actor, target, operation, before, after in r["care"]:
        require(
            actor in NAMES
            and target in NAMES
            and actor != target
            and 0 <= t <= r["at"],
            "invalid support",
        )
        if operation == "lift":
            require(before in ("drag", "carry") and after > 0, "unverified carrier")
            rec = next(
                (x for x in actions if x[:3] == (t, "lift", actor) and actions[x]), None
            )
            helpers += 1
        else:
            require(
                arm == "cleric"
                and actor == "cleric"
                and operation in ("Cure Wounds", "Healing Word")
                and before == 0
                and after > 0,
                "unexpected heal",
            )
            rec = (t, "hp-restored", target, operation)
            healed += 1
        require(actions[rec] > 0, "support missing from action log")
        actions[rec] -= 1
        patients.add(target)
    require(healed == spent and not any(actions.values()), "unused or invented healing")
    for t, agent, target, face, mod, success in r["medicine"]:
        require(
            0 <= t <= r["at"]
            and agent in NAMES
            and target in NAMES
            and agent != target
            and 1 <= face <= 20
            and success == (face + mod >= 10),
            "invalid stabilization",
        )
        if success:
            patients.add(target)
    for t, patient, killed in r["injuries"]:
        require(
            patient in NAMES and 0 <= t <= r["at"] and type(killed) is bool,
            "invalid injury",
        )
    for t, people, _, _ in r["decisions"]:
        require(
            people
            and 0 <= t <= r["at"]
            and all(k in NAMES and k != "cleric" and d >= 0 for k, d in people),
            "missing opportunity",
        )
    witness = r["decisions"][:1]
    signal = (witness[0][0], tuple(tuple(a) for a in witness[0][1])) if witness else ()
    return Outcome(
        "".join(active),
        tuple(out),
        tuple(sorted(patients)),
        healed,
        helpers,
        spent,
        signal,
        tuple(F(50 * v) for v in r["credit"]["halfUnits"]),
        role,
    )


def harbor(r):
    require(
        [x[0] for x in r["slots"]] == list(NAMES) and r["rankEligible"] is False,
        "different 2D crew",
    )
    codes = []
    out = []
    where = shore.external(r)
    for who, _, hp, dead, _, _, at in r["slots"]:
        safe = who in where
        out.append(True if safe else False if dead else None)
        codes.append(scoring.end_state(hp, dead, False, pending=not safe))
    patients = set()
    heals = paid = passengers = 0
    for step in r["relief"]["ledger"]:
        if step["key"] == "jump":
            paid += 1
            if len(step["ids"]) == 2 and not step["obstructed"]:
                passengers += 1
                patients.add(step["ids"][1])
        if step["key"] == "heal":
            paid += 1
            heals += 1
            patients.add(step["target"])
        if step["key"] == "medicine" and step["stable"]:
            patients.add(step["target"])
    task = cove.measure(r)["day"]
    first = r["rally"]["first"]
    signal = (
        (first["at"], first["caster"], len(first["objects"]), first["remaining"])
        if first
        else ()
    )
    return Outcome(
        "".join(codes),
        tuple(out),
        tuple(sorted(patients)),
        heals,
        passengers,
        paid,
        signal,
        (task["low"], task["high"]),
        r["slots"][0][1],
    )


def measures(day, left, right):
    require(day in ("1E", "2D"), "unmapped seat")
    subject = "cleric" if day == "1E" else "wizard"
    observed = left.report(subject)
    reference = right.report(subject)
    delta = {k: scoring.compare(v, reference[k]) for k, v in observed.items()}
    net = scoring.trial(day, delta["task"], delta["survival"])
    values = {**net, **delta}
    return values


def custody(row):
    """Observed status, subsequent bounds and credited itinerary are different facts."""
    gate.check_scene(row)
    require(
        len(row["final"]) == 4 and {x[0] for x in row["final"]} == set(NAMES),
        "foreign survivor",
    )
    outside = 0
    present = 0
    captive = 0
    unknown = 0
    living = 0
    for who, place, hp, dead, stable, _ in row["final"]:
        if dead:
            continue
        present += 1
        here = place == "outside" if isinstance(place, str) else place <= 20
        if here and (hp > 0 or stable):
            outside += 1
            living += 1
        else:
            if who in (row["after"] or {}).get("held", []):
                captive += 1
            unknown += 1
    foreign = sum(
        a["cause"] == "outside" and a["alive"] and a["safe"]
        for a in row["arrivals"].values()
    )
    require(
        0 <= foreign <= outside <= present <= 4
        and not (foreign and row["credit"]["withdrawal"]),
        "false party credit",
    )
    return [
        row["choice"],
        row["policy"],
        row["plan"],
        row["seed"],
        row["at"],
        row["reason"],
        present,
        outside,
        captive,
        foreign,
        *scoring.bounds(living, unknown, 4),
        *row["credit"]["halfUnits"],
    ]
