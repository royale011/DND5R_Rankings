"""Aggregate paired strategies without selecting winners or changing the original objective."""

from collections import Counter, defaultdict
from itertools import product

from . import secure_cases as exits
from . import secure_features as powers
from . import secure_focus as focus
from . import secure_pairs as pairs
from . import secure_portal as portal
from . import secure_summary as stats
from . import secure_trials as base
from .chain_catalog import require
from .margin_review import LABELS, classify
from .secure_people import Status


def focus_table(raw, snapshots, modes, tables):
    totals = defaultdict(Counter)
    rows = {
        (k, m, t)
        for k, name in powers.PACKAGES.items()
        if name in focus.PROBES
        for m in modes
        for t in focus.PROBES[name]
    }
    for (seed, _, _), (s, entries) in zip(sorted(focus.plans()), raw, strict=True):
        require(
            seed == s and len(entries) == len(rows) and {(k, m, t) for k, m, t, *_ in entries} == rows,
            "lost monk",
        )
        for k, m, tag, data, values in entries:
            r = dict(zip(focus.KEYS, values, strict=True))
            outcome, _, end = stats.unpack(bytes.fromhex(data))
            require(
                r["safe"] == end.safe.bit_count()
                and r["road"] == outcome["patrol"].bit_count()
                and r["dead"] == end.dead.bit_count(),
                "bad monk",
            )
            require(
                r["roadExp"] + r["stationExp"] + r["left"] == 13 + r["prayer"] + r["metabolism"]
                and not r["prayer"] * r["metabolism"]
                and r["roadSave"] <= r["roadExp"]
                and r["stationSave"] <= r["stationExp"],
                "focus mismatch",
            )
            if tag == "standard" and seed // 10000 in base.t.trials.FRESH:
                require(data == snapshots.pop((seed, k, m)), "independent receipt mismatch")
            d = totals[k, m, seed // 10000, tag]
            d.update(r)
            d.update(n=1, exhausted=int(r["left"] == 0), uncertain=end.open.bit_count())
    require(not snapshots, "missing monk pair")
    for (k, m, b, tag), r in sorted(totals.items()):
        require(r["n"] == 286, "incomplete monk study")
        tables["focus"].append(dict(identity=k, mode=m, batch=b, policy=tag, **r))


def checked(row):
    require(
        len(row) == len(exits.COLUMNS) and all(type(x) is int and x >= 0 for x in row),
        "invalid emergency evidence",
    )
    d = dict(zip(exits.COLUMNS, row, strict=True))
    require(
        d["attempt"] == d["slot"] + d["spentScroll"] + d["interrupted"]
        and d["home"] + d["off"] + d["similar"] == d["slot"] + d["spentScroll"] <= 1
        and d["spentScroll"] <= d["carrierTravels"] <= d["issued"] <= d["active"] <= 1
        and d["ownSlot"] <= d["slot"]
        and d["ownScroll"] <= d["spentScroll"]
        and d["slot"] <= d["arrivedWithSeven"] <= d["couldPay"] <= d["onList"]
        and d["previouslyDown"] <= d["travellers"] <= 4
        and (not d["joined"] or not (d["slot"] or d["spentScroll"])),
        "unpaid or duplicated activation",
    )
    return d, Status.reconcile(15, d["safe"], d["dead"])


def rescue(raw, orig, maps, tables, *, trial=False):
    from . import secure_hold as hold

    series = sorted(hold.cases() if trial else base.t.independent())
    if trial:
        orig = [(s, []) for s, _, _ in series]
    available = set(hold.PLANS) if trial else portal.PLANS.keys()
    expected = set(product(exits.CANDIDATES, maps))
    grouped = defaultdict(Counter)
    activity = defaultdict(pairs.groups)
    singles = {}
    overlap = defaultdict(Counter)
    for (seed, order, trio), (s, people), (again, old) in zip(series, raw, orig, strict=True):
        require(
            seed == s == again
            and len(people) == len(expected)
            and {(k, m) for k, m, _ in people} == expected,
            "wrong party",
        )
        hero = order.index(0)
        selected = {(k, m, tag): checked(v) for k, m, plans in people for tag, v in plans.items()}
        if not trial:
            require(
                len(old) == len(expected) and {(k, m) for k, m, _ in old} == expected, "different controls"
            )
        for k, m, scenarios in old:
            require(set(scenarios) == set(exits.FIRST), "incomplete first measurement")
            for tag, v in scenarios.items():
                require(
                    selected[k, m, tag][0] == dict(zip(exits.COLUMNS, v, strict=True)), "unrelated change"
                )
        for k, m, plans in people:
            require(plans.keys() == available, "missing plan")
            alternatives = (
                (
                    ("both", "medical"),
                    ("first", "medical"),
                    ("stay", "medical"),
                    ("medical", "quietMedical"),
                    ("medical", "keepMedical"),
                    ("keepStay", "keepMedical"),
                    ("stay", "both"),
                    ("stay", "first"),
                    ("both", "first"),
                    ("both", "hurt"),
                    ("both", "last"),
                )
                if trial
                else (
                    ("stay", "first"),
                    ("both", "first"),
                    ("both", "hurt"),
                    ("stay", "both"),
                    ("step", "both"),
                    ("both", "keepBoth"),
                    ("both", "quiet"),
                    ("both", "known"),
                    ("both", "familiar"),
                    ("keepStay", "keepBoth"),
                )
            )
            for old, new in alternatives:
                prev, a = selected[k, m, old]
                now, b0 = selected[k, m, new]
                gain = (b0.safe & ~a.safe).bit_count()
                loss = (a.safe & ~b0.safe).bit_count()
                d = overlap[k, m, seed // 10000, old, new]
                d.update(
                    n=1,
                    gain=gain,
                    loss=loss,
                    both=prev["joined"] * now["joined"],
                    beforeOnly=int(prev["joined"] > now["joined"]),
                    afterOnly=int(prev["joined"] < now["joined"]),
                    traded=int(prev["joined"] > now["joined"] and gain > loss),
                    gainedWhenNeither=gain * int(not prev["joined"] and not now["joined"]),
                    gainedWhenLost=gain * int(prev["joined"] > now["joined"]),
                    gainedFromPending=(b0.safe & a.open).bit_count(),
                    gainedFromDead=(b0.safe & a.dead).bit_count(),
                    benefited=int(gain > loss),
                    avoidedLoss=(a.dead & b0.open).bit_count(),
                    lostWhenBoth=loss * int(prev["joined"] and now["joined"]),
                )
            for tag in plans:
                live, fate = selected[k, m, tag]
                counter, otherwise = selected[k, m, "keepStay" if tag.startswith("keep") else "stay"]
                peer = selected["Ref", m, tag][1]
                if k in ("Ref", base.mercy.SUB[0]) and tag == "stay":
                    singles[seed, k, m] = (fate, live["joined"], live["slots"])
                require(
                    live["active"] == counter["active"] and live["hasSlot"] == counter["hasSlot"],
                    "backdated decision",
                )
                if not live["attempt"] and not live["approach"]:
                    require(
                        fate == otherwise
                        and live["joined"] == counter["joined"]
                        and live["slots"] == counter["slots"],
                        "unexplained difference",
                    )
                if tag in ("quiet", "familiar", "once", "retry"):
                    standard = selected[k, m, "both"][0]
                    require(bool(live["attempt"]) == bool(standard["attempt"]), "unobserved decision")
                if tag in ("quiet", "quietFirst", "keepQuiet", "quietMedical"):
                    require(not live["interrupted"] or not live["spentScroll"], "component-free interruption")
                b = seed // 10000
                index = k, m, b, tag
                pairs.add(activity[index], fate, peer, hero)
                cell = grouped[index]
                wd = live["joined"] - counter["joined"]
                delta = fate.safe.bit_count() - otherwise.safe.bit_count()
                cell.update({x: n for x, n in live.items() if x not in ("safe", "dead", "actor")})
                cell.update(
                    cases=1,
                    peopleSafe=fate.safe.bit_count(),
                    peopleDead=fate.dead.bit_count(),
                    pending=fate.open.bit_count(),
                    allOut=int(fate.safe == 15),
                    gained=int(wd > 0),
                    lost=int(wd < 0),
                    newSafe=(fate.safe & ~otherwise.safe).bit_count(),
                    lostSafe=(otherwise.safe & ~fate.safe).bit_count(),
                    changed=int(delta != 0),
                    blocked=int(live["interrupted"] > 0),
                    retried=int(live["attempt"] > 1),
                )
                if wd or live["switched"]:
                    tables["turns"].append(
                        dict(
                            identity=k,
                            mode=m,
                            seed=seed,
                            team="/".join(trio),
                            seat=hero,
                            plan=tag,
                            before=otherwise.labels(),
                            after=fate.labels(),
                            change=wd,
                            safeDelta=delta,
                            **{
                                x: live[x]
                                for x in (
                                    "attempt",
                                    "slot",
                                    "spentScroll",
                                    "interrupted",
                                    "switched",
                                    "actor",
                                    "when",
                                )
                            },
                        )
                    )
    output = {}
    for (k, m, b, tag), r in sorted(grouped.items()):
        ref = grouped["Ref", m, b, tag]
        before = grouped[k, m, b, "keepStay" if tag.startswith("keep") else "stay"]
        require(
            r["cases"] == 286
            and r["newSafe"] - r["lostSafe"] == r["peopleSafe"] - before["peopleSafe"]
            and r["gained"] - r["lost"] == r["joined"] - before["joined"],
            "counterfactual drift",
        )
        totals = activity[k, m, b, tag]
        person = pairs.results(totals["self"])
        allies = pairs.results(totals["others"])
        group = pairs.results(totals["party"])
        require(group["safe"] == r["peopleSafe"] and group["refSafe"] == ref["peopleSafe"], "missing cohort")
        tables["travel"].append(
            dict(
                identity=k,
                mode=m,
                batch=b,
                plan=tag,
                **r,
                ownSafe=person["safe"],
                otherSafe=allies["safe"],
                ownNet=person["net"],
                otherNet=allies["net"],
                safeNet=group["net"],
                safeNetPP=group["netPP"],
                lowPP=group["floorPP"],
                highPP=group["ceilingPP"],
                joinedNet=r["joined"] - ref["joined"],
            )
        )
        output[k, tag, m, b] = r
    for (k, m, b, old, new), d in sorted(overlap.items()):
        a = output[k, old, m, b]
        z = output[k, new, m, b]
        require(
            d["n"] == 286
            and d["gain"] == d["gainedFromPending"] + d["gainedFromDead"]
            and d["gain"] - d["loss"] == z["peopleSafe"] - a["peopleSafe"]
            and d["beforeOnly"] + d["both"] == a["joined"]
            and d["afterOnly"] + d["both"] == z["joined"],
            "inconsistent rescue",
        )
        tables["overlap"].append(dict(identity=k, mode=m, batch=b, prior=old, plan=new, **d))
    return output, singles


def direction(tables, title, readings, refkey, comparisons, signals, batches):
    counts = Counter()
    for a, z in comparisons:
        for k, policy, m, b in sorted(readings):
            if b != batches[0] or k == refkey or policy != a:
                continue
            for name in signals:
                own = [readings[k, z, m, c][name] - readings[k, a, m, c][name] for c in batches]
                ref = [readings[refkey, z, m, c][name] - readings[refkey, a, m, c][name] for c in batches]
                result = classify((sum(own),) * 2, (sum(ref),) * 2)
                counts[result] += 1
                if result.startswith("opposite"):
                    tables["opposite"].append(
                        {
                            "study": title,
                            "identity": k if type(k) is str else k[0],
                            "variant": "" if type(k) is str else k[2],
                            "mode": m,
                            "prior": a,
                            "plan": z,
                            "metric": name,
                            "first": own[0],
                            "second": own[1],
                            "refFirst": ref[0],
                            "refSecond": ref[1],
                            "net": sum(own) - sum(ref),
                            "label": result,
                            "both": int(
                                all(classify((x, x), (y, y)) == result for x, y in zip(own, ref, strict=True))
                            ),
                        }
                    )
    tables["history"].append(
        {"scope": "secure-" + title, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
    )
