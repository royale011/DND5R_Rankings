"""Check both endpoints, each individual and every counterfactual before estimating any margin."""

import json
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product

from strength.adventure import lane_trio_report as previous
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.margin_review import classify

if __package__:
    from . import volunteer_crew as crew
else:
    import volunteer_crew as crew

base = crew.base
REF = ("Ref", "replacement", "")
BOOK = ROOT / "docs/work-notes/lane-20261221"
DAYS = base.tr.DAYS
MODES = base.tr.MODES


def retained():
    meta = json.loads((BOOK / "third.json").read_bytes())
    name, n, h = meta["files"][0]
    require(
        name == "trios.csv.gz"
        and n == 27456
        and sha((BOOK / name).read_bytes()) == h
        and meta["basis"] == previous.basis(),
        "changed old measurement",
    )
    rows = {}
    for r in data(BOOK / name):
        if r["arm"] != ("space" if r["day"] == "station" else "area"):
            continue
        k = (int(r["seed"]), r["role"], r["day"], r["grid"])
        require(k not in rows, "duplicate prior")
        rows[k] = [int(r[c]) for c in previous.FIELDS]
    require(len(rows) == 4576, "partial baseline")
    return rows


def suffix(raw, first):
    if not raw:
        return None
    stamp, stop, versions = raw
    require(
        type(stamp) is str
        and len(stamp) == 64
        and first["arrived"]
        and not first["task"],
        "unearned return",
    )
    if not versions:
        require(stop == "cleared" and first["clear"], "unsettled garrison")
        return None
    require(set(versions) in ({"wait"}, {"wait", "gate", "fork"}), "partial return")
    for tag, ev in versions.items():
        if "unseen" in ev:
            require(tag == "gate" and ev["unseen"] in range(4), "ungrounded travel")
            continue
        require(
            not ev["safe"] & ev["dead"]
            and ev["safe"] | ev["dead"] <= 15
            and ev["delay"] >= ev["rounds"],
            "missing people",
        )
        if tag == "wait":
            require(ev["method"] == "none", "paid without return")
        else:
            require(
                stop == "home"
                and ev["method"] in ("slot", "scroll")
                and (ev["method"] == "slot") == bool(ev["rank"])
                and ev["payer"] in range(4),
                "wrong payment",
            )
        if ev["met"]:
            require(
                ev["stop"] == "cleared"
                and ev["metNor"]
                and ev["norHP"] > 0
                and not ev["remaining"]
                and ev["deliveredBy"] in range(4)
                and ev["safe"] & (1 << ev["deliveredBy"]),
                "no delivery witness",
            )
    return versions.get("fork", versions["wait"])


def details(raw):
    require(
        len(raw) == len(base.DETAIL) and all(type(n) is int and n >= 0 for n in raw),
        "invalid evidence",
    )
    z = Counter(dict(zip(base.DETAIL, raw, strict=True)))
    state = base.Status.reconcile(15, z["confirmed"], z["loss"])
    require(
        tuple(x.bit_count() for x in (state.safe, state.dead, state.open))
        == (z["safe"], z["dead"], z["open"]),
        "invalid survival",
    )
    return z


