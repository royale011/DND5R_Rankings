"""Four-person roster and approach diagnostics. All differences precede rounding."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from math import sqrt
from pathlib import Path
from statistics import mean

from strength.storage import ROOT

from . import chapter_trials as tab
from . import fort_report as previous
from . import watch_day as day
from . import watch_panels as panels
from . import watch_signal as signal
from . import watch_support as support
from . import watch_swap as swap
from . import watch_teams as teams
from . import watch_track as track
from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "watch_sources.json"
HISTORY = ROOT / "docs/work-notes/fort-20261219/history.csv"
NAMES = teams.OPTIONS
SCOPES = ("trios", "fixed", "approach", "stress", "day", "swap", "variants", "pursuit", "cover")
RATES = ("court", "roof", "opened", "selfUp", "selfDead", "outAll", "norUp")
BINS = ("20-60", "65-100", "105-120", "125-165", "170-200", "205-320", "325-400")


WATCH = (
    "watch_carry.py",
    "watch_cover.py",
    "watch_day.py",
    "watch_join.py",
    "watch_panels.py",
    "watch_pursuit.py",
    "watch_recovery.py",
    "watch_report.py",
    "watch_signal.mjs",
    "watch_signal.py",
    "watch_support.py",
    "watch_swap.py",
    "watch_teams.py",
    "watch_track.mjs",
    "watch_track.py",
    "watch_trail.py",
)


def verify():
    previous.verify()
    spec = json.loads(PINS.read_bytes())
    require(
        sha(previous.PINS.read_bytes()) == spec["previous"]
        and sha(HISTORY.read_bytes()) == spec["history"]
        and sha(HISTORY.with_name("audit.json").read_bytes()) == spec["audit"],
        "prior evidence changed",
    )
    require(
        len(spec["refs"]) == len({(f, p) for f, p, _ in spec["refs"]}) == 51
        and set(spec["runs"]) == set(SCOPES),
        "missing observations",
    )
    for f, p, h in spec["refs"]:
        require(digest(read(f, p)) == h, "inspect " + f + p)
    return spec


def pp(delta, n):
    return f"{100 * delta / n:.5f}"


def err(total, squares, n):
    return f"{100 * sqrt(max(0, (n * squares - total * total) / (n * n * (n - 1)))):.5f}"


def label(a, b):
    return classify((a, a), (b, b))


def audit_teams(raw, modes, tables):
    expected = set(product(teams.TRIOS, teams.BATCHES))
    subjects = defaultdict(Counter)
    for members, batch, case in raw:
        trio = tuple(members)
        require((trio, batch) in expected and set(case) == set(modes), "duplicate or missing trio")
        expected.remove((trio, batch))
        for m, group in case.items():
            require(set(group) == set(NAMES), "incomplete comparison")
            for cls, values in group.items():
                baseline = group["Ref"]
                for metric in teams.PAIRS:
                    bit = values[metric + "Bits"]
                    ref = baseline[metric + "Bits"]
                    require(
                        0 <= bit < 2**24
                        and bit.bit_count() == values[metric]
                        and (bit & ~ref).bit_count() == values[metric + "Win"]
                        and (ref & ~bit).bit_count() == values[metric + "Loss"],
                        "lost opening",
                    )
                require(
                    values["opened"] <= values["clear"] <= values["roof"] <= values["court"] <= 24,
                    "invalid path",
                )
                subjects[trio, m, cls].update({k: v for k, v in values.items() if not k.endswith("Bits")})
    require(not expected, "missing roster")
    for m, trio in product(modes, teams.TRIOS):
        baseline = subjects[trio, m, "Ref"]
        counts = Counter()
        for cls in teams.CLASSES:
            r = subjects[trio, m, cls]
            counts.update(r)
            tables["screen"].append(
                {
                    "mode": m,
                    "trio": "/".join(trio),
                    "subject": cls,
                    "sameClass": int(cls in trio),
                    "n": 48,
                    **r,
                    **{h + "Ref": baseline[h] for h in teams.PAIRS},
                }
            )
        tables["trios"].append(
            {
                "mode": m,
                "trio": "/".join(trio),
                "reduced": int(trio in panels.REDUCED),
                "n": 13 * 48,
                "refN": 48,
                "ref": baseline["opened"],
                "court": counts["court"],
                "roof": counts["roof"],
                "confirmed": counts["opened"],
                "netPP": pp(counts["opened"] - 13 * baseline["opened"], 13 * 48),
                "window": counts["window"],
            }
        )
    for mode, who in product(modes, teams.CLASSES):
        for tag in ("all", "balanced", "two", "with", "without"):
            sel = {
                "all": teams.TRIOS,
                "balanced": panels.REDUCED,
                "two": teams.ORIGINAL,
                "with": [g for g in teams.TRIOS if who in g],
                "without": [g for g in teams.TRIOS if who not in g],
            }[tag]
            n = len(sel) * 48
            values = {"mode": mode, "subject": who, "scope": tag, "groups": len(sel), "n": n}
            for h in ("court", "roof", "opened"):
                own = sum(subjects[g, mode, who][h] for g in sel)
                ref = sum(subjects[g, mode, "Ref"][h] for g in sel)
                values.update({h: own, h + "Ref": ref, h + "NetPP": pp(own - ref, n)})
            tables["repeated"].append(values)


def duration_band(feet):
    require(15 <= feet <= 400 and feet % 5 == 0, "outside validated road")
    return BINS[sum(feet > k for k in (60, 100, 120, 165, 200, 320))]


def check_row(r):
    require(all(type(v) is int and v >= 0 for v in r.values()), "invalid observation")
    require(
        1 >= r["court"] >= r["roof"] >= r["clear"] >= r["opened"] == r["allied"] + r["force"],
        "unverified encounter",
    )
    require(
        r["selfUp"] + r["selfDying"] + r["selfStable"] + r["selfDead"] == 1
        and r["standing"] + r["stable"] + r["dead"] + r["dying"] == 4,
        "missing person",
    )
    if "seen" in r:
        require(
            r["feet"] <= r["seen"]
            and r["stun"] <= 2
            and r["over120"] == int(r["feet"] > 120)
            and r["prepSpent"] <= r["readyBuff"],
            "invalid cue",
        )


def inspect(raw, name, modes, tables):
    expected = {
        seed: (pos, trios)
        for batch in panels.BATCHES[name]
        for seed, pos, trios in panels.schedule(name, batch)
    }
    counts = defaultdict(Counter)
    bands = defaultdict(Counter)
    comparison = defaultdict(Counter)
    for seed, order, groups, record in raw:
        require(
            seed in expected
            and (tuple(order), {k: tuple(v) for k, v in groups.items()}) == expected.pop(seed),
            "changed formation",
        )
        require(
            set(record) == {"/".join(k) for k in product(groups, modes, panels.arms(name))},
            "missing scenario",
        )
        b = seed // 10000
        cache = {}
        for key, values in record.items():
            team, m, tag = key.split("/")
            fields = panels.STAGES if name == "fixed" else panels.METRICS
            group = [dict(zip(fields, r, strict=True)) for r in values]
            cache[team, m, tag] = group
            base = group[0]
            for cls, r in zip(NAMES, group, strict=True):
                check_row(r)
                value = counts[team, m, tag, b, cls]
                value.update(r)
                if name != "fixed":
                    require(r["seen"] == base["seen"] and r["heard"] == base["heard"], "unmatched cue")
                    value["nearer"] += r["feet"] < base["feet"]
                    value["farther"] += r["feet"] > base["feet"]
                    value["dRange"] += r["feet"] - base["feet"]
                    cell = bands[team, m, tag, cls == "Ref", duration_band(r["feet"])]
                    cell["n"] += 1
                    for t in (
                        "feet",
                        "seen",
                        "fired",
                        "foeAct",
                        "firstLoss",
                        "court",
                        "roof",
                        "opened",
                        "window",
                    ):
                        cell[t] += r[t]
                value["n"] += 1
                for h in RATES:
                    value[h + "More"] += r[h] > base[h]
                    value[h + "Less"] += r[h] < base[h]
        if name != "stress":
            for m, tag in product(modes, panels.arms(name)):
                for metric in ("opened", "court", "roof"):

                    def change(g, m=m, tag=tag, metric=metric, cache=cache):
                        panel = cache[g, m, tag]
                        return [r[metric] - panel[0][metric] for r in panel[1:]]

                    target = change("all")
                    left, right = change("A"), change("B")
                    for method, x in (
                        ("two", [(a + b) / 2 for a, b in zip(left, right, strict=True)]),
                        ("balanced", change("balanced")),
                        ("A", left),
                        ("B", right),
                    ):
                        diffs = [a - b0 for a, b0 in zip(x, target, strict=True)]
                        centre = mean(diffs)
                        for cls, q in zip((*teams.CLASSES, "average"), (*diffs, centre), strict=True):
                            c = comparison[m, tag, metric, method, cls]
                            c["n"] += 1
                            c["sum"] += q
                            c["squares"] += q * q
                            q = q - centre if cls != "average" else 0
                            c["relative"] += q
                            c["squared"] += q * q
    require(not expected, "missing comparison")
    for (team, m, a, reserve, band), r in sorted(bands.items()):
        tables["distance"].append(
            {"study": name, "group": team, "mode": m, "arm": a, "reserve": int(reserve), "band": band, **r}
        )
    for (mode, tag, metric, method, cls), r in sorted(comparison.items()):
        n = r["n"]
        tables["bias"].append(
            {
                "mode": mode,
                "arm": tag,
                "outcome": metric,
                "design": method,
                "subject": cls,
                "n": n,
                "shiftPP": pp(r["sum"], n),
                "pairedSE": err(r["sum"], r["squares"], n),
                "relativePP": pp(r["relative"], n),
                "relativeSE": err(r["relative"], r["squared"], n),
            }
        )
    batches = panels.BATCHES[name]
    pool = defaultdict(Counter)
    for (team, m, a, b, subject), v in sorted(counts.items()):
        require(v["n"] == panels.SIZES[name], "sample size")
        ref = counts[team, m, a, b, "Ref"]
        for h in RATES:
            require(v[h] - ref[h] == v[h + "More"] - v[h + "Less"], "unpaired net")
        tables[name + "-counts"].append(
            {"group": team, "mode": m, "arm": a, "batch": b, "subject": subject, **v}
        )
        pool[team, m, a, subject].update(v)
    for (t, m, a, who), r in sorted(pool.items()):
        y = pool[t, m, a, "Ref"]
        n = r["n"]
        tables["members"].append(
            {
                "study": name,
                "group": t,
                "mode": m,
                "arm": a,
                "subject": who,
                "n": n,
                **{
                    k: r[k]
                    for k in (
                        "court",
                        "roof",
                        "opened",
                        "window",
                        "selfUp",
                        "selfDead",
                        "selfDying",
                        "standing",
                        "dying",
                        "dead",
                        "slots",
                        "heals",
                    )
                },
                "ref": y["opened"],
                "netPP": pp(r["opened"] - y["opened"], n),
                "feet": r["feet"],
                "nearer": r["nearer"],
                "farther": r["farther"],
            }
        )
    for t, m, a in sorted({key[:3] for key in pool}):
        r = Counter()
        for who in teams.CLASSES:
            r.update(pool[t, m, a, who])
        ref = pool[t, m, a, "Ref"]
        n = r["n"]
        tables["stages"].append(
            {
                "study": name,
                "group": t,
                "mode": m,
                "arm": a,
                "n": n,
                **{
                    k: r[k]
                    for k in (
                        "court",
                        "roof",
                        "clear",
                        "opened",
                        "window",
                        "selfDead",
                        "standing",
                        "dying",
                        "dead",
                        "slots",
                        "heals",
                        "attempted",
                        "firstLoss",
                        "stun",
                        "seen",
                        "feet",
                        "heard",
                        "noiseFirst",
                        "over100",
                        "over120",
                        "fired",
                        "foeAct",
                        "fromPlan",
                        "walkOffered",
                        "nearer",
                        "farther",
                        "walkThenStep",
                        "readyBuff",
                        "prepSpent",
                        "preSlots",
                        "seenToContact",
                    )
                },
                "ref": ref["opened"],
                "refN": ref["n"],
                "netPP": pp(r["opened"] - 13 * ref["opened"], n),
            }
        )
    contrasts(counts, batches, name, RATES, tables)


def contrasts(samples, batches, study, metrics, tables):
    keys = sorted({k[:3] for k in samples})
    groups = {}
    for team, m, arm in keys:
        if team not in ("A", "B", "all", "balanced"):
            continue
        if (team == "balanced" or team == "A" or team == "B") and ("all", m, arm) in keys:
            groups["all", m, arm, team, m, arm] = 1
        if team == "B":
            groups["A", m, arm, team, m, arm] = 1
        if m == "alternating" and (team, "square", arm) in keys:
            groups[team, "square", arm, team, m, arm] = 1
        before = {
            "mountain": "hill",
            "bend": "hill",
            "rush": "hill",
            "stand": "hill",
            "openRush": "mountain",
            "openStand": "mountain",
            "buff": "hill",
            "quiet": "buff",
            "noStep": "hill",
            "openNoStep": "mountain",
            "treat": "raw",
            "prayer": "treat",
            "spareDice": "prayer",
            "high": "prayer",
            "fresh": "treat",
            "mage": "closed",
            "knight": "closed",
            "escort": "closed",
            "escortKnight": "escort",
            "escortMage": "escort",
        }.get(arm)
        if before and (team, m, before) in keys:
            groups[team, m, before, team, m, arm] = 1
    for group in groups:
        a, b = group[:3], group[3:]
        for h in metrics:
            counts = Counter()
            for subject in teams.CLASSES:
                diffs = []
                for point in batches:
                    own = samples[*b, point, subject][h] - samples[*a, point, subject][h]
                    ref = samples[*b, point, "Ref"][h] - samples[*a, point, "Ref"][h]
                    diffs.append((own, ref))
                x, y = map(sum, zip(*diffs, strict=True))
                how = label(x, y)
                counts[how] += 1
                if how.startswith("opposite"):
                    repeated = all(label(own, ref) == how for own, ref in diffs)
                    counts["repeated"] += repeated
                    tables["opposite"].append(
                        {
                            "study": study,
                            "before": "/".join(a),
                            "after": "/".join(b),
                            "metric": h,
                            "subject": subject,
                            "change": x,
                            "reference": y,
                            "net": x - y,
                            "n": sum(samples[*b, p, subject]["n"] for p in batches),
                            "bothBatches": int(repeated),
                        }
                    )
            tables["directions"].append(
                {
                    "study": study,
                    "before": "/".join(a),
                    "after": "/".join(b),
                    "metric": h,
                    **{k: counts[k] for k in LABELS},
                    "bothBatches": counts["repeated"],
                }
            )


def review_swap(records, modes, tables):
    expected = {s: p for b in swap.BATCHES for s, p in swap.schedule(b)}
    tally = defaultdict(Counter)
    changes = defaultdict(Counter)
    for seed, order, raw in records:
        require(
            seed in expected
            and tuple(order) == expected.pop(seed)
            and set(raw) == {m + "/" + a for m, a in product(modes, swap.CASES)},
            "unexpected swap",
        )
        for tag, cells in raw.items():
            m, _arm = tag.split("/")
            require(len(cells) == 8 * len(NAMES), "swap size")
            windows = {}
            for j, row in enumerate(cells):
                k, i = divmod(j, len(NAMES))
                r = Counter(dict(zip(swap.METRICS, row, strict=True)))
                require(0 <= r["opened"] <= r["roof"] <= r["court"] <= 1, "invalid swap")
                windows[k, i] = r
                tally[tag, k, NAMES[i], seed // 10000].update(r)
            for pos in range(3):
                for h in ("court", "roof", "opened", "feet", "heals", "firstLoss"):
                    deltas = Counter()
                    for mask, i in product(range(8), range(14)):
                        if mask >> pos & 1:
                            continue
                        deltas[i] += windows[mask + (1 << pos), i][h] - windows[mask, i][h]
                    for i, who in enumerate(NAMES):
                        r = changes[tag, pos, h, who]
                        delta = deltas[i] - deltas[0]
                        r.update(n=4, raw=deltas[i], reference=deltas[0], net=delta, squares=delta * delta)
    require(not expected, "missing swaps")
    for (tag, mask, who, b), r in sorted(tally.items()):
        m, a = tag.split("/")
        tables["swap-counts"].append(
            {
                "mode": m,
                "arm": a,
                "mask": mask,
                "trio": "/".join(swap.roster(mask)),
                "subject": who,
                "batch": b,
                "n": swap.SIZE,
                **r,
            }
        )
    for (tag, slot, metric, who), v in sorted(changes.items()):
        m, a = tag.split("/")
        before, after = swap.SLOTS[slot]
        tables["swaps"].append(
            {
                "mode": m,
                "arm": a,
                "from": before,
                "to": after,
                "metric": metric,
                "subject": who,
                "n": v["n"],
                "change": v["raw"],
                "reference": v["reference"],
                "net": v["net"],
                "mean": f"{v['net'] / v['n']:.6f}",
                "pairedSE": float(err(v["net"] / 4, v["squares"] / 16, v["n"] // 4)) / 100,
            }
        )


def check_day(road, variants, modes, tables, where="support"):
    fields = (*support.FIELDS, "departed") if where == "cover" else support.FIELDS
    labels = {group + "/" + m for m in modes for group in panels.GROUPS}
    scheduled = {s: (o, g) for b in day.BATCHES for s, o, g in day.schedule(b)}
    shapes = defaultdict(Counter)
    extended = defaultdict(Counter)
    for (seed, order, groups, cases), (again, arms) in zip(road, variants, strict=True):
        require(
            seed == again
            and seed in scheduled
            and (tuple(order), {k: tuple(v) for k, v in groups.items()}) == scheduled.pop(seed)
            and set(cases) == set(arms) == labels,
            "changed road",
        )
        for key, paths in cases.items():
            group, m = key.split("/")
            for who, (record, follow), repeat in zip(NAMES, paths, arms[key], strict=True):
                s = dict(zip(day.EVENTS, record, strict=True))
                require(
                    s["trail"] == sum(s[x] for x in ("continued", "split", "noWalker", "noWalk"))
                    and bool(s["continued"]) == bool(follow) == bool(repeat)
                    and s["party"] + s["dead"] + s["pending"] + s["down"] == 4,
                    "lost road participant",
                )
                phases = dict(zip(day.PROBES, follow, strict=True)) if follow else {}
                extras = dict(zip(support.ARMS, repeat, strict=True)) if repeat else {}
                first = {}
                for phase in day.PROBES:
                    target = shapes[group, m, phase, seed // 10000, who]
                    target["n"] += 1
                    target.update(s)
                    if not s["continued"]:
                        continue
                    q = dict(zip(day.AT_STATION, phases[phase], strict=True))
                    require(
                        1 >= q["court"] >= q["roof"] >= q["clear"] >= q["opened"] >= q["confirmed"] >= 0
                        and q["confirmed"] == int(q["opened"] and not q["earlyFly"]),
                        "early flight or unseen handoff",
                    )
                    require(
                        (phase in ("prayer", "spareDice", "high") or not q["prayer"])
                        and q["spentDice"] <= 52 * q["prayer"]
                        and min(q.values()) >= 0,
                        "unpaid rest",
                    )
                    target.update({"end_" + k: v for k, v in q.items()})
                    first[phase] = q
                    if phase in ("treat", "prayer", "fresh"):
                        before = first[{"treat": "raw", "prayer": "treat", "fresh": "treat"}[phase]]
                        target["gain"] += int(q["opened"] > before["opened"])
                        target["loss"] += int(q["opened"] < before["opened"])
                for phase in support.ARMS:
                    target = extended[group, m, phase, seed // 10000, who]
                    target["n"] += 1
                    if not s["continued"]:
                        continue
                    q = dict(zip(fields, extras[phase], strict=True))
                    require(
                        1 >= q["court"] >= q["roof"] >= q["clear"] >= q["opened"] >= 0
                        and q["fly"] <= q["late"] <= q["roof"]
                        and q["patrolLoss"] <= q["sent"] <= s["militia"]
                        and (phase.startswith("escort") or not q["sent"]),
                        "invalid help",
                    )
                    if where == "support" and phase == "closed":
                        require(
                            q["opened"] == first["prayer"]["opened"]
                            and q["late"] == first["prayer"]["earlyFly"],
                            "different case",
                        )
                    require(q["patrolLoss"] + q.get("departed", 0) <= q["sent"], "counted withdrawal twice")
                    target.update(q)
                    target["standingWindow"] += int(q["window"] and q["up"] > 0)
                    before = "escort" if phase in ("escortMage", "escortKnight") else "closed"
                    alt = dict(zip(fields, extras[before], strict=True))
                    target["gain"] += int(q["opened"] > alt["opened"])
                    target["loss"] += int(q["opened"] < alt["opened"])
                    related = (
                        ("escort", "escortKnight", "escortMage")
                        if phase.startswith("escort")
                        else ("closed", "knight", "mage")
                    )
                    outcomes = [extras[alt][support.FIELDS.index("opened")] for alt in related]
                    target["every"] += min(outcomes)
                    target["possible"] += max(outcomes)
    require(not scheduled, "missing day")
    for label, samples in (("day", shapes), (where, extended)):
        if where != "support" and label == "day":
            continue
        keys = sorted(set().union(*(v.keys() for v in samples.values())))
        fields = (
            ("trail", "continued", "end_court", "end_roof", "end_opened", "end_confirmed")
            if label == "day"
            else ("court", "roof", "opened", "every", "possible")
        )
        totals = defaultdict(Counter)
        for (g, m, a, b, cls), v in sorted(samples.items()):
            require(v["n"] == 286, "lost opening")
            ref = samples[g, m, a, b, "Ref"]
            tables[label + "-counts"].append(
                {
                    "group": g,
                    "mode": m,
                    "arm": a,
                    "batch": b,
                    "subject": cls,
                    **{h: v[h] for h in keys},
                    **{h + "Net": v[h] - ref[h] for h in fields},
                }
            )
            totals[g, m, a, cls == "Ref"].update(v)
        for (g, m, a, reserve), v in sorted(totals.items()):
            control = totals[g, m, a, True]
            y = {
                "group": g,
                "mode": m,
                "arm": a,
                "kind": "ref" if reserve else "tested",
                **{k: v[k] for k in keys},
                "refN": control["n"],
            }
            for h in fields:
                y[h + "NetPP"] = pp(v[h] - (1 if reserve else 13) * control[h], v["n"])
            tables[label].append(y)
        contrasts(samples, day.BATCHES, label, fields, tables)


def compare_orders(active, shield, tables):
    stats = defaultdict(Counter)
    for (seed, rows), (second, arms) in zip(active, shield, strict=True):
        require(seed == second and rows.keys() == arms.keys(), "changed supporting squad")
        for tag, roster in rows.items():
            group, m = tag.split("/")
            for who, left, right in zip(NAMES, roster, arms[tag], strict=True):
                require(bool(left) == bool(right), "dropped participant")
                if not left:
                    continue
                for phase in ("closed", "mage", "knight"):
                    key = {"closed": "escort", "mage": "escortMage", "knight": "escortKnight"}[phase]
                    base, extended = support.ARMS.index(phase), support.ARMS.index(key)
                    require(left[base] == right[base][:-1], "four-person branch changed")
                    old, full, limited = [
                        dict(zip(support.FIELDS, x, strict=False))
                        for x in (left[base], left[extended], right[extended])
                    ]
                    for label, r in (("alone", old), ("screen", limited), ("assist", full)):
                        k = stats[group, m, phase, label, who == "Ref"]
                        k["arrivals"] += 1
                        for h in (
                            "sent",
                            "dead",
                            "up",
                            "patrolLoss",
                            "court",
                            "roof",
                            "opened",
                            "window",
                            "slots",
                        ):
                            k[h] += r[h]
                        k["departed"] += right[extended][-1] if label == "screen" else 0
                        k["onlyHere"] += int(r["opened"] > old["opened"])
                        k["onlyAlone"] += int(r["opened"] < old["opened"])
                        k["morePlayerDeaths"] += int(r["dead"] > old["dead"])
                        k["fewerPlayerDeaths"] += int(r["dead"] < old["dead"])
                        k["furtherDeaths"] += int(r["dead"] + r["patrolLoss"] > old["dead"])
    for (g, m, a, policy, ref), v in sorted(stats.items()):
        tables["orders"].append(
            {"group": g, "mode": m, "air": a, "policy": policy, "type": "ref" if ref else "tested", **v}
        )


def switch_means(tables):
    total = defaultdict(Counter)
    for r in tables["swaps"]:
        if r["subject"] == "Ref":
            continue
        key = r["mode"], r["arm"], r["from"], r["to"], r["metric"]
        total[key].update({k: r[k] for k in ("n", "change", "reference", "net")})
    for (m, tag, a, b, h), r in sorted(total.items()):
        scale = 100 if h in ("opened", "court", "roof") else 1
        tables["switches"].append(
            {
                "mode": m,
                "arm": tag,
                "from": a,
                "to": b,
                "metric": h,
                "n": r["n"],
                "unit": "pp" if scale == 100 else "per opening",
                **{k: f"{r[k] * scale / r['n']:.5f}" for k in ("change", "reference", "net")},
            }
        )


def history(rows):
    with HISTORY.open(encoding="utf-8-sig") as f:
        out = list(csv.DictReader(f))
    for study in sorted({r["study"] for r in rows}):
        cnt = {h: sum(r[h] for r in rows if r["study"] == study) for h in LABELS}
        out.append({"scope": "watch-" + study, "n": sum(cnt.values()), **cnt})
    return out


def summary(tables):
    groups = defaultdict(list)
    for r in tables["bias"]:
        if r["subject"] != "average":
            groups[r["mode"], r["arm"], r["outcome"], r["design"]].append(r)
    for (mode, arm, h, method), items in sorted(groups.items()):
        require(len(items) == 13, "lost base class")
        scale = [float(r["shiftPP"]) for r in items]
        rel = [float(r["relativePP"]) for r in items]
        tables["calibration"].append(
            {
                "mode": mode,
                "arm": arm,
                "metric": h,
                "design": method,
                "mean": f"{mean(scale):.5f}",
                "mae": f"{mean(map(abs, scale)):.5f}",
                "centeredMAE": f"{mean(map(abs, rel)):.5f}",
                "maxAbs": max(map(abs, scale)),
                "low": items[rel.index(min(rel))]["subject"],
                "lowRelative": min(rel),
                "high": items[rel.index(max(rel))]["subject"],
                "highRelative": max(rel),
            }
        )


def build(args):
    *paths, out = args
    require(
        len(paths) == len(SCOPES) and not out.resolve().is_relative_to(ROOT.resolve()), "use external paths"
    )
    pins = verify()
    maps, pick = day.fields()
    direct = panels.join.fields()[1]
    require(direct == pick == panels.join.trial.fields()[1], "recompute all groups with same validated ruler")
    tables = defaultdict(list)

    def load(k):
        data = json.loads((paths[SCOPES.index(k)] / "sums.json").read_bytes())
        require(digest(data) == pins["runs"][k], "different run " + k)
        return data

    audit_teams(load("trios"), maps, tables)
    for name in ("fixed", "approach", "stress"):
        inspect(load(name), name, maps, tables)
    review_swap(load("swap"), maps, tables)
    history_day = load("day")
    check_day(history_day, load("variants"), maps, tables)
    active = load("pursuit")
    shield = load("cover")
    check_day(history_day, active, maps, tables, "pursuit")
    check_day(history_day, shield, maps, tables, "cover")
    compare_orders(active, shield, tables)
    tables["history"] = history(tables["directions"])
    summary(tables)
    switch_means(tables)
    out.mkdir()
    visible = {
        "trios",
        "stages",
        "calibration",
        "repeated",
        "day",
        "support",
        "history",
        "swaps",
        "pursuit",
        "cover",
        "orders",
        "switches",
    }
    files = [tab.save(out, k, values, compress=k not in visible) for k, values in sorted(tables.items())]
    receipt = {
        "rankEligible": False,
        "source": sha(PINS.read_bytes()),
        "selection": pick,
        "profiles": teams.CLASSES,
        "trios": len(teams.TRIOS),
        "reduced": panels.registered(),
        "baseline": teams.ORIGINAL,
        "seeds": {"trios": teams.BATCHES, "swap": swap.BATCHES, "journey": day.BATCHES, **panels.BATCHES},
        "track": digest(track.verify()[0]),
        "approach": digest(signal.verify()[0]),
        "files": files,
        "program": {filename: sha((HERE / filename).read_bytes()) for filename in WATCH},
    }
    (out / "audit.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return [row[:2] for row in files]


if __name__ == "__main__":
    print(build(list(map(Path, sys.argv[1:]))))
