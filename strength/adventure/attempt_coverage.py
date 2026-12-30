"""Locate old observations needing a replay. Never infer a terminal event from a count."""

import json
from collections import Counter, defaultdict
from fractions import Fraction as F

from . import attempt_score as scoring
from . import frontier_town_report as town
from . import survival_census as census
from . import survival_report as gate
from . import table_report as agency
from .corridor_report import csv
from .field_profiles import require
from .joined_limits import catalogue, rows
from .live_pilot import sha


def screen():
    """Reconcile each 32-run packet with the previous day, team and batch.
    Keep all four level-specific 4E questions separate in the new view."""
    parent = census.PUBLIC

    def read(name):
        return (json.loads(b) for b in (parent / name).read_bytes().splitlines())

    states = list(read("terminal.jsonl"))
    for v in states:
        census.checked_side(v)
    old = rows(parent / "days.csv")
    observed = defaultdict(Counter)
    rollup = defaultdict(Counter)
    seen = set()
    for who, variant, level, *_, keys in read("profiles.jsonl"):
        require(
            (who, variant, level) not in seen
            and type(level) is int
            and 1 <= level <= 20
            and len(keys) == 40
            and all(type(i) is int and 0 <= i < len(states) for i in keys),
            "unknown screening packet",
        )
        seen.add((who, variant, level))
        tier = 1 + (level >= 5) + (level >= 11) + (level >= 17)
        for i, k in enumerate(keys):
            n = i // 2
            card = census.score.CARDS[(tier - 1) * 5 + n // 4]
            target = card if card != "4E" else f"4E.{level}"
            seat = ("candidate", "reference")[i % 2]
            party = ("mixed", "bard")[n // 2 % 2]
            batch = n % 2 + 1
            state = states[k]
            rollup[card, party, batch, seat].update(
                pairs=census.N,
                noneActive=state[12],
                allDead=state[13],
                invalid=state[7],
                down=state[6],
                stable=state[5],
            )
            observed[target, seat].update(
                appearances=census.N,
                noneActive=state[12],
                allDead=state[13],
                noActorWithSurvivor=state[12] - state[13],
                unknownMembers=state[7],
                downMembers=state[6],
            )
    require(
        len(seen) == 11260 and {t for t, _ in observed} == set(scoring.TARGETS),
        "missing question",
    )
    for row in old:
        v = rollup.pop((row["day"], row["party"], int(row["batch"]), row["seat"]))
        require(
            all(int(row[k]) == x for k, x in v.items()), "source day count mismatch"
        )
    require(not rollup and len(observed) == 2 * len(scoring.TARGETS), "missing control")
    return csv(
        [dict(card=k, seat=s, **stats) for (k, s), stats in sorted(observed.items())]
    )


def town_checks():
    """This local record stops the clock on its own conditions. Civilians
    act independently. Preserve both endpoints even if all four PCs died."""
    _versions, _hist, episodes = town.archive.restore(town.PUBLIC, "2A")
    result = Counter()
    for entry in episodes:
        q = entry["input"]
        r = entry["observation"]
        intervals, code, _inside = town.bounds(q, r)
        names = tuple(t[0] for t in r["loc"])
        members = []
        for (n, _, hp, dead, stable, *_), (uid, _, _, zone) in zip(
            r["end"], r["loc"], strict=True
        ):
            require(uid == n, "wrong person in town")
            safe = (
                zone == "south-safe"
                and not r["alive"]
                and bool(hp or stable)
                and not dead
            )
            members.append(scoring.Member(n, zone, hp, dead, stable, bool(hp), safe))
        state = scoring.Checkpoint(
            r["now"],
            names,
            tuple(members),
            None,
            None,
            None,
            None,
            None,
            None if r["finished"] and not r["gap"] else "town-clock",
        )
        goals = {}
        for name, key, den in (
            ("residents", "evacuations", 8),
            ("message", "approach", 1),
            ("relic", "relic", 1),
        ):
            a, b = intervals[name]
            goals[key] = scoring.Goal(F(a, den), F(b, den), False)
        award = scoring.decide("2A", goals, state)
        require(
            award.attempt == award.extended
            and award.survival == tuple(x * 25 for x in intervals["secure"]),
            "lost civilian or unobserved member",
        )
        result.update(
            records=1,
            deadParty=code == "DDDD",
            unresolved=award.settled is None,
            civilianGap=goals["evacuations"].low != goals["evacuations"].high,
            deadPartyOpen=code == "DDDD" and award.settled is None,
        )
    return result


def door_checks():
    """The unchosen retreat may have proof, but no unchosen rescue or expenditure."""
    stats = Counter()
    for row in rows(agency.PUBLIC / "cases.csv"):
        read = lambda k, row=row: int(row[k])
        actual, possible = read("crossed"), read("access")
        require(
            actual <= possible
            and (possible > actual) == (row["evidence"] in ("stay", "leave")),
            "mismatched escape",
        )
        locked = F(85, 2) * read("workshop") + 15 * read("mage")
        require(
            all(
                locked + F(85, 2) * n == F(row[k])
                for n, k in ((actual, "delivered"), (possible, "verified"))
            ),
            "changed escape credit",
        )
        crew = row["crew"]
        require(
            int(row["lifeLow"]) == 25 * sum(c in "AH" for c in crew)
            and int(row["lifeHigh"]) == 25 * (4 - crew.count("D")),
            "unknown member given an outcome",
        )
        stats.update(
            records=1,
            provedAlternative=possible > actual,
            stillUnknown="U" in crew,
            noActiveWithUnknown="U" in crew and "A" not in crew,
        )
    return stats


def gate_checks():
    stats = Counter()
    for row in rows(gate.PUBLIC / "custody.csv"):
        low, high = (F(row[k]) for k in ("taskHalvesLow", "taskHalvesHigh"))
        outside = int(row["outsideHelp"])
        require(
            0 <= low <= high <= 2
            and (not outside or low <= 1)
            and 25 * int(row["outside"]) == F(row["survivalLow"])
            and 25 * int(row["observedAlive"]) == F(row["survivalHigh"]),
            "unknown return credited",
        )
        stats.update(
            records=1,
            observedOnly=row["reason"] == "observation-ended",
            open=low != high,
            externalAssistance=bool(outside),
            held=int(row["held"]) > 0,
        )
    return stats


def render():
    paths = (census.PUBLIC, town.PUBLIC, gate.PUBLIC, agency.PUBLIC)
    # The full source reports have separate replay tests. Bind the exact
    # observations used for this cross-check, including CSV-only archives.
    pins = {}
    for path, names in zip(
        paths,
        (
            ("profiles.jsonl", "terminal.jsonl", "days.csv"),
            ("cases.csv",),
            ("custody.csv",),
            ("cases.csv",),
        ),
        strict=True,
    ):
        pins[path.name] = {
            n: sha((path / n).read_bytes()) for n in ("summary.json", *names)
        }
    for path in (town.PUBLIC, agency.PUBLIC):
        require(catalogue(path)["rankEligible"] is False, "invalid cross-check inputs")
    return screen(), {
        "inputs": pins,
        "town": town_checks(),
        "gate": gate_checks(),
        "door": door_checks(),
    }
