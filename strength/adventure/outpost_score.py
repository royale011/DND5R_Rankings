"""Separate access, credible local withdrawal, rendezvous and original-route costs."""

from collections import Counter
from fractions import Fraction as F

from . import outpost_entry as door
from . import outpost_trials as drive
from .decision_trials import table
from .field_profiles import require


def bounds(tag):
    require(len(tag) == 3 and set(tag) <= {"Y", "-", "?"}, "unclassified outcome")
    return tuple(
        sum(w for a, w in zip(tag, (85, 85, 30), strict=True) if a in valid)
        for valid in ("Y", "Y?")
    )


def masks(b):
    if "post" not in b:
        return "???", "???", "???"
    goal = b["goal"]
    w = b["withdrawal"]
    groups = {v["id"] for v in w["arrivals"] if v["at"] < w["deadline"]}
    require(w["all"] == (len(groups) == 4), "not all there")
    healthy = all(not dead and (hp > 0 or stable) for hp, dead, stable in goal["team"])
    # Reaching the corner is a measured fact. No credit for a safe
    # withdrawal on a trajectory that stops with an active pursuer.
    reached = w["all"] and healthy
    active = goal["mageFree"]
    exit_mark = "-" if not reached else "?" if active else "Y"
    meet = b["post"]["meeting"]
    stress = (
        exit_mark
        if meet is not None and meet - b["epoch"] < b["withdrawal"]["deadline"]
        else "-"
    )

    def pack(e):
        return ("Y" if goal["disabled"] else "-") + e + ("-" if active else "Y")

    return pack(exit_mark), pack(stress), pack("Y" if reached else "-")


def entry(b, addon=None):
    p = b["prefix"]
    masks0 = masks(b)
    out = Counter(
        attempts=len(p["hide"]),
        arrows=len(p["shots"]),
        admissionSeconds=p["at"],
        web=int("web" in p),
    )
    out["invisibility"] = 1 + int("screen" in p)
    out["reached"] = int("post" in b)
    out["brief"] = int(p["reason"] in ("not-ready", "south-not-ready"))
    out["skulls"] = int(p["reason"] == "alert")
    out["guards"] = int(p["reason"].startswith("guards-"))
    if "post" in b:
        actual = addon if addon is not None else b
        require(
            masks(actual) == masks0, "later remedial action changed earlier objectives"
        )
        meet = actual["post"]["meeting"]
        out.update(
            pillar=int(b["goal"]["disabled"]),
            body=int(not b["goal"]["mageFree"]),
            crossed=int(b["withdrawal"]["all"]),
            certified=int(masks0[0][1] == "Y"),
            exposed=int(masks0[0][1] == "?"),
            met5=int(
                meet is not None and meet - b["epoch"] < b["withdrawal"]["deadline"]
            ),
            met=int(meet is not None),
            confirmed5=int(masks0[1][1] == "Y"),
            activeBody=int(b["freedom"]["reason"] == "awake"),
            inShell=int(b["freedom"]["reason"] == "still-in-shell"),
            firstStrike=sum(
                e["round"] == 0 and e["type"] == "vessel-test" and e["asleep"]
                for e in b["effects"]
            ),
            doors=sum(r[-1] == "Dimension Door" for r in actual["afterPaid"]),
            cures=sum(r[-1] == "Cure Wounds" for r in actual["afterPaid"]),
            third=sum(r[3] == "back" for r in actual["post"]["spent"]),
            spentPost=sum(r[3] for r in actual["afterPaid"]),
            selfDead=int(actual["final"][1][3]),
            peersDead=sum(int(a[3]) for i, a in enumerate(actual["final"]) if i != 1),
            down=sum(not a[2] and not a[3] for a in actual["final"]),
            dispel=sum(o[3] == "dispel-pillar" for o in b["orders"]),
            warlockAttempts=sum(
                o[3] == "dispel-pillar" and o[1] == "warlock" for o in b["orders"]
            ),
            warlockLeft=b["end"][2][7][4],
            atMeeting=0 if meet is None else meet - b["epoch"],
        )
    return masks0, out


FIELDS = (
    "reached",
    "brief",
    "skulls",
    "guards",
    "attempts",
    "admissionSeconds",
    "arrows",
    "invisibility",
    "web",
    "pillar",
    "body",
    "crossed",
    "certified",
    "exposed",
    "activeBody",
    "inShell",
    "met5",
    "confirmed5",
    "met",
    "atMeeting",
    "doors",
    "third",
    "cures",
    "spentPost",
    "selfDead",
    "peersDead",
    "down",
    "dispel",
    "warlockAttempts",
    "warlockLeft",
    "firstStrike",
)
GOALS = ("local", "rally", "boundary")


