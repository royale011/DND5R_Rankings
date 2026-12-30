"""Measure the opportunity to relinquish the line without predicting the next roll."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import carrier_grip as check
    from . import carrier_review as prior
else:
    import carrier_grip as check
    import carrier_review as prior
PUBLIC = ROOT / "docs/work-notes/visible-handoff-20261226"
TAPE = "handoffs.jsonl.xz"
FILES = ("options", "history", "changes", "transfer")
FOCUS = (
    "start",
    "finish",
    "safe",
    "dead",
    "unknown",
    "friends",
    "me",
    "blast",
    "tests",
    "escaped",
)
EXTRA = (
    "chance",
    "success",
    "try",
    "passed",
    "improved",
    "lost",
    "lifeOnly",
    "bothImprove",
    "lostPeople",
    "extraPeople",
    "risk",
    "newUsers",
)


def reconcile(piece, notes, label, seed):
    if label not in piece[-1]:
        require(not notes.get(label), "attempt before acquisition")
        return []
    entry = piece[-1][label]
    _holder, _default, _can, first, queue, knot, _checks, arrangements = entry
    records = notes.get(label, [])
    seen = set()
    ordered = []
    require(0 <= len(records) <= 4, "too many attempts")
    for turn, i, face, mod, floor, passed, ready, start, finish, xyz in records:
        require(
            knot
            and 1 <= turn <= 9
            and i in queue
            and i in range(4)
            and i not in seen
            and ready
            and set(ready) <= set(queue) - {i, "defenders"}
            and len(set(ready)) == len(ready)
            and passed == int(max(face, floor) + mod >= 12)
            and face == check.prior.Stream(seed).number(f"line-shift/{i}", 20)
            and 0 < xyz[2] < 85
            and xyz[0] in (0, 5)
            and xyz[1] in (0, 5)
            and 0 <= start < finish,
            "invalid switch",
        )
        seen.add(i)
        ordered.append((turn, queue.index(i), 1, i, i, None if passed else i))
    for t, i, before, after in arrangements:
        ordered.append((t, queue.index(i), 0, i, before, after))
    line = first
    swaps = []
    for t, _, _, i, before, after in sorted(ordered):
        require(line == before and (after == i or after is None), "two users")
        if after != before:
            swaps.append([t, i, before, after])
        line = after
    entry[-1] = swaps
    return records


def branch(a, b, seed, slot, policy, label):
    fresh, logs = b
    trials = reconcile(fresh, logs, label, seed)
    old = prior.endpoint(label, seed, slot, a, a, "matched", policy, {})
    after = prior.endpoint(label, seed, slot, a, fresh, "matched", policy, {})
    changed = sum(v[5] for v in trials)
    if not changed:
        idx = prior.JOBS.index(label)
        require(
            a[1][idx] == fresh[1][idx] and a[2][idx] == fresh[2][idx] and old == after,
            "effect without a released rope",
        )
    more = after["finish"] > old["finish"]
    less = after["finish"] < old["finish"]
    life = any(after[k] != old[k] for k in ("me", "friends", "dead", "unknown"))
    before_hands = after["handoffs"] - old["handoffs"]
    q = Counter(
        chance=int(bool(trials)),
        success=int(bool(changed)),
        passed=changed,
        improved=int(more),
        lost=int(less),
        lifeOnly=int(life and not (more or less)),
        bothImprove=int(more and after["safe"] > old["safe"]),
        lostPeople=int(after["safe"] < old["safe"]),
        extraPeople=int(after["safe"] > old["safe"]),
        risk=int(more and after["dead"] > old["dead"]),
        newUsers=before_hands,
    )
    q["try"] = len(trials)
    for k in FOCUS:
        q[k] = after[k]
        q["prior_" + k] = old[k]
    return q


def raw(folder):
    with lzma.open(folder / TAPE) as new, lzma.open(prior.PUBLIC / prior.TAPE) as old:
        for j, (x, y, c) in enumerate(
            zip(new, old, check.trial.T.pilot.draws(), strict=True)
        ):
            seed, observed = json.loads(x)
            (k, hands), (k2, _, updates) = json.loads(y)
            require(k == k2 == seed == c[0], "seed")
            other = {
                (tuple(header), policy): entry for header, policy, entry in updates
            }
            for (header, plans), (key, cases) in zip(hands, observed, strict=True):
                require(header == key, "other route")
                tag, _i, _h, grid, active = header
                for index, policy in enumerate(prior.ORDERS):
                    before = other.pop((tuple(header), policy), plans[index][1])
                    after = cases[index]
                    for label in prior.JOBS:
                        q = branch(before, after, seed, c[1].index(0), policy, label)
                        yield (
                            [tag, active, grid, label, policy, "a" if j < 286 else "b"],
                            q,
                            seed,
                        )
            require(not other, "remaining control")


def tables(folder):
    counts = defaultdict(Counter)
    cases = []
    for key, q, seed in raw(folder):
        for wave in ("all", key[-1]):
            counts[*key[:-1], wave].update(q)
        if (
            q["improved"]
            or q["lost"]
            or q["lifeOnly"]
            or seed == 3620410092
            and key[:4] == ["draw", 1, "square", "fast"]
        ):
            cases.append(
                dict(
                    seed=seed,
                    tag=key[0],
                    active=key[1],
                    grid=key[2],
                    task=key[3],
                    priority=key[4],
                    **dict(q),
                    rankEligible=False,
                )
            )
    parent = {
        (x["tag"], int(x["active"]), x["grid"], x["job"], x["priority"], x["batch"]): x
        for x in data(prior.PUBLIC / "results.csv")
        if x["tape"] == "matched"
    }
    require(set(counts) == set(parent) and len(counts) == 120, "incomplete panel")
    summary = []
    changes = []
    history = data(prior.PUBLIC / "history.csv")
    scopes = defaultdict(Counter)
    for key, t in sorted(counts.items()):
        tag, on, g, job, policy, b = key
        n = 572 if b == "all" else 286
        require(
            all(int(parent[key][f]) == t["prior_" + f] for f in FOCUS)
            and t["start"] == n
            and t["finish"] - t["prior_finish"] == t["improved"] - t["lost"]
            and t["safe"] == t["me"] + t["friends"] == 4 * n - t["unknown"] - t["dead"]
            and 0 <= t["passed"] <= t["try"] <= 4 * t["chance"]
            and t["improved"] + t["lost"] + t["lifeOnly"] <= t["success"],
            "counterfactual drift",
        )
        ref = counts["reserve", 0, g, job, policy, b]
        summary.append(
            dict(
                tag=tag,
                active=on,
                grid=g,
                task=job,
                priority=policy,
                batch=b,
                **dict(t),
                net=F(t["finish"] - ref["finish"], n),
                rankEligible=False,
            )
        )
        if tag == "reserve":
            continue
        for metric in ("finish", "safe"):

            def read(row, metric=metric, n=n):
                comp, prefix = row
                lo = comp[prefix + metric]
                return (
                    (F(lo, n), F(1))
                    if metric == "finish"
                    else (F(lo, 4 * n), F(lo + comp[prefix + "unknown"], 4 * n))
                )

            scope = f"13/handoff/{g}/{job}/{policy}/{b}/{metric}"
            z = ledger.flow(
                scope,
                check.trial.setup.arm.SHEETS[tag][0],
                "on" if on else "off",
                policy,
                metric,
                "Ref",
                [(t, "prior_"), (t, ""), (ref, "prior_"), (ref, "")],
                read,
            )
            scopes[scope][z["known"]] += 1
            changes.append(z)
    require(
        len(scopes) == 48
        and len(changes) == 192
        and len(history) == 1722
        and not set(scopes) & {v["scope"] for v in history},
        "compare",
    )
    history += [
        dict(scope=k, n=sum(t.values()), **{p: t[p] for p in ledger.LABELS})
        for k, t in sorted(scopes.items())
    ]
    return summary, history, changes, cases


def meta(folder):
    return {
        "source": check.stamp(),
        "script": sha(Path(__file__).read_bytes()),
        "earlier": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "evidence": sha((folder / TAPE).read_bytes()),
        "rankEligible": False,
    }


def build(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(check.stamp()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    receipts = [save(out, k, v) for k, v in zip(FILES, tables(out), strict=True)]
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": receipts}) + b"\n"
    )
    print(receipts)


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    entries = info.pop("tables")
    require(encode(meta(folder)) == encode(info), "changed sources")
    for (name, n, h), key, v in zip(entries, FILES, tables(folder), strict=True):
        require(
            name == key + ".csv"
            and n == len(v)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name) == [{k: str(b) for k, b in t.items()} for t in v],
            "invalid records",
        )
    return [n for p, n, h in entries]


if __name__ == "__main__":
    if len(sys.argv) == 3:
        build(*map(Path, sys.argv[1:]))
    else:
        print(verify())
