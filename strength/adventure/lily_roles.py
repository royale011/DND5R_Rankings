"""Full careers at T13, plus an action-by-action check at the observed reversals."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as policy
from strength.adventure import lily_timing as stages
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_anonymous as prev
    from . import lily_mind as sim
else:
    import lily_anonymous as prev
    import lily_mind as sim

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-roles-20261227"
SUB = ("Druid", "Fighter", "Monk/Warrior of Mercy/XPHB", "Ref")
INITIAL = sim.ARMS
ADDED = ("old", "mind", *sim.NEW)
ALL = sim.ALL
REF = ("Ref", "")
WIDE = ("team", "team3")
MEASURE = ("lost", "equal")
EXTRA = (
    ("old", "door"),
    ("door", "mind"),
    ("old", "earlier"),
    ("mind", "delegate"),
    ("delegate", "team"),
    ("team", "keep"),
    ("old", "open3"),
    ("open3", "together"),
    ("together", "team3"),
    ("team3", "last"),
    ("open3", "open10"),
    ("team3", "team10"),
)
GROUPS = (("old", "team"), ("team", "team3"))
ADMISSION = (
    "n",
    "entered",
    "found",
    "identity",
    "onlyCover",
    "door",
    "repeated",
    "checks",
    "seconds",
    "tools",
    "forced",
    "atDoor",
    "self",
    "helped",
    "firstTry",
    "prepaid",
    *(p + v for p in sim.PHASES for v in ("Roll", "Spent")),
)
RESULT = (
    "dead",
    "escape",
    "ended",
    "paid",
    "loss",
    "hitDice",
    "first",
    "second",
    "third",
    "fourth",
    "lost",
    "equal",
)


def column(key):
    # The simulator calls Ilmar's identity disclosure count 'identity'.
    # Keep the career's identity separate throughout every public table.
    return "disclosed" if key == "identity" else key


def counters(row):
    renamed = {column(k): v for k, v in row.items()}
    require(len(renamed) == len(row) and "identity" not in renamed, "ambiguous receipt")
    return renamed


def identities():
    roster = data(stages.previous.study.former.old.PUBLIC / "choices.csv")
    group = [i for i, q in enumerate(roster) if q["identity"] in SUB]
    require(len(group) == 4 and len(roster) == 570, "unexpected cohort")
    return roster, group


def check(row, k):
    require(
        set(row) == set(ADMISSION + RESULT)
        and all(type(v) is int and v >= 0 for v in row.values())
        and row["n"] == 4576,
        "incomplete roll counts",
    )
    n = row["n"]
    entered = row["entered"]
    d = row["door"]
    require(
        d == row["tools"] + row["forced"] <= n
        and d >= entered >= row["firstTry"]
        and row["identity"] + row["onlyCover"] <= d
        and row["checks"] * 6 == row["seconds"],
        "missed door",
    )
    cap = (
        10
        if k in ("open10", "team10")
        else 3
        if k in ("together", "reserve", "open3", "team3", "last")
        else 1
    )
    require(
        (
            not row["repeated"] and d == row["checks"] and row["firstTry"] == entered
            if cap == 1
            else row["repeated"] == d - row["firstTry"]
            and d + row["repeated"] <= row["checks"] <= d + (cap - 1) * row["repeated"]
        ),
        "unchecked repeat",
    )
    for p in sim.PHASES:
        rolls = row[p + "Roll"]
        require(
            row[p + "Spent"] <= rolls <= (row["checks"] if p == "door" else n),
            "invented tactical bonus",
        )
        if (
            k in ("open3", "open10", "old")
            or (k == "door" and p != "door")
            or (k == "earlier" and p == "door")
        ):
            require(rolls == 0, "unavailable bonus")
    require(
        row["doorSpent"] == row["self"] + row["helped"] <= min(row["atDoor"], entered)
        and row["atDoor"]
        <= row["prepaid"]
        <= sum(row[p + "Spent"] for p in sim.PHASES if p != "intro"),
        "overdraft after rest",
    )
    count = sum(row[k] for k in ("first", "second", "third", "fourth"))
    require(
        row["fourth"]
        <= row["third"]
        <= row["second"]
        <= row["first"]
        <= row["ended"]
        <= entered
        and row["lost"] == 4 * (8 * row["first"] + count)
        and row["equal"] == 12 * count
        and 4 * (row["paid"] - count) <= row["loss"] <= 24 * (row["paid"] - count),
        "post-intervention totals",
    )


def read_cases(home, other):
    roster, ids = identities()
    out = {}
    for mode in policy.MODES:
        batch = out[mode] = {}
        a = stages.read_trials(home / mode, ids, INITIAL)
        b = stages.read_trials(other / mode, ids, ADDED)
        for (i, w), q in a.items():
            item = b[i, w]
            person = roster[i]
            require(
                q["id"]
                == item["id"]
                == [person["identity"], person["variant"], person["role"]]
                and all(item["totals"][k] == q["totals"][k] for k in ("old", "mind")),
                "unrelated check",
            )
            for k, r in (item["totals"] | q["totals"]).items():
                check(r, k)
                batch[i, w, k] = r
    return out


def combine(home, other, full):
    roster, ids = identities()
    sample = read_cases(home, other)
    earlier = data(prev.PUBLIC / "episodes.csv.gz")
    lookup = {
        (z["mode"], z["identity"], z["variant"], int(z["wave"])): z
        for z in earlier
        if z["choice"] == "observed" and z["wave"] != "0"
    }
    result = {}
    for mode in policy.MODES:
        table = result[mode] = {}
        live = stages.read_trials(full / mode, range(570), WIDE)
        for (i, b), item in live.items():
            user = roster[i]
            name = user["identity"], user["variant"]
            require(item["id"] == [*name, user["role"]], "other group")
            seen = lookup[mode, *name, b]
            old = {
                key: int(seen[key])
                for key in ("n", "entered", *set(RESULT) - {"ended"})
            }
            old["ended"] = old["entered"]
            for k, z in item["totals"].items():
                check(z, k)
                if i in ids:
                    require(z == sample[mode][i, b, k], "duplicate test disagreed")
                table[i, b, k] = z
            a = table[i, b, "team"]
            c = table[i, b, "team3"]
            require(
                all(
                    a[key] == c[key]
                    for key in (
                        "n",
                        "door",
                        "tools",
                        "forced",
                        "identity",
                        "onlyCover",
                        "found",
                        "firstTry",
                        *(p + v for p in sim.PHASES[:-1] for v in ("Spent", "Roll")),
                    )
                )
                and a["entered"] <= c["entered"]
                and a["checks"] <= c["checks"]
                and a["doorSpent"] <= c["doorSpent"],
                "rerolled a successful team",
            )
            if i in ids:
                for k in ALL:
                    table[i, b, k] = sample[mode][i, b, k]
                require(
                    all(table[i, b, "old"][k] == v for k, v in old.items()),
                    "base did not reproduce",
                )
            else:
                table[i, b, "old"] = old
        for i, b, k in list(table):
            if b == 1:
                q = Counter(table[i, b, k])
                q.update(table[i, 2, k])
                table[i, 0, k] = q
    for key, t in result["square"].items():
        alt = result["alternating"][key]
        require(
            all(t[n] == alt[n] for n in ADMISSION if n in t),
            "entry depended on later geometry",
        )
    return roster, ids, result


def tables(home, other, full):
    roster, ids, tab = combine(home, other, full)
    rows = []
    log = data(prev.PUBLIC / "history.csv")
    change = []
    weight = []
    tested = []
    require(len(log) == 2393, "missing prior")
    ref = next(i for i, t in enumerate(roster) if t["identity"] == "Ref")
    for mode, t in tab.items():
        for (i, b, k), z in sorted(t.items()):
            a = roster[i]
            r = t[ref, b, k]
            fields = {
                "mode": mode,
                "identity": a["identity"],
                "variant": a["variant"],
                "role": a["role"],
                "batch": b,
                "style": k,
                "rankEligible": False,
            }
            if k != "old" or i in ids:
                row = dict(**fields, **counters(z))
                for p in MEASURE:
                    row[p + "Net"] = F(z[p] - r[p], 48 * z["n"])
                rows.append(row)
            if i == ref or b or k not in ("old", *WIDE):
                continue
            diff = [z[p] - r[p] for p in ("first", "second", "third", "fourth")]
            rest = sum(diff[1:])
            # Vary only the first person's share. The other three divide
            # the balance. A crossover outside [0,1] is not attainable.
            a0 = diff[0]
            zero = F(-rest, 3 * a0 - rest) if 3 * a0 != rest else None

            def sign(w, t=t, i=i, k=k):
                u = t[i, w, k]
                v = t[ref, w, k]
                return (u["lost"] - v["lost"]) * (u["equal"] - v["equal"]) < 0

            weight.append(
                {
                    **fields,
                    "falthrax": a0,
                    "gorba": diff[1],
                    "glitter": diff[2],
                    "sylvarie": diff[3],
                    "breakEven": zero if zero is not None and 0 <= zero <= 1 else "",
                    "lost": F(z["lost"] - r["lost"], 48 * z["n"]),
                    "equal": F(z["equal"] - r["equal"], 48 * z["n"]),
                    "lostBeforeExit": F(
                        z["lost"] - r["lost"] - 3 * diff[3], 48 * z["n"]
                    ),
                    "equalBeforeExit": F(
                        z["equal"] - r["equal"] - 9 * diff[3], 48 * z["n"]
                    ),
                    "changed": sign(0),
                    "both": all(sign(b) for b in (0, 1, 2)),
                }
            )
        for a, b in GROUPS + EXTRA:
            selected = range(len(roster)) if (a, b) in GROUPS else ids
            for p in MEASURE:
                labels = Counter()
                scope = f"5/choice/{mode}/{a}/{b}/{p}"
                for i in selected:
                    if i == ref:
                        continue
                    name = roster[i]
                    values = [t[j, 0, style] for j in (i, ref) for style in (a, b)]
                    points = [F(z[p], 48 * z["n"]) for z in values]
                    d = ledger.flow(
                        scope,
                        name["identity"],
                        name["variant"],
                        name["role"],
                        p,
                        "Ref",
                        points,
                        lambda s: (s, s),
                    )
                    d["crossed"] = (points[0] - points[2]) * (points[1] - points[3]) < 0
                    for key in (
                        "entered",
                        "first",
                        "fourth",
                        "dead",
                        "hitDice",
                        "loss",
                    ):
                        d[key + "Shift"] = values[1][key] - values[0][key]
                        d[key + "RefShift"] = values[3][key] - values[2][key]
                    labels[d["known"]] += 1
                    change.append(d)
                log.append(
                    dict(
                        scope=scope,
                        n=len(selected) - 1,
                        **{s: labels[s] for s in ledger.LABELS},
                    )
                )
        for k in ALL:
            for i in ids:
                q = t[i, 0, k]
                r = t[ref, 0, k]
                if i == ref:
                    continue
                tested.append(
                    {
                        "mode": mode,
                        "style": k,
                        "identity": roster[i]["identity"],
                        "rankEligible": False,
                        **{
                            n + "More": q[n] - r[n]
                            for n in (
                                "entered",
                                "first",
                                "fourth",
                                "dead",
                                "doorSpent",
                                "helped",
                                "prepaid",
                                "self",
                                "hitDice",
                            )
                        },
                        **{
                            f"{p}{b}": F(
                                t[i, b, k][p] - t[ref, b, k][p], 48 * t[i, b, k]["n"]
                            )
                            for p in MEASURE
                            for b in (0, 1, 2)
                        },
                    }
                )
    return {
        "dispatch": rows,
        "direct": tested,
        "effects": change,
        "weight": weight,
        "history": log,
    }


def metadata():
    prev.verify()
    return {
        "rankEligible": False,
        "prior": sha((prev.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(sim.__file__),
                HERE / "lily_mind.mjs",
                HERE / "lily_fighter.mjs",
            )
        },
    }


SIZES = {
    "dispatch.csv.gz": (570 * 2 + 4 * 12) * 6,
    "direct.csv": 84,
    "effects.csv.gz": (569 * 2 + 3 * 12) * 4,
    "weight.csv.gz": 569 * 6,
    "history.csv": 2449,
}


def save_all(home, other, full, out):
    require(
        not out.exists()
        and len({p.resolve() for p in (home, other, full, out)}) == 4
        and not any(
            p.resolve().is_relative_to(ROOT.resolve()) for p in (home, other, full, out)
        ),
        "external runs",
    )
    results = tables(home, other, full)
    m = metadata()
    out.mkdir()
    m["tables"] = [
        save(out, k, z, compress=k not in ("history", "direct"))
        for k, z in results.items()
    ]
    require({k: n for k, n, h in m["tables"]} == SIZES, "missing outcomes")
    (out / "evidence.json").write_bytes(encode(m))
    print(SIZES)


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    keys = m.pop("tables")
    require(
        m == metadata()
        and len(keys) == len(SIZES)
        and {k: n for k, n, h in keys} == SIZES,
        "unverified dispatch",
    )
    for k, n, h in keys:
        require(
            len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
            "unrecognized table",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, home, other, full, out = map(Path, sys.argv[1:8])
        n = int(sys.argv[8])
        roster, ids = identities()
        sim.run(people, volume, doses, home, min(n, 4), ids, arms=INITIAL)
        sim.run(people, volume, doses, other, min(n, 4), ids, arms=ADDED)
        sim.run(people, volume, doses, full, n, list(range(570)), arms=WIDE)
        save_all(home, other, full, out)
