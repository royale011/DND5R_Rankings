"""One set of companions from a lead to the first actual chance to expel the fiend.

Nothing here estimates how often a route to the building will exist or how a
fight with the independent creature will end.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import current_openings
from strength.adventure import foundry_trail as trail
from strength.adventure import opening_checks as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-parley-20261227"
REF = trail.RESERVE


@dataclass(frozen=True)
class Case:
    trail_name: str
    show: bool = False
    attacker: bool = False
    goaded: bool = False
    last: bool = False
    ask: bool = True
    location: bool = False

    def __post_init__(self):
        require(
            self.trail_name in trail.SCENES
            and all(
                type(x) is bool
                for x in (
                    self.show,
                    self.attacker,
                    self.goaded,
                    self.last,
                    self.ask,
                    self.location,
                )
            )
            and (not self.show or "locket" in trail.SCENES[self.trail_name])
            and (not self.goaded or self.attacker),
            "unsupported testimony",
        )


CASES = {
    "sketch": Case("papers"),
    "pocket": Case("portrait"),
    "show": Case("portrait", True),
    "both": Case("both", True),
    "supported": Case("support", True),
    "last": Case("support", True, last=True),
    "noVisit": Case("support", True, ask=False),
    "locator": Case("located", True),
    "defensive": Case("support", True, True),
    "noToken": Case("papers", False, True, True),
    "employer": Case("support", True, True, True),
    "insideOnly": Case("support", True, location=True),
}
CHANGES = (
    ("pocket", "show"),
    ("show", "both"),
    ("both", "supported"),
    ("last", "supported"),
    ("noVisit", "supported"),
    ("supported", "locator"),
    ("defensive", "supported"),
    ("employer", "defensive"),
    ("supported", "insideOnly"),
)


def profile(c, who):
    mark = trail.marks(c, who)
    method = cards.treatment(c)
    # The tested fourth-level cards have no single caster with both
    # preparations. Reject new combinations until payment is reconciled.
    require(
        not (mark[5] and method)
        and (method is None or method in ("pact", "normal"))
        and (not mark[2] or c["levels"]["Fighter"] in (2, 3, 4)),
        "review shared costs",
    )
    return mark, c["skill"][7] >= 3, method or "", c["levels"].get("Fighter", 0) >= 4


@cache
def calm(crew, shown, goaded, stock):
    # The locket can apply regardless of whether its owner was identified.
    # A present Itzmin gives disadvantage. No extra Help in the shop.
    edge = shown and not goaded
    worse = goaded and not shown
    choices = []
    for i, (mark, _, _, _) in enumerate(crew):
        bonus = mark[0][2]
        floor = 10 if mark[3] else 1
        tactic = stock[i] > 0
        expected = (
            trail.expect(floor, edge)
            if not worse
            else F(
                sum(max(floor, min(a, b)) for a in range(1, 21) for b in range(1, 21)),
                10,
            )
        )
        choices.append(
            (
                (expected + 40 * bonus + 220 * int(tactic), bonus, -i),
                (i, bonus, edge, floor, False, tactic),
            )
        )
    job = max(choices)[1]

    def miss(attempt):
        if not worse:
            return trail.miss(attempt)
        n = 10 if attempt[-1] else 1
        return F(
            sum(
                trail.fail(attempt, min(a, b), 1, 0, d)
                for a in range(1, 21)
                for b in range(1, 21)
                for d in range(1, n + 1)
            ),
            400 * n,
        )

    first = miss((*job[:-1], False))
    return job[0], 1 - first, first - miss(job)


def use(stock, i):
    require(stock[i] > 0, "spent wind")
    return (*stock[:i], stock[i] - 1, *stock[i + 1 :])


@cache
def speaking(crew, shown, foe, stock, count):
    """A first success after an attack is only hesitation. Count each paid
    turn; the next speaker can change as resources are used."""
    if not count:
        return F(1), F(), F()
    i, plain, adjusted = calm(crew, shown, foe, stock)
    chance = cost = F()
    checks = F(1)
    for weight, charge in ((plain, False), (adjusted, True)):
        if weight:
            left = use(stock, i) if charge else stock
            success, spent, n = speaking(crew, shown, foe, left, count - 1)
            chance += weight * success
            cost += weight * (spent + int(charge))
            checks += weight * n
    return chance, cost, checks


@cache
def encounter(team, case):
    tags = trail.SCENES[case.trail_name]
    marks = tuple(t[0] for t in team)
    stock = tuple(
        (1 if case.last else 3 if full else 2) if mark[2] else 0
        for mark, _, _, full in team
    )
    # All mundane leads precede Locate Object. A failure that was not
    # converted by Tactical Mind did not consume a use.
    with_address = Counter()
    unspent = F(1)
    for job in trail.checks(marks, tags):
        if job is None:
            continue
        no = trail.miss(job)
        basic = trail.miss((*job[:-1], False))
        with_address[stock] += unspent * (1 - basic)
        if basic > no:
            with_address[use(stock, job[0])] += unspent * (basic - no)
        unspent *= no
    failure, spell = trail.meet(marks, tags)
    require(failure + spell == unspent, "unexplained lead")
    with_address[stock] += spell
    insight = any(p[1] for p in team)
    source = next((p[2] for p in team if p[2]), "")
    answer = linked = wind = actions = F()
    # Being present in the building is a controlled input on *both*
    # branches. Its provenance has to be supplied separately, never inferred
    # from a failed address check. Do not use the result to choose a plan.
    states = [(p, s, case.ask) for s, p in with_address.items() if p] + [
        (failure, stock, False)
    ]
    for mass, left, knows in states:
        if not mass:
            continue
        chance, cost, n = speaking(
            team, case.show, case.goaded, left, 2 if case.attacker else 1
        )
        answer += mass * chance
        linked += mass * chance * int(knows or case.location)
        wind += mass * (sum(stock) - sum(left) + cost)
        actions += mass * n
    # Only with an actual, cooperative approach, within one minute, while
    # the creature is no longer out of reach. A control with a witnessed
    # answer about home is separate; it never guarantees a later handoff.
    cast = answer if insight and source else F()
    family = linked if insight and source else F()
    require(
        0 <= family <= cast <= answer <= 1
        and 0 <= wind <= sum(stock)
        and 1 <= actions <= 2,
        "invalid joint rate",
    )
    return (
        1 - failure,
        spell,
        wind,
        actions,
        answer,
        cast,
        family,
        cast - family,
        cast if source == "pact" else F(),
    )


NAMES = (
    "address",
    "locate",
    "wind",
    "checks",
    "talk",
    "cast",
    "linked",
    "missing",
    "pact",
)


def trials(root):
    raw = []
    pop = {}
    roles = {}
    for key, role, lv, var, groups in current_openings.records(root, 4):
        if lv != 4:
            continue
        raw.append(digest([key, role, lv, var, groups]))
        pop[key, var] = cards.distribution(groups, lambda c, k=key: profile(c, k))
        roles[key, var] = role
    require(len(pop) == 570 and digest(raw) == trail.landing.LEVEL, "wrong cohort")
    others = cards.bin_companions(pop)

    @cache
    def certificate(hero, case):
        values = [F() for _ in NAMES]
        for trio, w in others.items():
            for i, v in enumerate(encounter((hero, *trio), case)):
                values[i] += w * v
        return values

    previous = {
        (t["identity"], t["variant"], t["case"]): F(t["found"])
        for t in data(trail.PUBLIC / "seen.csv.gz")
    }
    values = {}
    rows = []
    for seat, choices in pop.items():
        for name, case in CASES.items():
            team = [F() for _ in NAMES]
            for hero, freq in choices.items():
                for i, z in enumerate(certificate(hero, case)):
                    team[i] += z * freq
            require(team[0] == previous[*seat, case.trail_name], "changed first action")
            record = dict(zip(NAMES, team, strict=True))
            values[seat, name] = record
            rows.append(
                dict(
                    identity=seat[0],
                    variant=seat[1],
                    role=roles[seat],
                    case=name,
                    **record,
                    rankEligible=False,
                )
            )
    history = data(trail.PUBLIC / "history.csv")
    changes = []
    overview = []
    for label in CASES:
        group = [values[k, label] for k in pop if k != REF]
        control = values[REF, label]
        overview.append(
            dict(
                case=label,
                n=len(group),
                **{s: sum(t[s] for t in group) / len(group) for s in NAMES},
                **{"base_" + s: q for s, q in control.items()},
                rankEligible=False,
            )
        )
    for first, last in CHANGES:
        for field in ("cast", "linked"):
            scope = f"4/metalworks/{field}/{first}/{last}"
            counts = Counter()
            for seat in pop:
                if seat == REF:
                    continue
                args = [
                    values[k, step][field]
                    for k in (seat, REF)
                    for step in (first, last)
                ]
                row = ledger.flow(
                    scope, *seat, roles[seat], field, "Ref", args, lambda v: (v, v)
                )
                changes.append(row)
                counts[row["known"]] += 1
            history.append(
                dict(
                    scope=scope,
                    n=sum(counts.values()),
                    **{k: counts[k] for k in ledger.LABELS},
                )
            )
    return {"offers": rows, "scenes": overview, "shifts": changes, "history": history}


def build(root=None, out=None):
    meta = {
        "script": sha(Path(__file__).read_bytes()),
        "prior": sha((trail.PUBLIC / "evidence.json").read_bytes()),
        "source": digest(
            trail.read(
                "adventure/adventure-jttrc.json",
                "/adventureData/0/data/4/entries/9/entries/7",
            )
        ),
        "cards": trail.landing.LEVEL,
        "rankEligible": False,
    }
    if root is not None:
        require(
            not out.exists()
            and not any(
                p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)
            ),
            "new external location",
        )
        rows = trials(root)
        out.mkdir()
        meta["tables"] = [
            save(out, k, v, compress=k in ("offers", "shifts")) for k, v in rows.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print(meta["tables"])
    else:
        stored = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = stored.pop("tables")
        require(
            stored == meta
            and [(k, n) for k, n, _ in files]
            == [
                ("offers.csv.gz", 570 * len(CASES)),
                ("scenes.csv", len(CASES)),
                ("shifts.csv.gz", 569 * len(CHANGES) * 2),
                ("history.csv", 2060 + len(CHANGES) * 2),
            ],
            "missing variant",
        )
        for k, n, h in files:
            require(
                sha((PUBLIC / k).read_bytes()) == h and len(data(PUBLIC / k)) == n,
                "changed trial",
            )


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