def entry(d, hero, x, ability=(), after=None, *, resolved=False):
    z = details(x)
    stat = dict(zip(crew.METRICS, ability, strict=True)) if ability else {}
    outcome = suffix(after, z)
    ready = d == "station"
    final = outcome["met"] if outcome else z["task"]
    if stat:
        require(
            stat["delivery"] == final
            and stat["opportunity"] == stat["shot"] + stat["melee"] + stat["noShot"],
            "missing weapon",
        )
    if ready:
        require(
            z["patrol"] <= 3
            and z["task"] <= z["reach"] <= z["clear"] <= z["arrived"] <= 1
            and not z["den"],
            "invalid fort",
        )
        if resolved:
            require(
                bool(after) == bool(z["arrived"] and not z["task"]), "missing garrison"
            )
    else:
        require(
            z["task"]
            <= z["reach"]
            <= z["departed"]
            <= z["acquired"]
            <= z["ready"]
            <= z["mouth"]
            <= z["den"]
            <= 1
            and not after
            and z["task"] == int(z["safe"] > 0),
            "unearned portal",
        )
    safe, dead = (
        (outcome["safe"], outcome["dead"]) if outcome else (z["confirmed"], z["loss"])
    )
    state = base.Status.reconcile(15, safe, dead)
    n = safe.bit_count()
    own = bool(safe & (1 << hero))
    early = z["patrol"] if ready else 3 * z["acquired"]
    return Counter(
        count=1,
        first=early,
        finish=final,
        saved=n,
        dead=dead.bit_count(),
        open=state.open.bit_count(),
        selfSafe=int(own),
        friends=n - own,
        all=int(n == 4),
        residual=early * (1 - final),
        late=final - z["task"],
        changed=int(bool(outcome and outcome["met"] and outcome["recovered"])),
        evidence=z["arrived"] if ready else z["mouth"],
        immediate=z["task"],
        attempt=int(bool(after and "fork" in after[2])),
        returned=int(bool(outcome and outcome["back"])),
        gate=int(bool(after and after[2].get("gate", {}).get("back"))),
        direct=int(bool(after and after[2].get("gate", {}).get("met"))),
        spent=z["slots"],
        shots=stat.get("shot", 0),
        melee=stat.get("melee", 0),
        generated=stat.get("generated", 0),
        noShot=stat.get("noShot", 0),
        woke=outcome["woke"] if outcome else 0,
        delay=outcome["delay"] if outcome and outcome["met"] else 0,
        via=z["portal"],
        missing=z["late"],
        observed=int(bool(outcome)),
        noMore=int(bool(outcome and outcome["stop"] == "fallen")),
        missingGate=int(bool(after and "unseen" in after[2].get("gate", {}))),
    )


def report(totals, order):
    rows = []
    for (part, m, d, k, arm), counts in sorted(totals.items()):
        ref = totals[part, m, d, REF, "live"]
        weight = 572 if part == "all" else 286
        require(
            counts["count"] == ref["count"] == weight
            and counts["saved"] + counts["dead"] + counts["open"] == 4 * weight,
            "unpaired",
        )
        item = dict(batch=part, grid=m, day=d, index=order.index(k), arm=arm, **counts)
        for j in (
            "first",
            "finish",
            "saved",
            "dead",
            "open",
            "selfSafe",
            "friends",
            "all",
            "residual",
            "immediate",
        ):
            item[j + "Net"] = counts[j] - ref[j]
        rows.append(item)
    return rows


def sensitivity(totals, order):
    # Partial credit is hypothetical. The same rescued person is never
    # counted twice. Compare both guards on a whole party, never condition
    # on successful uptake or on a favourable draw.
    cases = []
    for grid, day in product(MODES, DAYS):
        for i, j in combinations(range(1, len(order)), 2):
            line = {"grid": grid, "day": day, "i": i, "j": j}
            for part in ("a", "b", "all"):
                a, b = [totals[part, grid, day, order[n], "live"] for n in (i, j)]
                base = 3 * (a["finish"] - b["finish"])
                change = a["residual"] - b["residual"]
                line[part + "base"] = base
                line[part + "change"] = change
                line[part + "cross"] = (
                    str(F(-base, change)) if base * (base + change) < 0 else ""
                )
            if (
                line["allcross"]
                or line["across"]
                or line["bcross"]
                or not line["allbase"]
                and line["allchange"]
            ):
                cases.append(line)
    return cases


def switches(groups, order):
    changes = []
    for part, m, d in product(("a", "b", "all"), MODES, DAYS):
        compare = [("immediate", "finish"), ("first", "finish")]
        for a, b in compare:
            factor = 3 if a == "first" else 1
            prev = groups[part, m, d, REF, "live"]
            baseline = factor * prev[b] - prev[a]
            for ix, key in enumerate(order[1:], 1):
                g = groups[part, m, d, key, "live"]
                diff = factor * g[b] - g[a]
                label = classify((diff, diff), (baseline, baseline))
                changes.append(
                    {
                        "batch": part,
                        "grid": m,
                        "day": d,
                        "index": ix,
                        "start": a,
                        "end": b,
                        "units": factor,
                        "own": diff,
                        "ref": baseline,
                        "net": diff - baseline,
                        "trend": label,
                    }
                )
    return changes
