"""Average the four possible investigation counts inside each road start."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import duty_ledger as L
from . import fork_tables as old
from .chain_catalog import require
from .margin_review import LABELS, classify

POLICIES = ("split", "wait", "together", "team", "night")


def address(x):
    return x["arm"], x["case"], x["side"], int(x["level"]), x["grid"], int(x["seed"]), int(x["face"])


def index(rows):
    out = {address(x): x for x in rows}
    require(len(out) == len(rows), "duplicate face")
    return out


def base():
    parent = L.prev.PUBLIC
    rows = L.prev.read(parent / "days.csv.gz")
    rows.extend(dict(x, arm="night") for x in L.prev.read(parent / "stock.csv.gz") if x["control"] == "night")
    out = {}
    for x in rows:
        pos = address(x)
        require(pos not in out, "repeated witness")
        out[pos] = {
            "roll": int(x["roll"]),
            "regular": x["regular"],
            "source": x["source"],
            "trace": x["trace"],
            "cargo": int(x["cargo"]),
            "hostage": int(x["hostage"]),
            "life": x["life"],
            "reason": x["reason"],
            "west": bool(int(x["west"])),
        }
    return out


def timelines(gear, visits):
    records = base()
    corrected = index(gear)
    require(set(corrected) == {k for k, r in records.items() if r["west"]}, "absent pickup control")
    for k, r in corrected.items():
        prev = records[k]
        require(
            r["basis"] == prev["trace"]
            and r["oldLife"] == prev["life"]
            and r["oldHostage"] == prev["hostage"]
            and r["oldCargo"] == prev["cargo"],
            "different road",
        )
    checks = {mode: index([r for r in visits if r["policy"] == mode]) for mode in L.gate.CLOCKS}
    for mask in checks.values():
        require(
            len(mask) == 800
            and mask.keys() == checks["plain"].keys()
            and all(corrected[k]["trace"] == t["basis"] for k, t in mask.items()),
            "clock not paired",
        )
    return records, corrected, checks


def paths(records, policy, c, l, m, s):
    items = defaultdict(dict)
    for key, r in records.items():
        arm, case, side, lv, grid, seed, face = key
        if (case, side, lv, grid) != (c, s, l, m):
            continue
        if policy == "night":
            route = "night" if ("night", *key[1:]) in records else "together"
        else:
            route = old.alternate(r["regular"], policy)
        if arm == route:
            items[seed][face] = key
    require(
        len(items) == 64 and all(set(x) in ({0}, {1, 2, 3, 4}) for x in items.values()), "incomplete schedule"
    )
    return items


def count(items, records, corrected, mask, mode):
    totals = Counter()
    for by in items.values():
        for key in by.values():
            w = 4 // len(by)
            item = records[key] if mode == "previous" else mask.get(key, corrected.get(key, records[key]))
            if item["hostage"] is None:
                totals["open"] += w
                totals["seen"] += w
                totals["uncertain"] += 4 * w
                if item["cargo"] == 1:
                    totals["cargo"] += w
                continue
            for name in ("cargo", "hostage"):
                totals[name] += item[name] * w
            for name, label in (("village", "V"), ("dead", "D"), ("uncertain", "?")):
                totals[name] += item["life"].count(label) * w
            totals["self"] += (item["life"][0] == "V") * w
            totals["all"] += (item["life"] == "VVVV") * w
            totals["seen"] += (item.get("effect", "none") != "none") * w
            totals["fresh"] += (item.get("effect", "none") == "new-warning") * w
    result = {
        k: F(totals[k], 4)
        for k in ("cargo", "hostage", "village", "dead", "uncertain", "self", "all", "seen", "fresh", "open")
    }
    result["confirmed"] = (
        (75 * result["cargo"] + 25 * result["hostage"]) / len(items) if not result["open"] else None
    )
    return result


def tables(gear, visits):
    records, corrected, masks = timelines(gear, visits)
    answer = []
    history = Counter()
    angles = []
    for p, c, l, m in product(POLICIES, L.f.APPROACH, (1, 2), L.f.MODES):
        if p == "night" and c != "scout":
            continue
        paths0 = [paths(records, p, c, l, m, s) for s in L.f.SIDES]
        require(paths0[0].keys() == paths0[1].keys(), "different seeds")
        label = {"plan": p, "case": c, "level": l, "grid": m}
        controls = ["previous", "plain"]
        if c == "scout" and p in ("split", "night"):
            controls.extend(("handover", "late", "quarter", "carried"))
        for cohort in ("all", *L.f.earlier.I.BLOCKS):
            paired = [
                {
                    seed: r
                    for seed, r in arm.items()
                    if cohort == "all" or records[next(iter(r.values()))]["source"] == cohort
                }
                for arm in paths0
            ]
            n = len(paired[0])
            require(
                n == (64 if cohort == "all" else 32) and paired[0].keys() == paired[1].keys(), "wrong origin"
            )
            stats = {}
            for mode in controls:
                mask = masks.get(mode, {})
                a, b = [count(arm, records, corrected, mask, mode) for arm in paired]
                gap = (
                    a["confirmed"] - b["confirmed"]
                    if a["confirmed"] is not None and b["confirmed"] is not None
                    else None
                )
                stats[mode] = a, b
                if cohort == "all":
                    answer.append(
                        {
                            **label,
                            "mode": mode,
                            "n": n,
                            "gap": gap,
                            **{"full_" + k: v for k, v in a.items()},
                            **{"ref_" + k: v for k, v in b.items()},
                        }
                    )
            for mode in controls[1:]:
                compare = "previous" if mode == "plain" else "plain"
                if any(a["open"] for a in stats[mode]):
                    continue
                left, right = [
                    cur["confirmed"] - prior["confirmed"]
                    for cur, prior in zip(stats[mode], stats[compare], strict=True)
                ]
                status = classify((left, left), (right, right))
                if cohort != "all" and mode != "quarter":
                    history[status] += 1
                angles.append(
                    {
                        **label,
                        "source": cohort,
                        "mode": mode,
                        "compare": compare,
                        "n": n,
                        "own": left,
                        "ref": right,
                        "net": left - right,
                        "direction": status,
                    }
                )
    archive = L.prev.read(L.prev.PUBLIC / "history.csv") + [
        dict(scope="duty-confirmed-d4", n=sum(history.values()), **{k: history[k] for k in LABELS})
    ]
    return {"summary": answer, "changes": angles, "history": archive}


def shore(rows):
    out = []
    for (edge, policy, allow), rule in product(L.exit0.SCENES, (*L.f.MODES, "both")):
        selected = [
            r
            for r in rows
            if (r["edge"], r["stance"], r["assist"]) == (edge, policy, allow) and rule in (r["grid"], "both")
        ]
        require(selected, "empty exit")
        out.append(
            dict(
                edge=edge,
                stance=policy,
                assist=int(allow),
                grid=rule,
                n=len(selected),
                **{
                    k: sum(r[k] for r in selected)
                    for k in (
                        "confirmed",
                        "complete",
                        "deaths",
                        "earlier",
                        "attacks",
                        "grips",
                        "carried",
                        "stepped",
                        "close",
                        "joined",
                    )
                },
                **{s: sum(r["status"] == s for r in selected) for s in ("separated", "down")},
            )
        )
    return out
