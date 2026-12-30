"""Do the team and reserve both benefit when the carrier can take the existing rope?"""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import ability_outcomes, hearing_register
from strength.adventure import benefit_review as ledger
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import carrier_rolls as matched
    from . import defense_review
else:
    import carrier_rolls as matched
    import defense_review

trial = matched.trial
BASE = defense_review.directory("order")
PUBLIC = ROOT / "docs/work-notes/shaft-priority-20261226"
TAPE = "ropes.jsonl.xz"
TYPES = (*trial.TAPES, "matched")
ORDERS = trial.ORDERS
GRIDS = trial.T.core.GRIDS
JOBS = trial.T.core.paired.STYLES


def rolls(seed, slip, mode):
    holder, first, can, actual, queue, tied, attempts, shifts = slip
    require(
        set(queue) <= set(range(4)) | {"defenders"}
        and "defenders" in queue
        and len(set(queue)) == len(queue)
        and holder in queue
        and first in queue
        and actual in queue
        and can in (0, 1)
        and tied in (0, 1)
        and can <= tied,
        "crew",
    )
    prev = actual
    last = 0
    for t, i, k, nxt in shifts:
        require(
            last <= t <= 9 and i in queue and k == prev and nxt in (None, i),
            "not the same rope",
        )
        last, prev = t, nxt
    state = Counter()
    stamps = set()
    d = matched.Stream(seed)
    for t, i, index, value, skill, floor in attempts:
        require(
            1 <= t <= 9
            and i in queue
            and i in range(4)
            and (i, t) not in stamps
            and index == state[i] + 1,
            "extra check",
        )
        state[i] = index
        stamps.add((i, t))
        address = (
            f"exit-check/{i}/{index}"
            if mode == "attempt"
            else matched.address(i, t if mode == "round" else index)
        )
        require(
            value == d.number(address, 20)
            and isinstance(skill, int)
            and isinstance(floor, int),
            "wrong die",
        )
    return Counter(
        paid=tied,
        eligible=can,
        changed=int(first != actual),
        tests=len(attempts),
        late=int(any(t != idx for t, _, idx, *_ in attempts)),
        handoffs=sum(s[-1] is not None for s in shifts),
    )


def endpoint(key, seed, slot, old, piece, tape, policy, example):
    idx = JOBS.index(key)
    pin, values, people, log = piece
    require(pin == old[0], "changed journey or gates")
    facts = trial.T.assignment_entry.outcomes(values)
    trial.T.assignment_entry.check(pin, facts)
    obs = facts[idx]
    who, masks = people[idx]
    require(
        who == key and bool(obs["acquired"]) == (key in log) == (key in old[3]),
        "different fragment",
    )
    marks = trial.T.exit_masks.verify(masks, slot, obs)
    state = Counter(paid=0, eligible=0, changed=0, tests=0, late=0, handoffs=0)
    if key in log:
        entry = log[key]
        state = rolls(seed, entry, tape)
        holder, prior, can, chosen, queue, _tied, attempts, _shifts = entry
        require(
            old[3][key][:3] == entry[:3]
            and old[3][key][4:6] == entry[4:6]
            and chosen == (holder if policy == "carrier" and can else prior),
            "initiative or owner changed",
        )
        require(
            holder + 1 == obs["takenBy"] and obs["attemptClimb"] == len(attempts),
            "unaccounted action",
        )
        if seed == 3620410092 and key == "fast":
            example.update(
                carrier=holder,
                prior=prior,
                first=chosen,
                turns="/".join(map(str, queue)),
                wall="/".join(str(step[3]) for step in attempts if step[1] == holder),
            )
    return state + Counter(
        start=1,
        finish=obs["delivered"],
        acquired=obs["acquired"],
        escaped=obs["pieceOut"],
        dead=obs["dead"],
        safe=marks["selfSafe"] + marks["friends"],
        unknown=marks["open"],
        me=marks["selfSafe"],
        friends=marks["friends"],
        blast=obs["blast"],
    )


