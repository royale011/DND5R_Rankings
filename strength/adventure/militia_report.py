"""Refuse missing observations, changed sources or broken paired trials. No scoring writes."""

import csv
import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as prior
from . import militia_confirm as holdout
from . import militia_order as ordering
from . import militia_replay as m
from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "militia_sources.json"
HISTORY = ROOT / "docs/work-notes/ironrot-20261219/history.csv"
PAIRS = (
    ("old", "continue"),
    ("continue", "react"),
    ("guideOnly", "react"),
    ("react", "last"),
    ("react", "exposed"),
    ("react", "spread"),
    ("noStep", "staged"),
    ("react", "staged"),
    ("leftRisk", "left"),
    ("crowd", "crowdRisk"),
    ("crowdRisk", "resist"),
    ("waveFixed", "wave"),
    ("waveNoSigns", "wave"),
    ("waveNoAid", "wave"),
    ("wave", "waveLate"),
    ("waveSpent", "wave"),
    ("waveSelf", "wave"),
    ("waveSpellSpent", "waveSpell"),
    ("waveSpellSelf", "waveSpell"),
    ("wave", "waveLast"),
    ("waveCrowd", "waveRisk"),
    ("wave", "waveSpell"),
    ("waveConserve", "waveOne"),
    ("wave", "waveOne"),
    ("waveOne", "waveSpell"),
    ("waveSpellBlind", "waveSpell"),
    ("waveSilent", "waveSpell"),
    ("noCounter", "waveSpell"),
    ("waveSpell", "waveSpellLast"),
    ("waveSpell", "waveSpellRisk"),
    ("earlyClaws", "earlyRisk"),
    ("earlyRisk", "warned"),
    ("warnedNoCounter", "warned"),
)
MEASURES = (
    "down",
    "own",
    "others",
    "acted",
    "ownActed",
    "othersActed",
    "readyAfter",
    "pending",
    "allDisabled",
    "noActions",
    "noneReady",
    "recoveredAction",
    "guardAfter",
    "stunned",
    "counter",
    "prevented",
    "hostileSpells",
    "flashes",
    "allyFlash",
    "rerolls",
    "changedSave",
)
STUDIES = (
    "old",
    "react",
    "wave",
    "waveConserve",
    "waveSpent",
    "waveSelf",
    "waveSpellSpent",
    "waveSpellSelf",
    "waveOne",
    "waveSpell",
    "waveSpellBlind",
    "earlyClaws",
    "earlyRisk",
    "warned",
)


def verify():
    prior.verify()
    doc = json.loads(PINS.read_bytes())
    require(
        sha(prior.PINS.read_bytes()) == doc["chapter"] and sha(HISTORY.read_bytes()) == doc["prior"],
        "review previous comparisons",
    )
    require(
        len(doc["refs"]) == len({(f, k) for f, k, h in doc["refs"]}) == doc["count"] == 47,
        "incomplete rule list",
    )
    for f, k, h in doc["refs"]:
        require(digest(read(f, k)) == h, "reread " + f + k)
    require(len(doc["additional"]) == len({(f, i) for f, i, _ in doc["additional"]}) == 5, "special sources")
    for f, i, h in doc["additional"]:
        path = (ROOT / f).resolve()
        require(
            path.is_relative_to(ROOT / "5etools-homebrew")
            and digest(json.loads(path.read_bytes())["subclassFeature"][i]) == h,
            "unverified special source",
        )
    return doc


