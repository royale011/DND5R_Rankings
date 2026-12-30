"""Beneficiaries at two specific rescues. No score for finding an intermediate item or clearing a room alone."""

import json
import sys
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import comb
from pathlib import Path

from strength.adventure import frozen_journey as voyage
from strength.adventure import mission_registry as registry
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/patients-20261226"
FAMILY = ("Irven", "Fenton", "Honor", "Magic")
MINERS = ("Wallin", "Elise", "Karthim")
SOURCES = {
    "5/3": "5b39dd028896c0823be0087c9f6367a60e659c8763160f6f189c17a692024b20",
    "5/5": "f1fe6d513321755b26a210cd26eb7fcf975e0969cf2aa090c7345164f7458fa8",
    "5/6": "7fd6c9e3e4527e187eec37757943dbc6e541ec7d34ddb7709d4c52f97c41c9a3",
    "6/4": "ecff186c60c53f99fa892fdbd41db61630f5488fe820e2097f23ca5a5bb96ed0",
    "11/5/4/0": "3d40f85485a09e9033175b06b4319a7603b9d211ca4fdff0e41a09e269a22435",
    "12": "2b0ddf9a88a6adb976717c63b19dbf32110c3c061986079980a4e70aab506dbb",
}
MINING = {
    "4/1": "129ae7d2fe3263ac4004a9c941e8c15a4d6fdc85cf19dc5df27dd4dce309a988",
    "5/6/3": "979fbfed8fb24b0c0cc4ff5713ea192b5cbfec1a6201a90d1315bda472fa1f4d",
}
REGULAR = "e4e875a5bb8ce4a55b9ecf24a58513041846c1dd2cb9e4e6fc7dd74dc3486a96"


def sources():
    for name, n, pins in (("fs", 0, SOURCES), ("pabtso", 6, MINING)):
        for path, h in pins.items():
            loc = f"/adventureData/0/data/{n}/entries/" + path.replace("/", "/entries/")
            require(
                digest(read(f"adventure/adventure-{name}.json", loc)) == h,
                "review " + name + "/" + path,
            )
    require(
        digest(read("bestiary/bestiary-mm.json", "/monster/86")) == REGULAR,
        "different commoner",
    )
    return {
        "regular": REGULAR,
        "adventure": SOURCES,
        "cave": MINING,
        "curse": voyage.evidence()["condition"],
    }


def stamp(at):
    return type(at) is int and at >= 0


@dataclass(frozen=True)
class Treatment:
    # Observed instants, including action order for events on the same day.
    person: str
    dose: int
    at: int
    witnessed: bool


def clinical(*, opened=None, obtained=(), arrived=None, drinks=(), other=(), deaths=()):
    """The timeline moves only forward. Lost doses may be omitted. No automatic drinking at delivery."""
    require(opened is None or stamp(opened), "invalid chest time")
    require(not obtained or opened is not None, "unopened")
    require(
        len(set(obtained)) == len(obtained)
        and all(type(d) is int and 1 <= d <= 20 for d in obtained),
        "duplicate or unknown vial",
    )
    require(
        arrived is None
        or (stamp(arrived) and opened is not None and opened < arrived and obtained),
        "missing return",
    )
    require(
        set(other) <= set(obtained)
        and all(type(i) is int for i in other)
        and len(set(other)) == len(other),
        "earlier expense",
    )
    lives = dict.fromkeys(FAMILY)
    for who, at in deaths:
        require(
            who in lives and stamp(at) and lives[who] is None and at >= 60 * 86400,
            "unverified death",
        )
        lives[who] = at
    results = {who: False if at is not None else None for who, at in lives.items()}
    stock = set(obtained) - set(other)
    for use in drinks:
        require(
            isinstance(use, Treatment)
            and use.person in lives
            and stamp(use.at)
            and arrived is not None
            and use.at > arrived
            and use.witnessed is True
            and type(use.dose) is int
            and use.dose in stock
            and results[use.person] is None,
            "no dose or actual timely drink",
        )
        stock.remove(use.dose)
        results[use.person] = True
    return results


