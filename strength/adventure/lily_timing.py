"""Paired T17 timings. No guaranteed response time and no price on casualties."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_entry_rates as previous
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_intercept as sim
else:
    import lily_intercept as sim

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-timing-20261227"
WIDE = ("after", "trained", "guided")
SAMPLE = ("after", "inspect", "one", "trained", "three", "guided", "sustained")
PAIRS = (
    ("after", "trained"),
    ("trained", "guided"),
    ("after", "guided"),
    ("after", "inspect"),
    ("after", "one"),
    ("one", "trained"),
    ("trained", "three"),
    ("guided", "sustained"),
    ("three", "sustained"),
)
REF = previous.REF
FIELDS = [
    "n",
    "entered",
    "pre",
    "attempts",
    "casts",
    "guided",
    "injury",
    "wound",
    "wind",
    "active",
    "dead",
    "escape",
    "fallen",
    "local",
    "hpLost",
    "afterEscape",
    "earliest",
    "effort",
    "safe",
    "open",
    "pending",
    "safeFour",
    "allReleased",
    "onlyEarly",
    "lost",
    "equal",
    "more",
    "fewer",
    "moreDeaths",
    "fewerDeaths",
]


def meta():
    previous.verify()
    return {
        "rankEligible": False,
        "prior": sha((previous.PUBLIC / "evidence.json").read_bytes()),
        "sources": sim.check_sources(),
        "unit": "confirmed increments in 48ths, given a window",
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(sim.__file__),
                HERE / "lily_intercept.mjs",
                HERE / "lily_first.mjs",
            )
        },
    }


def check(k, q, prior):
    require(
        k in SAMPLE
        and set(q) == set(FIELDS)
        and all(type(v) is int and v >= 0 for v in q.values()),
        "invalid counters",
    )
    n = q["n"]
    e = q["entered"]
    require(
        n == 4576
        and e == int(prior["entered"]) <= n
        and q["safe"] + q["open"] + q["pending"] == n
        and q["pending"] >= n - e
        and q["safeFour"] <= q["safe"] <= q["local"] <= e
        and q["safeFour"] <= q["allReleased"] <= q["safe"] + q["open"]
        and q["open"] <= q["escape"] <= e
        and q["earliest"] <= min(q["afterEscape"], q["escape"])
        and q["fallen"] <= e
        and q["active"] + q["dead"] <= 4 * e,
        "unjustified arrival",
    )
    bound = 0 if k in ("after", "inspect") else 3 if k in ("three", "sustained") else 1
    failures = q["attempts"] - q["pre"]
    require(
        q["wind"] <= q["pre"] <= min(e, q["attempts"])
        and q["attempts"] <= bound * e
        and (bound != 1 or q["attempts"] == e)
        and q["wound"] <= min(failures, e)
        and failures <= bound * q["wound"]
        and 4 * failures <= q["injury"] <= 24 * failures
        and q["casts"] <= q["guided"] <= min(q["attempts"], bound * q["casts"])
        and (k in ("guided", "sustained") or not q["guided"])
        and (k != "one" or not q["wind"]),
        "missed damage or resource",
    )
    require(
        q["onlyEarly"] <= min(q["pending"] + e - n, q["pre"])
        and 48 * q["safeFour"]
        + 12 * (q["allReleased"] - q["safeFour"])
        + 3 * q["onlyEarly"]
        <= q["equal"]
        <= q["lost"]
        <= 48 * q["safe"] + 12 * q["open"] + 9 * q["onlyEarly"]
        and q["equal"] % 3 == 0
        and q["more"] + q["fewer"] <= e
        and q["moreDeaths"] + q["fewerDeaths"] <= e,
        "release counted twice or safety invented",
    )
    if k == "after":
        require(
            all(
                q[x] == int(prior[y])
                for x, y in (
                    ("safe", "cleared"),
                    ("safeFour", "safe4"),
                    ("open", "open"),
                    ("pending", "pending"),
                    ("lost", "lost"),
                    ("equal", "equal"),
                    ("effort", "effort"),
                )
            )
            and not any(q[x] for x in ("more", "fewer", "moreDeaths", "fewerDeaths")),
            "lost the original encounter",
        )


def read_trials(folder, indices, arms):
    rows = {}
    for p in sorted(folder.glob("*.part")):
        for t in json.loads(p.read_bytes()):
            k = t["i"], t["batch"]
            require(k not in rows and tuple(t["totals"]) == arms, "unknown run")
            rows[k] = t
    require(set(rows) == set(product(indices, (1, 2))), "missing wave")
    return rows


def fourth(row, ref, p):
    # Only the tower clearance was observed here. The fourth subject is
    # processed last and is in the shrine. Leave only her safety unresolved.
    require(
        p in ("lost", "equal") and row["n"] == ref["n"] > 0, "incompatible contrast"
    )
    cost = 3 if p == "lost" else 9
    amount = row[p] - ref[p]
    return F(amount - cost * row["safeFour"], 48 * row["n"]), F(
        amount + cost * ref["safeFour"], 48 * row["n"]
    )


def records(wide, narrow, repeat):
    old = previous.original()
    roster = data(previous.study.former.old.PUBLIC / "choices.csv")
    ids = sim.contact.previous.seats()
    full = read_trials(wide, range(len(roster)), WIDE)
    extra = read_trials(narrow, ids, SAMPLE)
    require(read_trials(repeat, ids, SAMPLE) == extra, "non-reproducible subset")
    matrix = {}
    people = {}
    for i, t in enumerate(roster):
        name = t["identity"], t["variant"]
        require(name not in people, "duplicated roster")
        people[name] = i, t["role"]
        for b in (1, 2):
            first = full[i, b]
            require(first["id"] == [*name, t["role"]], "unknown seat")
            if i in ids:
                fresh = extra[i, b]
                require(
                    fresh["id"] == first["id"]
                    and all(first["totals"][k] == fresh["totals"][k] for k in WIDE)
                    and fresh["totals"]["after"] == fresh["totals"]["inspect"],
                    "mismatched contact or uncharged action",
                )
            else:
                fresh = first
            for k, q in fresh["totals"].items():
                check(k, q, old[*name, b, "ask"])
                matrix[*name, b, k] = Counter(q)
        for k in SAMPLE if i in ids else WIDE:
            total = matrix[*name, 1, k].copy()
            total.update(matrix[*name, 2, k])
            matrix[*name, 0, k] = total
    out = []
    for (who, v, b, k), q in sorted(matrix.items()):
        base = matrix[*REF, b, k]
        item = dict(
            identity=who,
            variant=v,
            role=people[who, v][1],
            wave=b,
            arm=k,
            subset=people[who, v][0] in ids,
            **q,
            rankEligible=False,
        )
        for key, unit in (
            ("lost", 48),
            ("equal", 48),
            ("dead", 4),
            ("pre", 1),
            ("safeFour", 1),
        ):
            item[key + "Ref"] = base[key]
            item[key + "Diff"] = F(q[key] - base[key], unit * q["n"])
        for p in previous.study.POLICIES:
            item[p + "ShrineLow"], item[p + "ShrineHigh"] = fourth(q, base, p)
        out.append(item)
    return people, matrix, out


def tables(wide, narrow, repeat):
    people, mat, rows = records(wide, narrow, repeat)
    prior = data(previous.PUBLIC / "history.csv")
    require(len(prior) == 2259, "undocumented change")
    shifts = []
    order = []
    for a, b in PAIRS:
        selected = [
            n for n in people if n != REF and (*n, 0, a) in mat and (*n, 0, b) in mat
        ]
        for p in previous.study.POLICIES:
            scope = f"5/T17/{a}/{b}/{p}"
            labels = Counter()

            def compare(actor, wave, a=a, b=b, p=p, scope=scope):
                vals = [mat[*key, wave, k] for key in (actor, REF) for k in (a, b)]
                parts = [F(v[p], 48 * v["n"]) for v in vals]
                z = ledger.flow(
                    scope, *actor, people[actor][1], p, "Ref", parts, lambda x: (x, x)
                )
                z["crossed"] = (parts[0] - parts[2]) * (parts[1] - parts[3]) < 0
                for key in (
                    "pre",
                    "onlyEarly",
                    "dead",
                    "fallen",
                    "safeFour",
                    "wind",
                    "injury",
                    "attempts",
                    "effort",
                ):
                    z[key + "Shift"] = vals[1][key] - vals[0][key]
                    z[key + "RefShift"] = vals[3][key] - vals[2][key]
                return z

            for who in selected:
                item = compare(who, 0)
                labels[item["known"]] += 1
                flips = [compare(who, w)["known"] for w in (1, 2)]
                item.update(firstWave=flips[0], secondWave=flips[1])
                shifts.append(item)
            prior.append(
                dict(
                    scope=scope,
                    n=len(selected),
                    **{k: labels[k] for k in ledger.LABELS},
                )
            )
            n, turns, both = previous.study.order(mat, selected, p, a, b)
            order.append(
                {
                    "earlier": a,
                    "later": b,
                    "policy": p,
                    "seats": len(selected),
                    "n": n,
                    "switched": turns,
                    "both": both,
                    "rankEligible": False,
                }
            )
    return {"receipts": rows, "shifts": shifts, "order": order, "history": prior}


SIZES = {
    "receipts.csv.gz": 570 * 3 * 3 + 30 * 3 * 4,
    "shifts.csv.gz": 2 * (569 * 3 + 29 * 6),
    "order.csv": 18,
    "history.csv": 2277,
}


def publish(wide, narrow, repeat, out):
    require(
        len({p.resolve() for p in (wide, narrow, repeat, out)}) == 4
        and not out.exists()
        and all(
            not f.resolve().is_relative_to(ROOT.resolve())
            for f in (wide, narrow, repeat, out)
        ),
        "separate external work directories required",
    )
    m = meta()
    groups = tables(wide, narrow, repeat)
    out.mkdir()
    m["tables"] = [
        save(out, k, rows, compress=k in ("receipts", "shifts"))
        for k, rows in groups.items()
    ]
    require({k: n for k, n, _ in m["tables"]} == SIZES, "incomplete timing panel")
    (out / "evidence.json").write_bytes(encode(m))
    print(SIZES)


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    keys = m.pop("tables")
    require(
        m == meta() and len(keys) == len(SIZES) and {k: n for k, n, h in keys} == SIZES,
        "unknown timing report",
    )
    for k, n, h in keys:
        require(
            sha((PUBLIC / k).read_bytes()) == h and n == len(data(PUBLIC / k)),
            "unverified table",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, wide, narrow, repeat, out = map(Path, sys.argv[1:8])
        n = int(sys.argv[8])
        sim.launch(people, volume, doses, wide, n, list(range(570)), 16, WIDE)
        for path, j in ((narrow, n), (repeat, max(1, n - 1))):
            sim.launch(
                people, volume, doses, path, j, sim.contact.previous.seats(), 16, SAMPLE
            )
        publish(wide, narrow, repeat, out)