def validate(r, arm, n):
    require(all(type(v) is int and v >= 0 for v in r.values()), "bad totals")
    require(
        r["own"] + r["others"] == r["down"] <= 4 * n
        and r["dancerOwn"] + r["dancerOthers"] == r["dancerDown"] <= r["down"]
        and r["ownActed"] + r["othersActed"] == r["acted"] <= 4 * n
        and r["pending"] + r["revived"] == r["down"],
        "lost seat or two revivals",
    )
    require(
        r["guardDown"] <= r["guardAfter"] <= n
        and r["readyAfter"] <= 4 * n - r["pending"]
        and r["noActions"] <= r["allDisabled"] <= n
        and r["noneReady"] <= r["noActions"]
        and r["noActions"] == r["noneReady"] + r["missedButReady"],
        "timing or recovery",
    )
    require(
        r["hostileSpells"] <= arm.budget * n
        and r["pummels"] + r["hostileSpells"] <= 2 * n - r["alliesMiss"]
        and r["counter"] <= r["hostileSpells"]
        and r["prevented"] <= r["counter"]
        and r["stunned"] + r["slowed"] + r["prevented"] <= r["hostileSpells"],
        "extra spell or target",
    )
    require(
        r["switchOnSave"] <= r["guardResistsOtherFails"]
        and sum(r["first" + k] for k in ("Hero", "Guard", "Guide", "Fourth")) <= n
        and r["attacks"] <= 4 * n
        and r["pincers"] <= 4 * n - 2 * r["alliesMiss"]
        and r["friendsLost"] <= r["friendsHit"] <= 2 * n,
        "excess attacks",
    )
    require(
        r["allyFlash"] <= r["flashes"] <= 2 * n
        and r["rerolls"] <= 2 * n
        and r["changedSave"] <= r["flashes"] + r["rerolls"],
        "extra intervention",
    )
    if arm.intervention == "spent":
        require(not (r["flashes"] or r["rerolls"]), "already spent resource")
    if arm.intervention == "self":
        require(not r["allyFlash"], "helped someone else")
    if not arm.follow and not arm.first_pair:
        require(not (r["hostileSpells"] or r["pincers"] or r["pummels"]), "extra turn")
    if arm.hold:
        require(not (r["pincers"] or r["pummels"]), "ranged claws")


def readback(raw, boards, expected):
    require(len(raw) == len(expected) == 1096, "missing a party")
    by = {}
    cases = {grid + "/" + label for grid in boards for label in m.ARMS}
    for key, records in raw:
        require(
            tuple(key) in expected and tuple(key) not in by and tuple(b for b, r in records) == m.BATCHES,
            "wrong key or seeds",
        )
        for b, r in records:
            require(r.keys() == cases, "missing arm")
            for k, t in r.items():
                validate(t, m.ARMS[k.split("/")[1]], m.COUNT)
            for grid in boards:
                require(r[grid + "/continue"] == r[grid + "/noSigns"], "inferred private save")
                c = r[grid + "/react"]
                require(c["switchOnSave"] == c["guardResistsOtherFails"], "unexplained focus")
        by[tuple(key)] = dict(records)
    return by


def both(x, name):
    u = Counter()
    for r in x.values():
        u.update(r[name])
    return u


def compare(rows, grid, other):
    changes = Counter()
    opposite = []
    means = []
    n = m.COUNT * len(m.BATCHES)

    def tag(mode, k):
        return mode + "/" + k

    for key, series in rows.items():
        ref = rows[prior.REF + (key[3],)]
        for label in STUDIES:
            a = both(series, tag(grid, label))
            b = both(ref, tag(grid, label))
            values = prior.delta(
                {k: F(a[k], n) for k in MEASURES},
                {k: F(b[k], n) for k in MEASURES},
                set(MEASURES) - {"own", "ownActed", "allDisabled", "noActions", "noneReady", "guardAfter"},
            )
            means.append({**prior.named(key), "arm": label, **values})
        if key[1] == "replacement":
            continue
        cases = [(tag(grid, x), tag(grid, y)) for x, y in PAIRS]
        if other:
            cases.extend((tag(grid, k), tag(other, k)) for k in m.ARMS)
        for start, end in cases:
            for metric in ("down", "acted", "noActions", "readyAfter", "pending"):

                def shift(t, start=start, end=end, metric=metric):
                    return t[end][metric] - t[start][metric]

                moves = [(shift(series[b]), shift(ref[b])) for b in m.BATCHES]
                x, y = map(sum, zip(*moves, strict=True))
                flag = classify((x, x), (y, y))
                changes[key[3], metric, start + " -> " + end, flag] += 1
                if flag.startswith("opposite"):
                    repeat = all(classify((a, a), (b, b)) == flag for a, b in moves)
                    opposite.append(
                        {
                            **prior.named(key),
                            "metric": metric,
                            "start": start,
                            "end": end,
                            "own": x,
                            "substitute": y,
                            "net": x - y,
                            "bothBatches": repeat,
                        }
                    )
    return means, prior.summarize(changes, "contact"), opposite


