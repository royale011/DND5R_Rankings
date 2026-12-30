"""Belief, disclosure, usable assistance, and the receipts after intervention.
Same seeds as the T7 study. No presumed social-style probabilities.
"""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_meeting as former
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_contact as sim
else:
    import lily_contact as sim

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-belief-20261227"
REF = ("Ref", "")
FULL = ("heard", "ask", "backed")
SAMPLE = FULL + ("noSource", "spring")
POLICIES = ("lost", "equal")
STEPS = (
    "first",
    "found",
    "contact",
    "witness",
    "ilmar",
    "recognized",
    "appeal",
    "appealWon",
    "offered",
    "limited",
    "diversion",
    "solo",
    "soloEntered",
    "entered",
    "tools",
    "elapsed",
    "pending",
    "effort",
    "spent",
    "later",
    "limitedEntered",
    "limitedFour",
)


def meta():
    former.run()
    return {
        "rankEligible": False,
        "source": sim.verify(),
        "previous": sha((former.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(sim.__file__),
                HERE / "lily_belief.mjs",
                HERE / "lily_contact.mjs",
            )
        },
        "units": "conditional-before-unresolved-branches",
    }


def check(c, arm, n):
    require(
        c["n"] == n and all(type(c[k]) is int and c[k] >= 0 for k in STEPS),
        "invalid counts",
    )
    require(
        0 <= c["first"] <= c["ilmar"] <= c["contact"] <= n
        and c["ilmar"] == c["recognized"]
        and c["contact"]
        == c["first"] + c["found"] + (n - c["first"] if arm == "spring" else 0),
        "extra information",
    )
    require(
        c["witness"] + c["appealWon"] == c["limited"]
        and not c["limitedFour"]
        and c["offered"] == c["diversion"] == c["limited"] + c["ilmar"]
        and c["limitedEntered"] <= c["limited"]
        and c["solo"] == n - c["offered"]
        and c["soloEntered"] <= min(c["solo"], c["tools"], c["entered"])
        and c["limitedEntered"] <= c["entered"] - c["soloEntered"] <= c["offered"],
        "unearned access",
    )
    counts = c["reasons"]
    require(
        set(counts) <= {"witness", "uncertain", "no-offer", "trusted", "appeal"}
        and sum(counts.values()) == n
        and counts.get("witness", 0) == c["witness"]
        and counts.get("appeal", 0) == c["appealWon"]
        and counts.get("trusted", 0) == c["ilmar"],
        "unexplained belief",
    )
    require(
        c["appealWon"] <= c["appeal"]
        and c["appeal"]
        == (c["contact"] - c["ilmar"] if arm in ("ask", "noSource", "spring") else 0)
        and c["witness"] == (c["contact"] - c["ilmar"] if arm == "backed" else 0)
        and (arm != "noSource" or c["ilmar"] == c["first"]),
        "invented request",
    )
    require(
        all(
            len(c[k]) == 5 and all(type(v) is int and v >= 0 for v in c[k])
            for k in ("safe", "open")
        )
        and sum(c["safe"]) + sum(c["open"]) == n - c["pending"] <= c["entered"] <= n
        and c["safe"][4] + c["open"][4] <= c["ilmar"],
        "impossible beneficiaries",
    )


def inputs(folder, sample):
    names = data(former.old.PUBLIC / "choices.csv")
    ids = former.seats() if sample else list(range(len(names)))
    arms = SAMPLE if sample else FULL
    require(
        json.loads((folder / "conditions.json").read_bytes())
        == {
            "ids": ids,
            "policies": list(arms),
            "reps": 16,
            "scope": "sample" if sample else "full",
        }
        and (folder / "scene/lily_belief.mjs").read_bytes()
        == (HERE / "lily_belief.mjs").read_bytes(),
        "wrong conditions",
    )
    history = {}
    for path in sorted(folder.glob("*.part")):
        for t in json.loads(path.read_bytes()):
            i, b = t["i"], t["batch"]
            require(
                i in ids
                and b in (1, 2)
                and (i, b) not in history
                and tuple(t["results"]) == arms
                and [names[i][k] for k in ("identity", "variant", "role")] == t["id"],
                "incomplete roster",
            )
            row = t["results"]
            for name, c in row.items():
                check(c, name, 4576)
            for k in ("first", "found", "contact", "ilmar", "recognized"):
                require(
                    len({row[q][k] for q in FULL}) == 1,
                    "extra trust or private knowledge",
                )
            require(
                row["heard"]["diversion"]
                <= row["ask"]["diversion"]
                <= row["backed"]["diversion"]
                and row["heard"]["soloEntered"]
                >= row["ask"]["soloEntered"]
                >= row["backed"]["soloEntered"],
                "unpaired offer or lost self-entry",
            )
            history[i, b] = row
    require(len(history) == 2 * len(ids), "missing cohort")
    return history