def parallel(original, added, results, hands, detail, wave, j):
    seed, rows = original
    other, code, extras = added
    require(other == seed and code == sha(encode(original)), "unmatched replay")
    delta = {(tuple(k), p): v for k, p, v in extras}
    require(len(delta) == len(extras), "reused check")
    case = trial.T.pilot.draws()[j]
    slot = case[1].index(0)
    require(
        case[0] == seed
        and [r[0] for r in rows]
        == [
            [tag, i, h, grid, active]
            for tag, i, h in [("reserve", 0, 0), *[(z[0], z[1], z[2]) for z in hands]]
            for grid in GRIDS
            for active in ((0,) if tag == "reserve" else (0, 1))
        ],
        "unmatched actor or terrain",
    )
    for header, variants in rows:
        tag, _, _, grid, active = header
        original_ = variants[0][1]
        expect = results[(tag, grid, active)]
        require(
            original_[1] == expect[0]
            and (tag == "reserve" or original_[2] == expect[1]),
            "different earlier result",
        )
        require(
            [tuple(k) for k, p in variants] == list(product(trial.TAPES, ORDERS)),
            "missing tape",
        )
        whole = list(variants)
        for n, policy in enumerate(ORDERS):
            previous = variants[n][1]
            new = delta.pop((tuple(header), policy), None)
            require((new is not None) == matched.delayed(previous), "wrong recheck")
            whole.append((["matched", policy], new or previous))
        for job in JOBS:
            previous = {}
            for (tape, policy), piece in whole:
                log = {}
                z = endpoint(job, seed, slot, original_, piece, tape, policy, log)
                if policy == "original":
                    previous[tape] = z.copy()
                old = previous[tape]
                require(z["changed"] or z == old, "movement without cause")
                z.update(
                    better=int(z["finish"] > old["finish"]),
                    worse=int(z["finish"] < old["finish"]),
                    moreDead=int(z["dead"] > old["dead"]),
                    fewerDead=int(z["dead"] < old["dead"]),
                    riskWin=int(
                        z["finish"] > old["finish"] and z["dead"] > old["dead"]
                    ),
                )
                for b in ("all", wave):
                    detail[tag, active, grid, job, tape, policy, b].update(z)
                if log and tag == "draw" and grid == "square":
                    yield dict(
                        seed=seed,
                        enabled=active,
                        tape=tape,
                        priority=policy,
                        **log,
                        delivery=z["finish"],
                        safe=z["safe"],
                        dead=z["dead"],
                        pending=z["unknown"],
                        rankEligible=False,
                    )
    require(not delta, "extra retry")


def tables(folder, base):
    scores = defaultdict(Counter)
    example = []
    with (
        lzma.open(base / defense_review.TAPE) as orders,
        lzma.open(ability_outcomes.PRIOR[1]) as stock,
        lzma.open(folder / TAPE) as ropes,
    ):
        next(stock)
        for j, (rows, sheet, line) in enumerate(zip(orders, stock, ropes, strict=True)):
            seed, slot, hands = json.loads(rows)
            s, seat, cards, *_ = json.loads(sheet)
            a, b = json.loads(line)
            require(seed == s == a[0] and seat == slot, "unmatched reserve")
            [res] = [z[-1] for z in cards if z[:2] == [0, 0]]
            earlier = {("reserve", g, 0): (res[i], None) for i, g in enumerate(GRIDS)}
            for tag, _, _, _, v in hands:
                for g, arm, z, paths, trace, marks, roster, events in v:
                    earlier[tag, g, int(arm != "off")] = paths, roster
            example.extend(
                parallel(a, b, earlier, hands, scores, "a" if j < 286 else "b", j)
            )
        require(j == 571, "unfinished batch")
    results = []
    for keys, c in sorted(scores.items()):
        tag, enabled, grid, job, tape, order, batch = keys
        size = 572 if batch == "all" else 286
        old = scores[tag, enabled, grid, job, tape, "original", batch]
        ref = scores["reserve", 0, grid, job, tape, order, batch]
        require(
            c["start"] == size
            and 0 <= c["changed"] <= c["eligible"] <= c["paid"] <= c["acquired"]
            and c["unknown"] + c["dead"] + c["safe"] == 4 * size
            and c["safe"] == c["friends"] + c["me"]
            and c["finish"] - old["finish"] == c["better"] - c["worse"],
            "failed branch conservation",
        )
        fields = [
            "start",
            "finish",
            "acquired",
            "escaped",
            "paid",
            "eligible",
            "changed",
            "tests",
            "late",
            "handoffs",
            "safe",
            "me",
            "friends",
            "dead",
            "unknown",
            "blast",
            "better",
            "worse",
            "moreDead",
            "fewerDead",
            "riskWin",
        ]
        results.append(
            dict(
                tag=tag,
                active=enabled,
                grid=grid,
                job=job,
                tape=tape,
                priority=order,
                batch=batch,
                **{k: c[k] for k in fields},
                net=F(c["finish"] - ref["finish"], size),
                rankEligible=False,
            )
        )
    return results, example