def sanity(rows, gold):
    expected = set(product(holdout.NAMES, ("Bard", "Ref"), holdout.CHECKS, holdout.SEEDS))
    index = {(r["identity"], r["anchor"], r["arm"], r["batch"]): r for r in rows}
    require(index.keys() == expected and len(index) == len(rows), "incomplete confirmation")
    for (k, a, label, b), r in index.items():
        n = r["count"]
        require(n == holdout.COUNT, "wrong sample size")
        base = index[k, a, "wave", b]
        require(r["noActions"] - base["noActions"] == r["newLock"] - r["avoidLock"], "incorrect pairing")
        validate(
            {h: z for h, z in r.items() if h not in ("identity", "role", "variant", "arm", "anchor")},
            m.ARMS[label],
            n,
        )
    checks = []
    for metric, p in gold.items():
        label = "old" if metric == "guardDown" else "react"
        sample = sum(index["Ref", "Ref", label, b][metric] for b in holdout.SEEDS)
        size = holdout.COUNT * len(holdout.SEEDS)
        require((F(sample, size) - p) ** 2 <= 25 * p * (1 - p) / size, "inspect sampling: " + metric)
        checks.append(
            {
                "arm": label,
                "metric": metric,
                "exact": str(p),
                "rate": prior.percent(p),
                "observed": sample,
                "count": size,
                "observedRate": prior.percent(F(sample, size)),
            }
        )
    return checks


def extra_comparisons(rows, opens, active, primary):
    # Compare only like durations, never turn opportunity against end-of-day survival.
    counts = Counter()
    opposite = []
    for tag, data, conditions, baseline, columns in (
        (
            "confirmation",
            rows,
            holdout.CHECKS,
            "wave",
            ("down", "acted", "noActions", "readyAfter", "pending"),
        ),
        ("initiative", opens, ordering.CASES, "coordinate", ("none", "still", "personal", "regained")),
    ):
        idx = {
            (v["anchor"], v["identity"], v.get("grid", primary), v.get("arm", v.get("case")), v["batch"]): v
            for v in data
        }
        pairs = [(primary, baseline, primary, key) for key in conditions if key != baseline]
        if tag == "initiative":
            pairs.extend((primary, k, g, k) for k in conditions for g in active if g != primary)
        for anchor, k, (a, start, b, end), metric in product(("Ref", "Bard"), holdout.NAMES, pairs, columns):
            if k == "Ref":
                continue
            moves = []
            for seed in holdout.SEEDS:
                pair = []
                for role in (k, "Ref"):
                    av = idx[anchor, role, a, start, seed][metric]
                    bv = idx[anchor, role, b, end, seed][metric]
                    pair.append(bv - av)
                moves.append(pair)
            x, y = map(sum, zip(*moves, strict=True))
            flag = classify((x, x), (y, y))
            left = tag + "/" + a + "/" + start
            right = tag + "/" + b + "/" + end
            counts[tag, anchor, metric, left + " -> " + right, flag] += 1
            if flag.startswith("opposite"):
                opposite.append(
                    {
                        **prior.named((k, "base", "", anchor)),
                        "metric": metric,
                        "start": left,
                        "end": right,
                        "own": x,
                        "substitute": y,
                        "net": x - y,
                        "bothBatches": all(classify((c, c), (d, d)) == flag for c, d in moves),
                    }
                )
    directions = []
    for tag in ("confirmation", "initiative"):
        directions.extend(prior.summarize(Counter({k[1:]: v for k, v in counts.items() if k[0] == tag}), tag))
    require(
        sum(d["opposite-up"] + d["opposite-down"] for d in directions) == len(opposite), "unmatched holdout"
    )
    return directions, opposite


