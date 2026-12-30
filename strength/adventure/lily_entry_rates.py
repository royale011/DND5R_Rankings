"""Exact mass per T13 roll within a paired open branch, with matched continuations."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_consent as study
    from . import lily_door as gate
else:
    import lily_consent as study
    import lily_door as gate

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-door-20261227"
SCALE = 400
REF = study.REF


def metadata():
    study.verify()
    return {
        "rankEligible": False,
        "prior": sha((study.PUBLIC / "evidence.json").read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), Path(gate.__file__), HERE / "lily_gate.mjs")
        },
    }


def trials(folder):
    out = {}
    for path in sorted(folder.glob("*.part")):
        for v in json.loads(path.read_bytes()):
            k = v["i"], v["batch"]
            require(
                k not in out and k[1] in (1, 2) and tuple(v["totals"]) == study.FULL,
                "other trial or duplicate",
            )
            out[k] = v
    return out


def permitted(roll, bonus, aid, dc):
    require(type(bonus) is int and type(aid) is bool, "unknown check")
    return ((max(roll) if aid else roll[0]) + bonus) >= dc


def chance(bonus, helped, dc=15):
    return sum(permitted(d, bonus, helped, dc) for d in product(range(1, 21), repeat=2))


def read_orders(block):
    result = {}
    for k, by in block.items():
        opener, a, loud, b, same = json.loads(k)
        require(
            type(same) is bool
            and tuple(by) == study.FULL
            and all(type(v) is int and v >= 0 for v in by.values()),
            "wrong pair",
        )
        # Check on authoring-time expected d20 values. The alternative
        # is selected before the actual DC or next die is visible.
        require(400 * opener + 1330 * a < 400 * loud + 1330 * b, "wrong tie break")
        result[k] = dict(
            tool=opener,
            toolHelp=a,
            force=loud,
            forceHelp=b,
            same=same,
            **{
                f"{name}{dc}": chance(bonus, h, dc)
                for name, bonus, h in (("tool", opener, a), ("force", loud, b))
                for dc in (10, 15, 20)
            },
        )
    return result


def original():
    return {
        (t["identity"], t["variant"], int(t["wave"]), t["arm"]): t
        for t in data(study.PUBLIC / "visits.csv.gz")
        if t["arm"] in study.FULL
    }


def check_subset(roster, first):
    required = set(study.former.seats())
    for i, user in enumerate(roster):
        for b in (1, 2):
            v = [
                int(first[user["identity"], user["variant"], b, s]["entered"])
                for s in study.FULL
            ]
            if not v[0] <= v[1] <= v[2]:
                required.add(i)
    return sorted(required)


def records(work, check):
    full = trials(work)
    replica = trials(check)
    roster = data(study.former.old.PUBLIC / "choices.csv")
    first = original()
    ids = check_subset(roster, first)
    require(
        set(replica) == set(product(ids, (1, 2)))
        and len(full) == 1140
        and all(full[k] == row for k, row in replica.items()),
        "missing repeat",
    )
    catalog = read_orders(
        {k: v for row in full.values() for k, v in row["transitions"].items()}
    )
    matrix = {}
    detail = []
    out = []
    for i, t in enumerate(roster):
        who, v, role = [t[k] for k in ("identity", "variant", "role")]
        for b in (1, 2):
            case = full[i, b]
            require(case["id"] == [who, v, role], "other hero")
            for key, values in sorted(case["transitions"].items()):
                detail.append(
                    dict(
                        identity=who,
                        variant=v,
                        batch=b,
                        **catalog[key],
                        **values,
                        rankEligible=False,
                    )
                )
            for arm, g in case["totals"].items():
                earlier = first[who, v, b, arm]
                require(
                    all(type(t) is int and t >= 0 for t in g.values())
                    and g["n"] == 4576
                    and g["eligible"] == g["tools"] + g["breaks"]
                    and g["breaks"] == g["added"] + g["changed"]
                    and g["actual"] == int(earlier["entered"])
                    and g["tools"] == int(earlier["tools"])
                    and all(g[name] == int(earlier[name]) for name in study.POLICIES),
                    "lost original result",
                )
                shifts = case["transitions"]
                delta = sum(
                    count[arm] * (catalog[k]["force15"] - catalog[k]["tool15"])
                    for k, count in shifts.items()
                )
                require(
                    g["expected"] - g["quiet"] == delta
                    and sum(v[arm] for v in shifts.values()) == g["changed"],
                    "wrong attempt pressure",
                )
                for prefix, field in (("exact", "expected"), ("quiet", "quiet")):
                    require(
                        g[field] <= SCALE * g["eligible"]
                        and all(
                            g[prefix + p.title()] <= 48 * g[field]
                            for p in study.POLICIES
                        ),
                        "credit exceeds opportunity",
                    )
                matrix[who, v, b, arm] = Counter(g)
        for arm in study.FULL:
            total = matrix[who, v, 1, arm].copy()
            total.update(matrix[who, v, 2, arm])
            matrix[who, v, 0, arm] = total
    for who, v, b, arm in sorted(matrix):
        q = matrix[who, v, b, arm]
        baseline = matrix[*REF, b, arm]
        row = dict(
            identity=who, variant=v, batch=b, condition=arm, **q, rankEligible=False
        )
        for method in ("exact", "quiet"):
            for p in study.POLICIES:
                reader = method + p.title()
                row[reader + "Ref"] = baseline[reader]
                row[reader + "Delta"] = float(
                    F(q[reader] - baseline[reader], SCALE * 48 * q["n"])
                )
        out.append(row)
    return roster, out, detail, matrix


def tables(work, check):
    users, receipts, methods, matrix = records(work, check)
    changes = []
    order = []
    logs = data(study.PUBLIC / "history.csv")
    require(len(logs) == 2247, "keep earlier observations")
    people = [(q["identity"], q["variant"]) for q in users if q["identity"] != "Ref"]
    for method in ("exact", "quiet"):
        readings = {
            k: {p: row[method + p.title()] for p in study.POLICIES}
            for k, row in matrix.items()
        }
        for a, b in (("heard", "ask"), ("ask", "backed"), ("heard", "backed")):
            for p in study.POLICIES:
                scope = f"5/door/{method}/{a}/{b}/{p}"
                signs = Counter()
                for q in users:
                    name = q["identity"], q["variant"]
                    if name == REF:
                        continue
                    parts = [
                        F(readings[*k, 0, s][p], 48 * SCALE * 9152)
                        for k in (name, REF)
                        for s in (a, b)
                    ]
                    val = ledger.flow(
                        scope, *name, q["role"], p, "Ref", parts, lambda z: (z, z)
                    )
                    val["crossed"] = (parts[0] - parts[2]) * (parts[1] - parts[3]) < 0
                    changes.append(val)
                    signs[val["known"]] += 1
                logs.append(
                    dict(scope=scope, n=569, **{l: signs[l] for l in ledger.LABELS})
                )
                n, switched, twice = study.order(readings, people, p, a, b)
                order.append(
                    {
                        "mode": method,
                        "policy": p,
                        "earlier": a,
                        "later": b,
                        "n": n,
                        "switched": switched,
                        "both": twice,
                        "rankEligible": False,
                    }
                )
    return {
        "gates": receipts,
        "methods": methods,
        "changes": changes,
        "order": order,
        "history": logs,
    }


def save_all(work, check, out):
    require(
        not out.exists()
        and all(
            not q.resolve().is_relative_to(ROOT.resolve()) for q in (work, check, out)
        ),
        "private run folders required",
    )
    meta = metadata()
    groups = tables(work, check)
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k not in ("order", "history"))
        for k, v in groups.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print([(k, len(v)) for k, v in groups.items()])


def verify():
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    keys = meta.pop("tables")
    require(meta == metadata(), "unknown prior")
    for (k, n, h), (name, count) in zip(
        keys,
        (
            ("gates.csv.gz", 5130),
            ("methods.csv.gz", None),
            ("changes.csv.gz", 6828),
            ("order.csv", 12),
            ("history.csv", 2259),
        ),
        strict=True,
    ):
        require(
            k == name
            and n
            and n == len(data(PUBLIC / k))
            and (count is None or count == n)
            and sha((PUBLIC / k).read_bytes()) == h,
            "unknown record",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, vol, spells, full, check, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        ids = check_subset(data(study.former.old.PUBLIC / "choices.csv"), original())
        gate.run(people, vol, spells, full, n, list(range(570)), 16)
        gate.run(people, vol, spells, check, n, ids, 16)
        save_all(full, check, out)
