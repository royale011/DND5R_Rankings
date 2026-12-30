"""Targeted contrasts and independent openings never become extra votes."""

import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import choice_balance as model
from . import choice_extra as extra
from . import choice_probe as probe
from . import choice_review as review
from .chain_catalog import require


def expanded(paths, plans, tables):
    levels = {}
    measured = 0
    for level in extra.LEVELS:
        receipt = json.loads((paths / f"{level}.json").read_bytes())
        require(
            receipt["samples"] == extra.SAMPLES
            and receipt["level"] == level
            and set(receipt["evidence"]) == {*review.names, extra.ALTERNATE}
            and receipt["prepared"] == extra.missile(level)["prepared"],
            "unregistered sample",
        )
        measured += receipt["measured"]
        baseline = {}
        for name, group in sorted(receipt["evidence"].items()):
            require(len(group) == 20, "missing jobs")
            for index, (task, team, seed, x, y, cost) in enumerate(group):
                require(
                    seed == extra.SEEDS[index % 2]
                    and team == ("mixed", "bard")[(index % 4) // 2]
                    and task
                    == 5 * (next(i for i, (a, b) in enumerate(review.LEVELS, 1) if a <= level <= b) - 1)
                    + index // 4
                    and baseline.setdefault(index, y) == y,
                    "unmatched ordinary replacement",
                )
                net = (review.unit(x[0]) - review.unit(y[0])) * 100
                levels[name, level, index] = net
                tables["more"].append(
                    {
                        "level": level,
                        "task": task,
                        "team": team,
                        "seed": seed,
                        "path": name,
                        "party": x[0],
                        "ref": y[0],
                        "net": float(net),
                        "samples": extra.SAMPLES,
                        "missile": sum(v for k, v in cost.items() if k.startswith("observed/Magic Missile/")),
                        "sleep": sum(v for k, v in cost.items() if k.startswith("observed/Sleep/")),
                    }
                )
    for group, span in [("level", [n]) for n in extra.LEVELS] + [("tier", range(5, 11))]:
        for j in (0, 1, 2):
            jobs = [(n, i) for n in span for i in range(20) if not j or i % 2 == j - 1]
            rates = {k: sum(levels[k, n, i] for n, i in jobs) / len(jobs) for k in review.names}
            tag = str(2 if group == "tier" else span[0])
            review.point(
                tables, plans, review.label("large", group, tag, "paired", "full", j, "score"), rates
            )
            if max(span) > 10:
                continue
            alternative = sum(levels[extra.ALTERNATE, n, i] for n, i in jobs) / len(jobs)
            old = rates["Wizard/pressure/cage"]
            require(old == rates["Wizard/pressure/travel"], "pre-choice effect")
            original = review.readouts(plans, rates)
            alt = review.readouts(
                plans, {k: alternative if k.startswith("Wizard/pressure/") else v for k, v in rates.items()}
            )
            tables["alternative"].append(
                {
                    "scope": group,
                    "group": tag,
                    "batch": j,
                    "sleep": float(old),
                    "missile": float(alternative),
                    "change": float(alternative - old),
                    "originalGap": float(original["difference"].point),
                    "probeGap": float(alt["difference"].point),
                }
            )
    return measured


def alternative_plan(original):
    # No regrouping from results. This is the announced alternative
    # comparison of a direct-damage role versus two utility approaches.
    entries = []
    for p in original["Wizard"].paths.values():
        family = "offense" if p.decisions[0] == "damage" else "utility"
        entries.append(model.Route(p.path, (family, *p.decisions), p.history))
    return {"Bard": original["Bard"], "Wizard": model.Schedule(entries)}


def validate_sample(records, modes, plans, tables):
    expected = set(
        product(
            [*review.names, "Ref", *[k + "/test" for k in review.names if k.startswith("Wizard/")]], modes
        )
    )
    totals = defaultdict(Counter)
    for (seed, seats, trio), (s, rows) in zip(sorted(probe.cases()), records, strict=True):
        require(
            s == seed and len(rows) == len(expected) and {(k, m) for k, m, *_ in rows} == expected,
            "absent new start",
        )
        openings = {(k, m): v for k, m, *v in rows}
        for (k, m), v in openings.items():
            win, fit, wait, loss, arrived, together, returning, dead, blast, missile, web, ray = v
            require(
                0 <= together <= arrived <= fit + wait + loss <= win <= 1
                and returning + dead <= 4
                and (not k.endswith("/test") or k.startswith("Wizard/")),
                "unexpected party",
            )
            a = totals[k, m, s // 10000]
            a.update(
                n=1,
                clear=win,
                allReady=fit,
                wait=wait,
                short=loss,
                delivered=arrived,
                returned=together,
                crossed=returning,
                dead=dead,
                static=blast,
                missile=missile,
                web=web,
                ray=ray,
            )
            if k.endswith("/test"):
                old = openings[k.removesuffix("/test"), m]
                a.update(gain=int(arrived > old[4]), lost=int(arrived < old[4]))
        for m, arm in product(modes, ("cage", "travel")):
            require(
                openings["Wizard/pressure/" + arm, m] == openings["Wizard/safety/" + arm, m],
                "revisit observed tie",
            )
    for (name, m, b), r in sorted(totals.items()):
        require(r["n"] == 286, "unpaired sample")
        fields = (
            "n",
            "clear",
            "allReady",
            "wait",
            "short",
            "delivered",
            "returned",
            "crossed",
            "dead",
            "static",
            "missile",
            "web",
            "ray",
            "gain",
            "lost",
        )
        tables["challenge"].append(
            {
                "path": name,
                "mode": m,
                "batch": b,
                **{f: r[f] for f in fields},
                "net": r["delivered"] - totals["Ref", m, b]["delivered"],
            }
        )
    alt = alternative_plan(plans)
    for m in sorted(modes):
        for b in (0, *probe.PANELS):
            ids = (b,) if b else probe.PANELS
            weights = {
                k: F(
                    100 * sum(totals[k, m, v]["delivered"] - totals["Ref", m, v]["delivered"] for v in ids),
                    len(ids) * 286,
                )
                for k in review.names
            }
            for method, p in (("declared", plans), ("binary", alt)):
                value = review.readouts(p, weights)
                tables["grouping"].append(
                    {
                        "mode": m,
                        "batch": b,
                        "plan": method,
                        "bard": float(value["Bard"].point),
                        "wizard": float(value["Wizard"].point),
                        "difference": float(value["difference"].point),
                        "low": float(value["difference"].low),
                        "high": float(value["difference"].high),
                    }
                )
