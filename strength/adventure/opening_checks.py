"""Roster-wide conditional measurements. Family mass, evidence and trial progress are distinct."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import hook_choices as house
from strength.adventure import party_edition
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import opening_index as source
    from . import sanctum_gates as locks
else:
    import opening_index as source
    import sanctum_gates as locks

PUBLIC = ROOT / "docs/work-notes/opening-cards-20261226"
FOCUS = {
    4: (
        "Lesser Restoration",
        "Remove Curse",
        "Protection from Evil and Good",
        "Dispel Evil and Good",
        "Protection from Poison",
        "Hallow",
    ),
    18: (
        "Speak with Dead",
        "Knock",
        "Dispel Magic",
        "Disintegrate",
        "Antimagic Field",
        "Arcane Eye",
        "Passwall",
    ),
    19: (
        "Knock",
        "Dispel Magic",
        "Antimagic Field",
        "Hallow",
        "Arcane Eye",
        "Passwall",
    ),
}
TEAMS = tuple(combinations(sorted(party_edition.REVIEWED), 3))
ANGLE = {"Artificer": 3, "Paladin": 5, "Ranger": 4, "Bard": 5, "Cleric": 4, "Druid": 4}


def capacity(c, n):
    pact = c["pact"]
    return any(c["slots"][n - 1 :]) or bool(
        pact and pact["rank"] >= n and pact["count"] > 0
    )


def treatment(c):
    result = None
    if "Lesser Restoration" in c["known"] and capacity(c, 2):
        result = "normal" if any(c["slots"][1:]) else "pact"
    return result


def tag4(c):
    # Check a lower-coverage controls-only route. A subclass list expansion
    # without the printed class entry is never presumed here.
    list_access = [(k, i) for k, i in ANGLE.items() if k in c["levels"]]
    a = max(
        (
            F(1) if capacity(c, 2) else house.d20(c["stat"][i], 12)
            for k, i in list_access
        ),
        default=F(),
    )
    insight = c["skill"][7] >= 3
    eloquent = any(t[:2] == ["skillfloor", "Silver Tongue"] for t in c["traits"])
    voice = house.d20(c["skill"][8], 14) if not eloquent or c["skill"][8] < 4 else F(1)
    return insight, voice, house.d20(c["skill"][3], 14), bool(treatment(c)), a


def tag19(c):
    trained = "Survival" in c["trained"]
    return c["skill"][6], trained, trained and c["rogue"] >= 7


def distribution(families, tag):
    probs = Counter()
    for p, alts in families:
        require(len(alts) == 1, "unweighted choice set")
        probs[tag(alts[0])] += F(str(p))
    z = sum(probs.values())
    require(abs(z - 1) < F(1, 10**8), "changed opening shares")
    return {s: p / z for s, p in probs.items()}


@lru_cache(None)
def table4(group):
    return (
        F(any(v[0] for v in group)),
        max(t[1] for t in group),
        max(t[2] for t in group),
        any(t[3] for t in group),
        max(t[4] for t in group),
    )


def contact(team, scan=True):
    insight, voice, view, known, reader = table4(team)
    return insight * voice * (1 if known else view * reader if scan else 0)


def walk(team, helped):
    # Choose by the expected d20 total before exposing DC or the next room.
    # No active powers assumed. Any other proficient member may assist
    # only in the separately priced joint-navigation condition.
    trained = sum(x[1] for x in team)
    best = -(10**8)
    candidates = []
    for mod, qualified, reliable in team:
        support = bool(helped and (trained - qualified) > 0)
        mean, hit = travel(mod, reliable, support)
        if mean > best:
            best = mean
            candidates = []
        if mean == best:
            candidates.append(hit)
    return sum(candidates) / len(candidates)


@lru_cache(None)
def travel(mod, floor, helped):
    values = [
        max(10 if floor else 1, max(a, b) if helped else a) + mod
        for a, b in product(range(1, 21), repeat=2)
    ]
    return F(sum(values), 400), F(sum(v >= 15 for v in values), 400)


def bin_companions(pop):
    distributions = Counter()
    for trio in TEAMS:
        choices = [pop[n, ""] for n in trio]
        for row in product(*(tuple(t.items()) for t in choices)):
            st = tuple(v for v, q in row)
            w = F(1, 286)
            for _, p in row:
                w *= p
            distributions[tuple(sorted(st))] += w
    require(len(TEAMS) == 286 and sum(distributions.values()) == 1, "missed trios")
    return distributions


def measure(pop, short):
    others = bin_companions(pop)

    @lru_cache(None)
    def certificate(t):
        joint = F()
        alone = F()
        for trio, p in others.items():
            team = (t, *trio)
            if short:
                alone += p * contact(team, False)
                joint += p * contact(team, True)
            else:
                alone += p * walk(team, False)
                joint += p * walk(team, True)
        return alone, joint

    viewed = {}
    for ident, choices in pop.items():
        one = both = F()
        for t, p in choices.items():
            a, b = certificate(t)
            one += p * a
            both += p * b
        viewed[ident] = (one, both)
    return viewed


def cases(root):
    rosters = {4: {}, 19: {}}
    amounts = Counter()
    cases_by_level = defaultdict(Counter)
    prior = house.PUBLIC / "history.csv"
    old = data(prior)
    proof = json.loads((house.PUBLIC / "evidence.json").read_bytes())["tables"]
    require(
        len(old) == 2029
        and ["history.csv", len(old), sha(prior.read_bytes())] in proof,
        "stale history",
    )
    graph = defaultdict(Counter)
    routes = []
    spellbook = defaultdict(Counter)
    tally = Counter()
    source_rows = defaultdict(list)
    for name, role, lv, var, groups in source.records(root):
        require(
            role in ("base", "subclass", "build", "replacement") and len(groups) > 0,
            "seat",
        )
        if role != "replacement":
            amounts[lv] += 1
            cases_by_level[lv][role] += 1
        if lv in rosters:
            rosters[lv][name, var] = distribution(groups, tag4 if lv == 4 else tag19)
        source_rows[lv].append(digest([name, role, lv, var, groups]))
        if role == "replacement":
            continue
        for _, branch in groups:
            require(len(branch) == 1, "review alternatives separately")
            c = branch[0]
            tally["cards"] += 1
            if c["held"]:
                require(
                    all(type(k) is str and len(k) > 1 for k in c["held"]),
                    "truncated stored spell",
                )
                tally["carried"] += 1
        if lv not in FOCUS:
            continue
        row = {
            "level": lv,
            "role": role,
            "name": name,
            "variant": var,
            "profiles": len(groups),
        }
        for spell in FOCUS[lv]:
            shares = distribution(groups, lambda p, name=spell: name in p["known"])
            share = shares.get(True, F())
            key = "all" if share == 1 else "some" if share else "none"
            spellbook[lv, spell][key] += 1
            row[spell] = float(share)
        for kind in ("normal", "pact"):
            row["restore_" + kind] = (
                float(distribution(groups, treatment).get(kind, F())) if lv == 4 else ""
            )
        row["audit"] = digest(groups)
        row["rankEligible"] = False
        routes.append(row)
    require(
        len(source_rows) == 20 and sum(amounts.values()) == 11140, "different sample"
    )
    perday = data(ROOT / "docs/work-notes/new-targets-20261226/selection.csv")
    level_counts = Counter(int(s["level"]) for s in perday)
    require(
        all(int(v["routes"]) == amounts[int(v["level"])] for v in perday)
        and len(perday) == 53
        and sum(n * amounts[i] for i, n in level_counts.items()) == 29479,
        "plan mismatch",
    )
    summary = [
        {
            "level": lv,
            "base": cases_by_level[lv]["base"],
            "subclass": cases_by_level[lv]["subclass"],
            "builds": cases_by_level[lv]["build"],
            "routes": amounts[lv],
            "tasks": level_counts[lv],
            "observations": level_counts[lv] * amounts[lv],
            "checksum": digest(source_rows[lv]),
            "rankEligible": False,
        }
        for lv in source.LEVELS
    ]
    evidence = [
        {
            "level": l,
            "spell": n,
            "always": c["all"],
            "sometimes": c["some"],
            "notListed": c["none"],
            "routes": amounts[l],
            "rankEligible": False,
        }
        for (l, n), c in sorted(spellbook.items())
    ]
    for l, m in rosters.items():
        score = measure(m, l == 4)
        a, b = score["Ref", ""]
        for row in routes:
            if row["level"] != l:
                continue
            x, y = score[row["name"], row["variant"]]
            flag = ledger.contrast((x, x), (y, y), (a, a), (b, b))["known"]
            if l != 4 or row["name"] not in party_edition.REVIEWED:
                graph[l][flag] += 1
            row.update(
                alone=float(x),
                together=float(y),
                refAlone=float(a),
                refTogether=float(b),
                net=float(x - a),
                netTogether=float(y - b),
                direction=flag,
                opposite=bool((y - x) * ((y - b) - (x - a)) < 0),
            )
    for entry in data(house.PUBLIC / "contacts.csv"):
        if entry["condition"] not in ("as-is", "scan"):
            continue
        baseline = (
            next(s for s in routes if s["level"] == 4 and s["name"] == entry["seat"])
            if entry["seat"] != "Ref"
            else None
        )
        side = "alone" if entry["condition"] == "as-is" else "together"
        val = (
            baseline[side]
            if baseline is not None
            else next(s["ref" + side.capitalize()] for s in routes if s["level"] == 4)
        )
        require(
            abs(val - float(F(entry["opportunity"]))) < 1e-12,
            "previous seat changed " + entry["seat"],
        )
    return dict(
        levels=summary,
        spells=evidence,
        history=old
        + [
            dict(
                scope=f"{lv}/roster/{condition}",
                n=sum(graph[lv].values()),
                **{t: graph[lv][t] for t in ledger.LABELS},
            )
            for lv, condition in ((4, "scan-additional"), (19, "navigate-help"))
        ],
        **{f"level{n}": [v for v in routes if v["level"] == n] for n in FOCUS},
    ), tally


def script():
    return {
        p.name: sha(p.read_bytes())
        for p in (
            Path(__file__),
            Path(source.__file__),
            Path(locks.__file__),
            Path(house.__file__),
        )
    }


def publish(root, out):
    require(
        not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)),
        "outside repository",
    )
    proof = locks.verify()
    house.check()
    out.mkdir()
    views, tally = cases(root)
    tables = [
        save(out, k, v, compress=k in ("level4", "level18", "level19"))
        for k, v in views.items()
    ]
    note = {
        "code": script(),
        "raw": json.loads((root / "manifest.json").read_bytes()),
        "sources": proof,
        "tables": tables,
        "cards": dict(tally),
        "rankEligible": False,
    }
    (out / "evidence.json").write_bytes(encode(note))
    print(note["cards"])


def verify():
    v = json.loads((PUBLIC / "evidence.json").read_bytes())
    require(
        v["code"] == script()
        and v["sources"] == locks.verify()
        and v["rankEligible"] is False,
        "wrong programme",
    )
    expected = {
        "levels.csv",
        "spells.csv",
        "history.csv",
        "level4.csv.gz",
        "level18.csv.gz",
        "level19.csv.gz",
    }
    for n, count, h in v["tables"]:
        require(
            n in expected
            and len(data(PUBLIC / n)) == count
            and sha((PUBLIC / n).read_bytes()) == h,
            "different rollup",
        )
        expected.remove(n)
    require(not expected, "incomplete projection")
    return v


if __name__ == "__main__":
    verify() if len(sys.argv) == 1 else publish(*map(Path, sys.argv[1:]))
