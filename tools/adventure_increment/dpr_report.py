"""Summarize the ordinary six-lane experiment. No estimates for missing requests."""

from collections import Counter
from pathlib import Path
from itertools import combinations
import json, lzma, sys, hashlib
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from totals import load, db, rolls, collect, check_pair, table, readout
from stage_opening import SUB
from field_report import guarded
from strength.damage.handoff import COLUMNS

RUNS = (
    ("firstcold", "firstwarm", "root13"),
    ("lifeCold", "lifeWarm", "baseCleric"),
    ("evokerCold", "evokerWarm", "baseWizard"),
)


def rows(path):
    with db(path / "damage.sqlite3") as c:
        c.row_factory = __import__("sqlite3").Row
        return {
            r["lane"]: [r[k] for k in COLUMNS]
            for r in c.execute(
                "SELECT c.lane,q.* FROM cell c JOIN current_cell q ON c.id=q.cell ORDER BY c.lane"
            )
        }


def orders(root, label, data):
    if "requests" in data:
        req = data.pop("requests")
        return (
            [[n, ids] for _, n, _, ids in req],
            digest([q[:3] for q in req]),
            sorted({r[0] for r in req}),
        )
    ref = load(root / "dice/requests.json")
    require(
        len(ref) == len(data["calls"])
        and all(
            c[:2] == [n, len(ids)]
            for (_, _, n, ids), c in zip(ref, data["calls"], strict=True)
        ),
        "unmatched order",
    )
    return [[n, ids] for _, _, n, ids in ref], None, None


def inspect_pair(root, archives):
    cold, warm, base = archives
    data = []
    proof = check_pair({}, root / base, root / cold, root / warm)
    keys = None
    for label in (cold, warm):
        row = collect(root, label)
        before, meta, kernels = orders(root, label, row)
        row["order"] = digest(before)
        row["meta"] = meta
        row["kernels"] = kernels
        require(
            all(
                c[:2] == [n, len(ids)]
                for (n, ids), c in zip(before, row["calls"], strict=True)
            ),
            "unmatched stream",
        )
        if keys is None:
            keys = before
        require(
            keys == before
            and {bytes.fromhex(h) for n, ids in before for h in ids}
            == rolls(root / cold).keys(),
            "different physical set",
        )
        row["clocks"] = readout(row)
        row["lanes"] = rows(root / label)
        data.append(row)
    require(
        data[0]["meta"] == data[1]["meta"]
        and data[0]["lanes"] == data[1]["lanes"]
        and data[0]["kernels"] == data[1]["kernels"]
        and data[0]["menus"] == data[1]["menus"],
        "different metrics",
    )
    spans = []
    q = data[0]
    for i, (who, lane, card, first, offset, t) in enumerate(q["entries"]):
        calls = keys[
            first : q["entries"][i + 1][3] if i + 1 < len(q["entries"]) else len(keys)
        ]
        spans.append([card, lane, digest(calls), [len(c[1]) for c in calls]])
    return dict(properties=proof, cold=data[0], warm=data[1], decisions=spans)


def kernel(root):
    files = list((root / "damage-work/kernels").glob("*/simulate.mjs"))
    require(len(files) == 1, "different solver")
    return hashlib.sha256(files[0].read_bytes()).hexdigest()