def summaries(data, primary):
    headings = ["batch", "grid", "class", "order", "plan", "approach"]
    combined = [
        [*headings, "n", *FIELDS, *[k + u for k in GOALS for u in ("Low", "High")]]
    ]
    cases = [[*headings, "panel", "seed", *GOALS, *FIELDS]]
    pairs = [[*headings, "panel", "seed", "measure", "goals", "refGoals"]]
    gaps = [
        [
            *headings,
            "measure",
            "n",
            "low",
            "high",
            "candidate",
            "reference",
            "sameObjectives",
            "bothCertain",
            "ownDeathsChange",
            "otherDeathsChange",
        ]
    ]

    def mean(rows):
        return [float(F(sum(v), 2 * len(rows))) for v in zip(*rows, strict=True)]

    for key, by_seed in sorted(data.items()):
        category, grid, who, order, plan, arm = key
        total = Counter()
        for seed, (marks, metrics) in by_seed.items():
            total.update(metrics)
            panel = next(
                i + 1
                for i, n in enumerate(
                    drive.STARTS if category == "route" else door.STARTS
                )
                if n <= seed < n + drive.N
            )
            cases.append([*key, panel, seed, *marks, *[metrics[k] for k in FIELDS]])
        require(len(by_seed) == 2 * drive.N, "lost denominator")
        combined.append(
            [
                *key,
                len(by_seed),
                *[total[k] for k in FIELDS],
                *mean(
                    [
                        sum((bounds(k) for k in marks), ())
                        for marks, _ in by_seed.values()
                    ]
                ),
            ]
        )
        if who == "Ref":
            continue
        other = data[category, grid, "Ref", order, plan, arm]
        require(by_seed.keys() == other.keys(), "missing pairing")
        for j, name in enumerate(GOALS):
            changes = []
            same = both = own = rest = 0
            for seed, (facts, episodes) in by_seed.items():
                theirs, basis = other[seed]
                tag = facts[j]
                ref = theirs[j]
                a, b = bounds(tag)
                c, d = bounds(ref)
                panel = next(
                    i + 1
                    for i, n in enumerate(
                        drive.STARTS if category == "route" else door.STARTS
                    )
                    if n <= seed < n + drive.N
                )
                pairs.append([*key, panel, seed, name, tag, ref])
                changes.append((a - d, b - c, a, c))
                both += a == b and c == d
                same += a == b and c == d and tag == ref
                own += episodes["selfDead"] - basis["selfDead"]
                rest += episodes["peersDead"] - basis["peersDead"]
            gaps.append(
                [*key, name, len(changes), *mean(changes), same, both, own, rest]
            )
    return {
        "teams.csv": table(combined),
        "pairs.csv": table(pairs),
        "openings.csv": table(cases),
        "net.csv": table(gaps),
    }


def matched(data):
    rows = [
        [
            "grid",
            "class",
            "panel",
            "old",
            "new",
            "n",
            "pillar",
            "body",
            "certified",
            "exposed",
            "met5",
            "deaths",
            "rallyDoors",
            "mismatch",
        ]
    ]
    for key, cases in sorted(data.items()):
        tag, g, who, _, base, _ = key
        if tag != "door" or base != "inside":
            continue
        for plan in ("now", "one", "two", "after"):
            peer = data[tag, g, who, "late", plan, "normal"]
            for i, start in enumerate(door.STARTS, 1):
                chosen = [(cases[k], peer[k]) for k in range(start, start + drive.N)]

                def change(field, chosen=chosen):
                    return sum(y[1][field] - x[1][field] for x, y in chosen)

                rows.append(
                    [
                        g,
                        who,
                        i,
                        base,
                        plan,
                        len(chosen),
                        *[
                            change(k)
                            for k in ("pillar", "body", "certified", "exposed", "met5")
                        ],
                        change("selfDead") + change("peersDead"),
                        change("doors"),
                        sum(x[0][0] != y[0][0] for x, y in chosen),
                    ]
                )
    return table(rows)


def fixed_clock(b, result):
    """Re-read the actual two-turn wait at +42. No extra moves, spell or time refund."""
    require(
        b["q"]["gate"] == "two"
        and b["withdrawal"]["deadline"] == 30
        and b["at"] < 30
        and b["withdrawal"]["all"]
        and not b["end"][0][3],
        "not a completed early exit",
    )
    (local, pressure, physical), raw = result
    require(
        local[1] in "Y?" and physical[1] == "Y" and raw["met"] == 1,
        "need the actual rejoin clock",
    )
    elapsed = b["post"]["meeting"] - b["epoch"]
    require(
        elapsed == raw["atMeeting"] and raw["met5"] == int(elapsed < 30), "clock mix"
    )
    new = raw.copy()
    new["met5"] = int(elapsed < 42)
    new["confirmed5"] = int(elapsed < 42 and local[1] == "Y")
    return (local, local if elapsed < 42 else pressure, physical), new