@dataclass(frozen=True)
class Extraction:
    name: str
    time: int
    outcome: str
    living: bool
    safe: bool
    further_risk: bool = False


def rescue(entries, *, level, reported=False, defeated=False):
    """Test the appointed rescue, not Halia's report or the alternative mining dividend."""
    require(
        type(level) is int
        and level == 7
        and type(reported) is bool
        and type(defeated) is bool,
        "different mission",
    )
    results = dict.fromkeys(MINERS)
    last = -1
    for e in entries:
        require(
            isinstance(e, Extraction)
            and e.name in results
            and stamp(e.time)
            and e.time >= last
            and all(type(t) is bool for t in (e.living, e.safe, e.further_risk)),
            "wrong person or time",
        )
        last = e.time
        if e.outcome == "death":
            require(
                not e.living and not e.safe and results[e.name] is not False,
                "unproved death",
            )
            if results[e.name] is True:
                require(e.further_risk, "same hazard was still active")
                continue
            results[e.name] = False
        else:
            require(
                e.living
                and not e.further_risk
                and results[e.name] is None
                and e.outcome in ("located", "protected", "escaped", "released"),
                "unverified evacuation",
            )
            if e.outcome in ("escaped", "released") and e.safe:
                results[e.name] = True
    return results


def score(key, decisions):
    require(key in ("frozen", "miners"), "unknown case")
    level = 2 if key == "frozen" else 7
    return registry.current(level, key).value(
        {
            ("cured/" if key == "frozen" else "safe/") + name: v
            for name, v in decisions.items()
        }
    )


def collective(results):
    if False in results.values():
        return (0, 0)
    return (int(all(results.values())), 1)


@lru_cache(None)
def risk(trials, bonus):
    """Independent DC 11 checks after the initial reduction from 30 to 25."""
    require(
        stamp(trials) and type(bonus) is int and -1 <= bonus <= 2, "unknown profile"
    )
    p = F(10 - bonus, 20)
    return sum(
        (
            comb(trials, k) * p**k * (1 - p) ** (trials - k)
            for k in range(5, trials + 1)
        ),
        F(),
    )


