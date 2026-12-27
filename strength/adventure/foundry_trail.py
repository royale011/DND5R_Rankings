"""A lead, a meeting, and accepting a commission are different facts."""

import json
import sys
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

from strength.adventure import current_openings
from strength.adventure import foundry_landing as landing
from strength.adventure import opening_checks as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-trail-20261227"
FINDER = "build:奇械师 1 ／ 预言师法师 X：塔拉什克侦探"
LOCATE = "Locate Object"
RESERVE = ("Ref", "")
SCENES = {
    "owl": ("owl",),
    "portrait": ("locket",),
    "papers": ("sketch",),
    "both": ("sketch", "locket"),
    "three": ("sketch", "locket", "owl"),
    "magic": ("sketch", "locket", "owl", "cast"),
    "local": ("ask",),
    "help": ("sketch", "locket", "owl", "help"),
    "support": ("sketch", "locket", "owl", "help", "skill"),
    "located": ("sketch", "locket", "owl", "help", "skill", "cast"),
    "expended": ("sketch", "locket", "owl", "help", "skill", "free"),
    "spent": ("sketch", "locket", "owl", "help", "skill", "spent"),
}


def sources():
    def fixed(q):
        return digest(read(*q.split("#")))

    refs = [
        "adventure/adventure-jttrc.json#/adventureData/0/data/4/entries/" + p
        for p in ("8/entries/2/entries/5", "9/entries/4", "9/entries/5", "9/entries/6")
    ]
    refs += [
        "spells/spells-xphb.json#/spell/214",
        "feats.json#/feat/187",
        "class/class-fighter.json#/classFeature/27",
    ]
    return {
        "sources": {k: fixed(k) for k in refs},
        "prior": sha((landing.PUBLIC / "evidence.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }


def marks(c, who):
    finding = who == FINDER
    if finding:
        require(
            c["proof"]
            == "431071e3c2381fae9a11ea13c46f29e6351a1d217b8b8555371b8d4c274b9064"
            and LOCATE in c["free"]
            and LOCATE in c["known"]
            and c["levels"] == {"Artificer": 1, "Wizard": 3}
            and c["skill"][5] == c["skill"][6] == c["stat"][4] + 2,
            "wrong dragonmark",
        )
    return (
        tuple(c["skill"][k] for k in (5, 6, 8)),
        tuple(s in c["trained"] for s in ("Perception", "Survival", "Persuasion")),
        c["levels"].get("Fighter", 0) >= 2,
        any(z[:2] == ["skillfloor", "Silver Tongue"] for z in c["traits"]),
        finding,
        LOCATE in c["known"] and cards.capacity(c, 2),
    )


@cache
def speaker(team, tag, help_, skills, stock):
    if tag == "owl" and all(a[0][0] < 2 for a in team):
        return None
    plans = []
    for seat, (stats, training, tactic, silver, finding, casting) in enumerate(team):
        for k in ({"sketch": (1,), "owl": (0, 1), "locket": (2,)})[tag]:
            advantage = help_ and any(j != seat and p[1][k] for j, p in enumerate(team))
            floor = 10 if skills and k == 2 and silver else 1
            d4 = skills and k != 2 and finding
            mind = skills and tactic and stock
            # Rank by the expected d20 plus expected help; no target number.
            rank = (
                expect(floor, advantage)
                + 40 * stats[k]
                + 100 * int(d4)
                + 220 * int(mind)
            )
            option = seat, stats[k], advantage, floor, d4, mind
            plans.append(((rank, stats[k], -seat, -k), option))
    return max(plans)[1]


@cache
def expect(floor, edge):
    return F(
        sum(
            max(floor, a, b if edge else 1) for a, b in product(range(1, 21), repeat=2)
        ),
        10,
    )


def fail(job, d, other, bonus, wind):
    if job is None:
        return True
    _, value, edge, floor, mark, think = job
    score = max(d, other if edge else d, floor) + value + (bonus if mark else 0)
    return score < 14 and score + (wind if think else 0) < 14


@cache
def miss(job):
    if job is None:
        return F(1)
    return exceptions(job, job)


@cache
def exceptions(a, b):
    if a is None:
        return miss(b)
    if b is None:
        return miss(a)
    if a[0] != b[0]:
        return miss(a) * miss(b)
    # Address each of four possible dice by lead and task. Only use
    # the extra dice when the action allows them.
    options = [
        20,
        20 if a[2] or b[2] else 1,
        4 if a[4] or b[4] else 1,
        10 if a[5] or b[5] else 1,
    ]
    bad = 0
    total = 0
    for rolls in product(*(range(1, n + 1) for n in options)):
        bad += int(fail(a, *rolls) and fail(b, *rolls))
        total += 1
    return F(bad, total)


def checks(team, tags):
    return tuple(
        speaker(team, mark, "help" in tags, "skill" in tags, "spent" not in tags)
        for mark in tags
        if mark in ("sketch", "locket", "owl")
    )


@cache
def meet(team, tags):
    if "ask" in tags:
        return F(), F()
    failure = F(1)
    for plan in checks(team, tags):
        failure *= miss(plan)
    # Only after exhausting non-spell leads; the original expressly permits
    # tracing the matching half. Caller supplies a clear search district,
    # line without lead, uninterrupted time, range and a traversable approach.
    paid = ("cast" in tags and any(a[5] for a in team)) or (
        "free" in tags and any(a[4] for a in team)
    )
    return (F(), failure) if paid else (failure, F())


@cache
def mind_cost(team, tags):
    chance = F()
    before = F(1)
    for plan in checks(team, tags):
        if plan and plan[-1]:
            chance += before * (miss((*plan[:-1], False)) - miss(plan))
        before *= miss(plan)
    require(0 <= chance <= 1 - before, "no extra use")
    return chance


@cache
def pair(team, ref, tags):
    a, c = meet(team, tags)
    b, _ = meet(ref, tags)
    same = F()
    shared = F()
    if a and b:
        same = shared = F(1)
        for x, y in zip(checks(team, tags), checks(ref, tags), strict=True):
            same *= exceptions(x, y)
            shared *= exceptions(x and (0, *x[1:]), y and (0, *y[1:]))
    vals = (
        1 - a - b + same,
        b - same,
        a - same,
        same,
        c,
        a + b - 2 * shared,
        abs(a - b),
        int(a == b) * (a + b - 2 * same),
        mind_cost(team, tags),
    )
    require(
        min(vals) >= 0 and sum(vals[:4]) == 1 and vals[4] <= 1 - a, "paired outcome"
    )
    return vals


def assess(root):
    pop = {}
    profiles = {}
    raw = []
    for key, role, lv, var, groups in current_openings.records(root, 4):
        if lv != 4:
            continue
        raw.append(digest([key, role, lv, var, groups]))
        pop[key, var] = cards.distribution(
            groups, lambda c, source=key: marks(c, source)
        )
        profiles[key, var] = role
    require(digest(raw) == landing.LEVEL and len(pop) == 570, "different card")
    bins = cards.bin_companions(pop)
    (ref,) = pop[RESERVE]

    @cache
    def support(t, tags):
        out = [F() for _ in range(9)]
        for trio, frequency in bins.items():
            for i, v in enumerate(pair((t, *trio), (ref, *trio), tags)):
                out[i] += v * frequency
        return out

    rows = []
    ledger = {}
    for (key, var), choices in pop.items():
        for rule, tags in SCENES.items():
            result = [F() for _ in range(9)]
            for tag, wt in choices.items():
                for i, v in enumerate(support(tag, tags)):
                    result[i] += v * wt
            both, own, other, neither, cost, rollpair, minimum, swap, wind = result
            entry = {
                "identity": key,
                "variant": var,
                "kind": profiles[key, var],
                "case": rule,
                "both": both,
                "onlyHere": own,
                "onlyOther": other,
                "neither": neither,
                "found": both + own,
                "reference": both + other,
                "net": own - other,
                "spellPaid": cost,
                "sharedDie": rollpair,
                "unavoidable": minimum,
                "equalOddsSplit": swap,
                "windPaid": wind,
                "rankEligible": False,
            }
            require(
                ledger.setdefault(rule, both + other) == both + other, "reference drift"
            )
            rows.append(entry)
    return rows


@dataclass(frozen=True)
class Contact:
    """Receipts for one episode. A later fact cannot establish an earlier choice."""

    paloma: int
    address: int | None = None
    met: int | None = None
    asked: int | None = None
    accepted: int | None = None
    chased: int | None = None
    factory: int | None = None
    via: str | None = None
    evidence: str | None = None

    def __post_init__(self):
        row = (
            self.paloma,
            self.address,
            self.met,
            self.asked,
            self.accepted,
            self.chased,
            self.factory,
        )
        require(
            type(self.paloma) is int
            and all(t is None or type(t) is int and t >= 0 for t in row),
            "missing timestamp",
        )

        def before(a, b):
            return b is None or (a is not None and b >= a)

        require(
            before(self.paloma, self.address)
            and before(self.address, self.met)
            and before(self.met, self.asked)
            and before(self.asked, self.accepted)
            and before(self.address, self.chased)
            and before(self.paloma, self.factory),
            "inconsistent visit",
        )
        if self.factory is None:
            require(self.via is self.evidence is None, "no automatic factory")
        else:
            require(
                self.via in ("caught", "owl", "independent")
                and type(self.evidence) is str
                and self.evidence.strip(),
                "no verified route",
            )
            if self.via != "independent":
                require(before(self.chased, self.factory), "no chase")

    def known(self, at):
        """Only the actual visit, statements and directions received so far."""
        require(type(at) is int and at >= self.paloma, "unassigned first contract")
        hidden = {
            key: None
            for key in ("address", "met", "asked", "accepted", "chased", "factory")
            if (t := getattr(self, key)) is not None and t > at
        }
        if "factory" in hidden:
            hidden.update(via=None, evidence=None)
        return replace(self, **hidden) if hidden else self

    def has_both(self, at):
        return self.known(at).accepted is not None

    def receipt(self, at, event):
        here = self.known(at)
        require(isinstance(event, landing.Commission), "expected a witnessed history")
        result = event.report(at)
        accepted = event.accepted_rosa
        require(
            event.accepted_paloma == here.paloma
            and (accepted if accepted is not None and accepted <= at else None)
            == here.accepted
            and all(
                q is None or q > at or (here.factory is not None and q >= here.factory)
                for q in (event.destroyed, event.separated, event.delivered)
            ),
            "different task or time",
        )
        return result


def merge(at, a, b):
    """Describe the promises. They never select the cohort or the weights."""
    sa, sb = a.has_both(at), b.has_both(at)
    if not (sa and sb):
        return "single" if not (sa or sb) else "only-first" if sa else "only-second"
    return "together"


def compare(at, a, first, b, second):
    """Both parties have the same starting time and the same three outcomes."""
    require(a.paloma == b.paloma, "different opening")
    return a.receipt(at, first) - b.receipt(at, second)


PAIRS = (
    ("owl", "three"),
    ("both", "three"),
    ("three", "help"),
    ("help", "support"),
    ("spent", "support"),
    ("three", "magic"),
    ("support", "located"),
    ("expended", "located"),
    ("three", "local"),
)


def tables(root):
    from strength.adventure import benefit_review as ledger

    rows = assess(root)
    by = {(q["identity"], q["variant"], q["case"]): q for q in rows}
    other = [z for z in by if z[0] != "Ref" and z[2] == "owl"]
    require(len(other) == 569 and len(by) == 6840, "incomplete access cohorts")
    stats = []
    changes = []
    hist = data(landing.PUBLIC / "history.csv")
    for k in SCENES:
        group = [by[i, v, k] for i, v, _ in other]

        def average(field, subset=group):
            return sum(q[field] for q in subset) / len(subset)

        stats.append(
            {
                "case": k,
                "n": len(group),
                "reference": average("reference"),
                "trial": average("found"),
                "mismatch": average("onlyHere") + average("onlyOther"),
                "sharedDie": average("sharedDie"),
                "unavoidable": average("unavoidable"),
                "equalOddsSplit": average("equalOddsSplit"),
                "windPaid": average("windPaid"),
                "cast": average("spellPaid"),
                "less": sum(r["net"] < 0 for r in group),
                "rankEligible": False,
            }
        )
    for x, y in PAIRS:
        tag = "4/vecindad/" + x + "/" + y
        counts = Counter()
        for i, v, _ in other:
            p, q = by[i, v, x], by[i, v, y]
            values = p["found"], q["found"], p["reference"], q["reference"]
            z = ledger.flow(
                tag, i, v, p["kind"], "address", "Ref", values, lambda t: (t, t)
            )
            counts[z["known"]] += 1
            changes.append(z)
        hist.append(
            dict(
                scope=tag,
                n=sum(counts.values()),
                **{k: counts[k] for k in ledger.LABELS},
            )
        )
    return {"seen": rows, "readings": stats, "changes": changes, "history": hist}


def build(root=None, out=None):
    if root is not None:
        require(
            not out.exists()
            and not any(
                y.resolve().is_relative_to(ROOT.resolve()) for y in (root, out)
            ),
            "new external destination",
        )
        groups = tables(root)
        p = sources()
        out.mkdir()
        p["tables"] = [
            save(out, k, t, compress=k in ("seen", "changes"))
            for k, t in groups.items()
        ]
        (out / "evidence.json").write_bytes(encode(p))
        print([len(q) for q in groups.values()])
    else:
        landing.verify()
        p = json.loads((PUBLIC / "evidence.json").read_bytes())
        items = p.pop("tables")
        require(
            p == sources()
            and [(k, n) for k, n, h in items]
            == [
                ("seen.csv.gz", 6840),
                ("readings.csv", 12),
                ("changes.csv.gz", 5121),
                ("history.csv", 2060),
            ],
            "missing condition",
        )
        for k, n, h in items:
            require(
                len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
                "changed selection",
            )


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
