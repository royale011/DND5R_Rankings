"""Reconcile healing, timing and downstream changes against the same unaltered party."""

import json
from collections import Counter, defaultdict
from itertools import combinations

from . import interpret_banner as experiment
from . import interpret_results as results
from .chain_catalog import require
from .grid_policy import MODES, RangeConflict, consistent
from .validation import digest

PLANS = ("baseline", *experiment.PLANS)


def check_payment(row, hero, m, plan):
    group = row[1].get("group")
    if not group:
        return Counter()
    t, i, j, at, pt, (hp, pool, wind), (now, other, left), cap, limit, a, b = group
    require(
        i == hero
        and i != j
        and 0 <= j < 4
        and 1 <= t <= 60
        and experiment.assist(plan, hp, cap, pool, limit)
        and 1 <= wind <= 4
        and left == wind - 1
        and 1 <= a <= 10
        and 1 <= b <= 4
        and now == min(cap, hp + 13 + a)
        and other == min(limit, pool + 13 + b),
        "invalid bonus action",
    )
    consistent(results.audit.board.range_ok(m, at, pt, 1, 30), "Group Recovery range")
    return Counter(uses=1, raised=int(not pool), ownHP=now - hp, allyHP=other - pool)


def recovery(folder, tables):
    cases = json.loads((folder / "sums.json").read_bytes())
    bank = experiment.bank
    check = {m: {} for m in MODES}
    totals = defaultdict(Counter)
    ref = {
        (r["mode"], r["batch"]): r
        for r in tables["batches"]
        if r["study"] == "roster" and r["identity"] == "Ref" and r["arm"] == "mind"
    }
    name = experiment.options.BANNER
    for (s, order, _), (seed, hero, runs) in zip(sorted(bank.trial.cases("whole")), cases, strict=True):
        require(
            s == seed and hero == order.index(0) and [x[0] for x in runs] == sorted(MODES), "changed seat"
        )
        for m, base, changes in runs:
            for plan, row in zip(PLANS, [base, *changes], strict=True):
                obs, fault = results.audit.checked(m, row, bank.ARM, hero)
                try:
                    obs.update(check_payment(row, hero, m, plan))
                except RangeConflict as exc:
                    fault = str(exc)
                check[m][s, plan] = fault
                if "group" in row[1]:
                    t, i, j, _, _, (hp, ally, prior), (now, new, left), *_ = row[1]["group"]
                    fields = bank.fight.FIELDS
                    before, after = (dict(zip(fields, b[0], strict=True)) for b in (base, row))
                    tables["healing"].append(
                        {
                            "seed": s,
                            "mode": m,
                            "plan": plan,
                            "actor": i,
                            "round": t,
                            "target": j,
                            "own": hp,
                            "recovered": now,
                            "ally": ally,
                            "treated": new,
                            "wind": prior,
                            "left": left,
                            "before": before["safe"],
                            "after": after["safe"],
                            "deadBefore": before["dead"],
                            "deadAfter": after["dead"],
                            "patrol": after["patrol"],
                            "priorPatrol": before["patrol"],
                            "beforeJoined": before["joined"],
                            "joined": after["joined"],
                        }
                    )
                else:
                    require(row == base, "different without payment")
                results.add(totals, name, plan, m, s // 10000, obs)
    for (m, b), r in ref.items():
        for plan in PLANS:
            totals["Ref", plan, m, b] = Counter({k: r[k] for k in results.DISPLAY})
    results.publish(tables, "recovery", totals, (762713, 762721), list(combinations(PLANS, 2)))
    for q in tables["recovery"]:
        for col in ("uses", "raised", "ownHP", "allyHP"):
            q[col] = sum(totals[q["identity"], q["arm"], q["mode"], b][col] for b in (762713, 762721))
        if q["arm"] == "baseline":
            prior = next(
                r
                for r in tables["roster"]
                if r["identity"] == q["identity"] and r["arm"] == "mind" and r["mode"] == q["mode"]
            )
            require(all(prior[k] == q[k] for k in results.DISPLAY), "different recovery baseline")
    return {"source": digest(cases), "primary": results.ruling(check)}