@lru_cache(None)
def outcomes(day, kids=0, *, before=False, raw=False):
    require(stamp(day) and type(before) is type(raw) is bool, "invalid day")
    checks = day // 10 - int(before and day % 10 == 0 and day > 0)
    # The NPC-specific floor is used for this module only. The date of
    # symptom onset is not printed for any particular member. Shift the
    # first vulnerable day as an explicit conditional control.
    if raw:

        def survived(b):
            return (
                1
                - sum(
                    (
                        risk(max(0, (day - o - int(before)) // 10), b)
                        for o in range(1, 5)
                    ),
                    F(),
                )
                / 4
            )
    else:

        def survived(b):
            return F(1) if checks < 6 else 1 - risk(checks, b)

    adults, children = survived(0), survived(kids)
    return (adults + children) / 2, adults**2 * children**2


def schedules():
    cases = (
        ("ordinary", {}),
        ("rough", {"ice": True}),
        ("sick", {"infected": True}),
        ("sick-ice", {"infected": True, "ice": True}),
        ("fast", {"pace": "fast", "skis": True, "moving": True}),
    )
    results = []
    roster = voyage.team()
    for role, skill in (("Guide", 4), ("Druid", 5), ("Ranger", 7)):
        require(roster[role]["survival"] == skill, "wrong scout")
        for name, options in cases:
            arrival, lost, late, _, _ = voyage.timeline(skill, **options)
            mass = sum(arrival.values())
            require(mass + lost + late == 1, "unbalanced travel")
            for gap in (0, 10, 20, 30):
                parts = all_four = F()
                for (d, _), prob in arrival.items():
                    a, b = outcomes(d + gap)
                    parts += prob * a
                    all_four += prob * b
                require(0 <= all_four <= parts <= mass <= 1, "false family benefit")
                results.append(
                    {
                        "party": role,
                        "condition": name,
                        "additionalDays": gap,
                        "returned": float(mass),
                        "unresolved": float(late + lost),
                        "travelerLost": float(lost),
                        "perPerson": float(parts),
                        "family": float(all_four),
                        "gapIfAllNeeded": float(parts - all_four),
                        "upperGap": float(parts - all_four + F(3, 4) * (late + lost)),
                        "rankEligible": False,
                    }
                )
    return results


def patient_table():
    rows = []
    for day, bonus, before, raw in product(
        (29, 51, 54, 59, 60, 61, 69, 70, 80, 90),
        (-1, 0, 2),
        (False, True),
        (False, True),
    ):
        a, b = outcomes(day, bonus, before=before, raw=raw)
        rows.append(
            {
                "day": day,
                "childrenBonus": bonus,
                "deliverFirst": before,
                "ignoreStoryFloor": raw,
                "perPerson": a,
                "allFour": b,
                "gap": a - b,
                "rankEligible": False,
            }
        )
    return rows


def scenarios():
    trial = []
    for key, order in (("frozen", FAMILY), ("miners", MINERS)):
        for vec in product((True, False, None), repeat=len(order)):
            if key == "frozen":
                zero = 60 * 86400
                event = clinical(
                    opened=1,
                    obtained=tuple(range(1, 21)),
                    arrived=zero + 6,
                    other=(8, 9, 10, 11),
                    deaths=tuple(
                        (p, zero) for p, v in zip(order, vec, strict=True) if v is False
                    ),
                    drinks=tuple(
                        Treatment(p, i, zero + 12, True)
                        for i, (p, v) in enumerate(zip(order, vec, strict=True), 1)
                        if v is True
                    ),
                )
            else:
                event = rescue(
                    [
                        Extraction(
                            p,
                            i,
                            "located" if v is None else "released" if v else "death",
                            v is not False,
                            v is True,
                        )
                        for i, (p, v) in enumerate(zip(order, vec, strict=True))
                    ],
                    level=7,
                )
            require(tuple(event.values()) == vec, "receipt mismatch")
            own = score(key, event)
            gate = collective(event)
            require(
                own.low == F(vec.count(True), len(order))
                and own.high == 1 - F(vec.count(False), len(order)),
                "disputed unit",
            )
            trial.append(
                {
                    "mission": key,
                    "perPerson": " ".join(
                        "?" if v is None else "1" if v else "0" for v in vec
                    ),
                    "low": own.low,
                    "high": own.high,
                    "allLow": gate[0],
                    "allHigh": gate[1],
                    "rankEligible": False,
                }
            )
    return trial


def results():
    return {
        "patients": patient_table(),
        "travel": schedules(),
        "decisions": scenarios(),
    }


def build(folder=None):
    inputs = sources()
    v = {
        "rankEligible": False,
        "pins": inputs,
        "programs": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), Path(registry.__file__), Path(voyage.__file__))
        },
    }
    if folder is not None:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "external output only",
        )
        folder.mkdir()
        v["tables"] = [save(folder, k, t) for k, t in results().items()]
        (folder / "evidence.json").write_bytes(encode(v))
        return
    prior = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = prior.pop("tables")
    require(prior == v, "wrong version")
    values = results()
    require(len(tables) == len(values), "missing table")
    for (k, rows), (f, n, h) in zip(values.items(), tables, strict=True):
        require(
            f == k + ".csv" and len(rows) == n and h == sha((PUBLIC / f).read_bytes()),
            "missing evidence",
        )
        require(
            registry.data(PUBLIC / f)
            == [{kk: str(x) for kk, x in row.items()} for row in rows],
            "changed results",
        )


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