def findings(directions):
    with HISTORY.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for tag, anchor in product(("contact", "confirmation", "initiative"), ("Ref", "Bard")):
        totals = {
            k: sum(r[k] for r in directions if r["anchor"] == anchor and r["study"] == tag) for k in LABELS
        }
        rows.append({"scope": tag + "-" + anchor, "n": sum(totals.values()), **totals})
    return rows


def order_checks(folder, pins, active, primary, new):
    rows = json.loads((folder / "order.json").read_bytes())
    edge = json.loads((folder / "edge.json").read_bytes())
    require(digest([rows, edge]) == pins["sequence"], "inspect timeline")
    expected = set(product(holdout.NAMES, ("Bard", "Ref"), active, ordering.CASES, holdout.SEEDS))
    idx = {(r["identity"], r["anchor"], r["grid"], r["case"], r["batch"]): r for r in rows}
    require(idx.keys() == expected and len(idx) == len(rows), "missing initiative panel")
    for r in rows:
        n = r["count"]
        require(
            n == holdout.COUNT
            and n == r["partyFirst"] + r["oneFirst"] + r["bothFirst"]
            and n == r["withTurn"] + r["none"]
            and r["none"] == r["regained"] + r["still"] == r["noneOne"] + r["noneBoth"]
            and r["withTurn"] == sum(r[k] for k in ("personal", "guard", "guide", "fourth"))
            and r["noneOne"] <= r["oneFirst"]
            and r["noneBoth"] <= r["bothFirst"]
            and r["downAll"] <= r["still"],
            "inconsistent initiative order",
        )
    require(
        len(edge)
        == sum(
            x["noneReady"]
            for x in new
            if (x["identity"], x["anchor"], x["arm"]) == ("Fighter", "Ref", "waveSpell")
        ),
        "incomplete follow-up",
    )
    require(
        all(
            v["uses"] == 2
            and v["wis"] + v["level"] + v["indomitable/dance/0"] < 18
            and v["wis"] + v["level"] + v["indomitable/again/0"] < 18
            for v in edge
        ),
        "other source of repeated failure",
    )
    pool = {}
    for (k, a, g, case, b), r in idx.items():
        pool.setdefault((k, a, g, case), Counter()).update(
            {u: v for u, v in r.items() if type(v) == int and u != "batch"}
        )
    result = []
    for (k, a, g, case), vals in pool.items():
        ref = pool["Ref", a, g, case]
        columns = (
            "withTurn",
            "none",
            "noneOne",
            "noneBoth",
            "regained",
            "still",
            "personal",
            "partyFirst",
            "bothFirst",
        )
        result.append(
            {
                "identity": k,
                "anchor": a,
                "grid": g,
                "case": case,
                **prior.delta(
                    {q: F(vals[q], vals["count"]) for q in columns},
                    {q: F(ref[q], ref["count"]) for q in columns},
                    set(),
                ),
            }
        )
    for ties, case in ((True, "coordinate"), (False, "allyTies")):
        exact = holdout.initiative(ties)
        rates = {
            "bothFirst": exact["dance"] + exact["pair"],
            "guideAlone": exact["danceGuide"] + exact["pairGuide"],
        }
        obs = pool["Ref", "Ref", primary, case]
        n = obs["count"]
        for k, p in rates.items():
            require((F(obs[k], n) - p) ** 2 <= 25 * p * (1 - p) / n, "initiative: " + k)
    return rows, edge, result