def history(rows):
    groups = defaultdict(Counter)
    changes = []
    old = ledger.data(hearing_register.PUBLIC / "history.csv")
    scope = {row["scope"] for row in old}
    require(
        len(old) == len(scope) == 1650
        and all(int(v["n"]) == sum(int(v[k]) for k in ledger.LABELS) for v in old),
        "earlier records missing",
    )
    lookup = {
        (
            r["tag"],
            r["active"],
            r["grid"],
            r["job"],
            r["tape"],
            r["priority"],
            r["batch"],
        ): r
        for r in rows
    }
    for row in rows:
        k, a, g, job, tape, p, b = [
            row[key]
            for key in ("tag", "active", "grid", "job", "tape", "priority", "batch")
        ]
        if k == "reserve" or p == "original":
            continue
        for metric in ("finish", "safe"):

            def amount(t, m=metric):
                n = t["start"] * (1 if m == "finish" else 4)
                value = t[m]
                upper = value + t["unknown"] if m == "safe" else n
                return F(value, n), F(upper, n)

            key = f"13/rope/{g}/{job}/{tape}/{b}/{metric}"
            z = ledger.flow(
                key,
                trial.setup.arm.SHEETS[k][0],
                "on" if a else "off",
                tape,
                metric,
                "Ref",
                [
                    lookup[k, a, g, job, tape, "original", b],
                    row,
                    lookup["reserve", 0, g, job, tape, "original", b],
                    lookup["reserve", 0, g, job, tape, p, b],
                ],
                amount,
            )
            require(
                z["netChange"]
                == row["net"] - lookup[k, a, g, job, tape, "original", b]["net"]
                or metric != "finish",
                "different reference",
            )
            groups[key][z["known"]] += 1
            changes.append(z)
    require(
        not set(groups) & scope and len(groups) == 72 and len(changes) == 288,
        "wrong history",
    )
    return old + [
        dict(scope=k, n=sum(t.values()), **{j: t[j] for j in ledger.LABELS})
        for k, t in sorted(groups.items())
    ], changes


def output(folder, base):
    summary, example = tables(folder, base)
    prior, opposites = history(summary)
    return {
        "results": summary,
        "example": example,
        "history": prior,
        "comparisons": opposites,
    }


def meta(folder, base):
    return {
        "rankEligible": False,
        "input": matched.stamp(),
        "reference": sha(ability_outcomes.PRIOR[1].read_bytes()),
        "model": sha(Path(__file__).read_bytes()),
        "seats": sha((base / defense_review.TAPE).read_bytes()),
        "archive": sha((folder / TAPE).read_bytes()),
        "comparisons": sha((hearing_register.PUBLIC / "history.csv").read_bytes()),
    }


def build(src, added, folder, base):
    require(
        not folder.exists()
        and not folder.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(trial.stamp())
        and (added / "inputs.txt").read_bytes() == encode(matched.stamp()),
        "inputs",
    )
    folder.mkdir()
    with lzma.open(folder / TAPE, "wb", preset=4) as f:
        for j in range(572):
            file = f"{j}.json"
            f.write(
                b"["
                + (src / file).read_bytes()
                + b","
                + (added / file).read_bytes()
                + b"]\n"
            )
    checks = [save(folder, k, v) for k, v in output(folder, base).items()]
    (folder / "evidence.json").write_bytes(
        encode(meta(folder, base) | {"files": checks}) + b"\n"
    )
    print(checks)


def verify(folder=PUBLIC, base=BASE):
    info = json.loads((folder / "evidence.json").read_bytes())
    checks = info.pop("files")
    require(encode(meta(folder, base)) == encode(info), "changed inputs")
    for (k, v), (p, n, s) in zip(output(folder, base).items(), checks, strict=True):
        require(
            p == k + ".csv"
            and len(v) == n
            and sha((folder / p).read_bytes()) == s
            and data(folder / p) == [{k: str(z) for k, z in t.items()} for t in v],
            "changed outcome",
        )
    return {name: n for name, n, h in checks}


if __name__ == "__main__":
    if len(sys.argv) == 5:
        build(*map(Path, sys.argv[1:]))
    else:
        print(verify())