def collect(full, extra):
    regular = inputs(full, False)
    sub = inputs(extra, True)
    for key, arms in sub.items():
        require(all(regular[key][a] == arms[a] for a in FULL), "different replay")
        regular[key].update(arms)
    names = data(former.old.PUBLIC / "choices.csv")
    previous = {
        (t["identity"], t["variant"], int(t["wave"]), t["policy"], t["method"]): t
        for t in data(former.PUBLIC / "results.csv.gz")
        if t["fourth"] == "False"
    }
    scores = {}
    rows = []
    origins = {}
    for i, reg in enumerate(names):
        name, var, role = (reg[j] for j in ("identity", "variant", "role"))
        origins[name, var] = role
        for arm in regular[i, 1]:
            for b in (1, 2, 0):
                waves = [regular[i, j][arm] for j in ((b,) if b else (1, 2))]
                v = {k: sum(q[k] for q in waves) for k in ("n", *STEPS)}
                for key in ("open", "safe"):
                    v[key] = [sum(q[key][i] for q in waves) for i in range(5)]
                prices = {p: former.old.count(v, p) for p in POLICIES}
                # Exact scores of the same earlier exposed cohorts, without
                # consuming actions on a fourth, unidentified person.
                if (i, 1) in sub and arm in ("heard", "backed"):
                    for p in POLICIES:
                        old = previous[
                            name,
                            var,
                            b,
                            p,
                            "adviseTools" if arm == "heard" else "privateTools",
                        ]
                        for x, y in (
                            ("first", "met"),
                            ("ilmar", "agreement"),
                            ("found", "lead"),
                            ("entered", "entered"),
                            ("soloEntered", "solo"),
                            ("limited", "limited"),
                            ("pending", "waiting"),
                        ):
                            require(v[x] == int(old[y]), "older result differs: " + x)
                        require(prices[p] == int(old["units"]), "award drift")
                hits = sum(v["safe"])
                early = sum(v["open"])
                scores[name, var, b, arm] = prices
                rows.append(
                    dict(
                        identity=name,
                        variant=var,
                        role=role,
                        arm=arm,
                        wave=b,
                        **{k: v[k] for k in ("n", *STEPS)},
                        cleared=hits,
                        open=early,
                        safe4=v["safe"][4],
                        open4=v["open"][4],
                        safeCounts=" ".join(map(str, v["safe"])),
                        openCounts=" ".join(map(str, v["open"])),
                        **prices,
                        rankEligible=False,
                    )
                )
    for row in rows:
        base = scores[*REF, row["wave"], row["arm"]]
        for p in POLICIES:
            row[p + "Ref"] = base[p]
            row[p + "Net"] = float(F(row[p] - base[p], row["n"] * 48))
    return scores, rows, origins


def order(scores, roster, p, a, b):
    def gap(team, w, t):
        return scores[*team, w, t][p]

    pairs = turns = both = 0
    for x, y in combinations(roster, 2):
        if x[0] == y[0]:
            continue
        pairs += 1
        first = gap(x, 0, a) - gap(y, 0, a)
        second = gap(x, 0, b) - gap(y, 0, b)
        if first * second >= 0:
            continue
        turns += 1
        if all(
            (gap(x, w, a) - gap(y, w, a)) * first > 0
            and (gap(x, w, b) - gap(y, w, b)) * second > 0
            for w in (1, 2)
        ):
            both += 1
    return pairs, turns, both


def tables(full, extra):
    scores, panel, roster = collect(full, extra)
    history = data(former.PUBLIC / "history.csv")
    require(len(history) == 2237, "previous direction ledger")
    changes = []
    order_rows = []
    for before, after in (
        ("heard", "ask"),
        ("ask", "backed"),
        ("heard", "backed"),
        ("ask", "noSource"),
        ("ask", "spring"),
    ):
        names = [k for k in roster if k != REF and (*k, 0, after) in scores]
        size = 569 if after in FULL else 29
        require(len(names) == size, "wrong coverage")
        for p in POLICIES:
            code = f"5/trust/{before}/{after}/{p}"
            signs = Counter()
            for who in names:
                values = [
                    F(scores[*k, 0, m][p], 48 * 9152)
                    for k in (who, REF)
                    for m in (before, after)
                ]
                t = ledger.flow(
                    code, *who, roster[who], p, "Ref", values, lambda z: (z, z)
                )
                t["flip"] = (values[0] - values[2]) * (values[1] - values[3]) < 0
                changes.append(t)
                signs[t["known"]] += 1
            history.append(
                dict(scope=code, n=size, **{k: signs[k] for k in ledger.LABELS})
            )
            pairs, turns, both = order(scores, names, p, before, after)
            require(pairs == (161595 if size == 569 else 405), "ineligible pair")
            order_rows.append(
                {
                    "policy": p,
                    "earlier": before,
                    "later": after,
                    "compared": pairs,
                    "changed": turns,
                    "both": both,
                    "rankEligible": False,
                }
            )
    return {
        "visits": panel,
        "order": order_rows,
        "changes": changes,
        "history": history,
    }


def publish(full, extra, out):
    require(
        not out.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve()) for q in (out, full, extra)
        ),
        "external only",
    )
    state = meta()
    groups = tables(full, extra)
    out.mkdir()
    state["tables"] = [
        save(out, k, t, compress=k in ("visits", "changes")) for k, t in groups.items()
    ]
    (out / "evidence.json").write_bytes(encode(state))
    print([(k, len(v)) for k, v in groups.items()])


def verify():
    saved = json.loads((PUBLIC / "evidence.json").read_bytes())
    checks = saved.pop("tables")
    require(saved == meta(), "protocol changed")
    for (name, n, h), (f, m) in zip(
        checks,
        (
            ("visits.csv.gz", 5310),
            ("order.csv", 10),
            ("changes.csv.gz", 3530),
            ("history.csv", 2247),
        ),
        strict=True,
    ):
        require(
            name == f
            and n == m == len(data(PUBLIC / f))
            and sha((PUBLIC / f).read_bytes()) == h,
            "wrong output",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        p, v, s, work, out = map(Path, sys.argv[1:6])
        n = int(sys.argv[6])
        sim.launch(p, v, s, work / "full", n, scope="full", policies=list(FULL))
        sim.launch(p, v, s, work / "control", n, scope="sample")
        publish(work / "full", work / "control", out)