def build(root, body, casts, hands, prices, results, fresh, folder, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "write outside checkout")
    pins = verify()
    cards = m.load(root, body, casts, hands, prices, m.SIGNATURE)
    panels, selection = m.geometry.build()
    active = [k for k in panels if k not in selection["quarantined"]]
    primary = selection["primary"]
    cases = {t[0]: t for t in m.tasks(cards)}
    raw = json.loads((results / "sums.json").read_bytes())
    new = json.loads((fresh / "fresh.json").read_bytes())
    require(digest(raw) == pins["raw"] and digest(new) == pins["fresh"], "inspect changed runs")
    by = readback(raw, active, cases)
    means, directions, opposite = compare(by, primary, next((k for k in active if k != primary), None))
    require(
        sum(sum(r[f] for f in ("opposite-up", "opposite-down")) for r in directions) == len(opposite),
        "missing disagreement",
    )
    control = cases[prior.REF + ("Ref",)]
    team = tuple(x.hand for x in m.draw(control, 90))
    exact = holdout.exact(team, panels[primary]["packed-distant"])
    checks = sanity(new, exact)
    rolls, edge, order = order_checks(folder, pins, active, primary, new)
    more, details = extra_comparisons(new, rolls, active, primary)
    directions.extend(more)
    opposite.extend(details)
    clock = [
        {
            "ties": side,
            "monsters": which,
            **{k: prior.percent(p) for k, p in holdout.initiative(side == "enemy", which == "dance").items()},
        }
        for side, which in product(("enemy", "party"), ("dance", "pair"))
    ]
    events = [
        {**prior.named(key), "batch": b, "arm": label, "count": m.COUNT, **values}
        for key, row in by.items()
        for b, r in row.items()
        for label, values in sorted(r.items())
    ]
    sample = {}
    for name in ("react", "continue", "wave", "waveSpell"):
        arm = m.ARMS[name]
        z = m.Encounter(panels[primary][arm.plan.board], arm.plan)
        sample[name] = m.run(z, arm, m.draw(control, 90), m.tape(90), trace=True)
    out.mkdir()
    tables = {
        "rolls": rolls,
        "edge": edge,
        "order": order,
        "counts": events,
        "contact": means,
        "confirm": new,
        "exact": checks,
        "initiative": clock,
        "directions": directions,
        "opposite": opposite,
        "history": findings(directions),
    }
    entries = [
        prior.save(out, k, v, compress=k in {"opposite", "counts", "contact"}) for k, v in tables.items()
    ]
    code = (
        "militia_report.py",
        "militia_order.py",
        "militia_saves.py",
        "militia_positions.mjs",
        "militia_positions.py",
        "militia_replay.py",
        "abveku.py",
        "enemy_decisions.py",
        "militia_hands.py",
        "militia_aid.py",
        "militia_pressure.py",
        "militia_confirm.py",
        "militia_exchange.py",
        "grid_geometry.mjs",
        "grid_policy.py",
        "ironrot_grid.py",
        "chapter_trials.py",
        "chapter_hands.py",
        "landro_return.py",
        "margin_review.py",
        "social_report.py",
    )
    audit = {
        "script": {s: sha((HERE / s).read_bytes()) for s in code},
        "sources": sha(PINS.read_bytes()),
        "rankEligible": False,
        "records": len(by),
        "tables": entries,
        "batches": list(m.BATCHES),
        "fresh": list(holdout.SEEDS),
        "count": m.COUNT,
        "confirmCount": holdout.COUNT,
        "selection": selection,
        "geometry": digest(panels),
        "cardPrices": m.SIGNATURE,
        "example": {"seed": 90, "party": "Ref/Ref", "runs": sample},
    }
    (out / "audit.json").write_text(json.dumps(audit, sort_keys=True, indent=2) + "\n", encoding="utf8")
    return [(name, n) for name, n, _ in entries]


if __name__ == "__main__":
    print(build(*map(Path, sys.argv[1:])))