def cross(root, archive):
    reports = {}
    for (cold, warm, base), name in zip(RUNS, SUB, strict=True):
        sp = inspect_pair(root, (cold, warm, base))
        require(
            sp["cold"]["identity"] == name and sp["warm"]["identity"] == name, "role"
        )
        reports[name] = sp
        print(
            name,
            sp["properties"],
            [r["clocks"]["unpaused"] for r in (sp["cold"], sp["warm"])],
            flush=True,
        )
    known = {n: rolls(root / n) for group in RUNS for n in group}
    overlap = []
    for i, j in combinations(range(len(RUNS)), 2):
        for a, b in ((0, 0), (1, 1), (1, 2), (2, 1), (2, 2)):
            left, right = RUNS[i][a], RUNS[j][b]
            kd = kernel(root / left) == kernel(root / right)
            common = known[left].keys() & known[right].keys()
            identical = sum(known[left][k] == known[right][k] for k in common)
            if kd:
                require(identical == len(common), "same-key collision")
            overlap.append(
                dict(
                    left=left,
                    right=right,
                    sameCompiledKernel=kd,
                    count1=len(known[left]),
                    count2=len(known[right]),
                    rawKeys=len(common),
                    identical=identical,
                )
            )
    table(archive / "overlap.csv", overlap)
    stats = []
    for name, item in reports.items():
        for view in ("cold", "warm"):
            info = item[view]
            t = info["clocks"]
            stats.append(
                dict(
                    actor=name,
                    mode=view,
                    profiles=len(info["menus"]),
                    fixed=info["verified"]["fixed_cards"],
                    **t,
                )
            )
    table(archive / "damage.csv", stats)
    (archive / "damage.json.xz").write_bytes(
        lzma.compress(
            encode(dict(rows=reports, labels=COLUMNS, rankEligible=False)), preset=2
        )
    )


def exchanges(root, archive, labels):
    import gzip

    groups = {}
    axes = []
    for term in labels:
        group = load(root / term / "metrics.json")
        key = digest(
            [
                group["lanes"],
                [z["actor"] for z in group["rows"]],
                [z["reusedAtSource"] for z in group["rows"]],
            ]
        )
        all_data = []
        costs = Counter()
        payments = []
        seen = {}
        for result in group["rows"]:
            path = root / term / str(result["slot"])
            data = gzip.decompress((path / "answers.gz").read_bytes())
            require(
                hashlib.sha256(data).hexdigest() == result["values"], "answer changed"
            )
            a = json.loads(data)
            orders = load(path / "timed.json")["requests"]
            require(
                digest(orders) == result["queries"] and len(a) == len(orders),
                "request count",
            )
            for (physics, n, seed, ids), t in zip(orders, a, strict=True):
                require(ids == [k for k, v in t], "result order")
                for h, v in t:
                    address = (physics, n, seed, h)
                    require(seen.setdefault(address, v) == v, "wrong return")
            all_data.append(
                [result[k] for k in ("queries", "values", "payments", "signed")]
            )
            costs.update(result["stats"])
            payments.append(result["reusedAtSource"])
        require(
            groups.setdefault(key, all_data) == all_data, "changed menu or raw value"
        )
        timing = guarded(root, term)
        axes.append(
            dict(
                group=key[:12],
                run=term,
                variant=group["method"],
                jobs=costs["eligible"],
                solved=costs["solved"],
                extra=costs["saved"],
                fromParent=sum(payments),
                overlap=costs["simultaneous"],
                inFlight=sum(
                    n
                    for r in group["rows"]
                    for mode, trials, n in r["claims"]
                    if mode == "inflight"
                ),
                setupMS=costs["key"] / 1e6,
                claimMS=costs["claim"] / 1e6,
                waitMS=costs["wait"] / 1e6,
                returnMS=costs["fill"] / 1e6,
                includesAuditMS=costs["audit"] / 1e6,
                allWorkersNS=costs["solveAndPersist"],
                wall=timing["wall"] / 1e9,
                active=timing["active"] / 1e9,
                maxWorker=max(r["peak"] for r in group["rows"]),
                maxChild=max(r["childPeak"] for r in group["rows"]),
            )
        )
        print(term, axes[-1]["solved"], axes[-1]["extra"], axes[-1]["wall"])
    table(archive / "dispatch.csv", axes)
    (archive / "dispatch.json.xz").write_bytes(
        lzma.compress(
            encode({k: load(root / k / "metrics.json") for k in labels}), preset=2
        )
    )


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    if len(sys.argv) == 3:
        cross(root, out)
    else:
        exchanges(root, out, sys.argv[3:])
