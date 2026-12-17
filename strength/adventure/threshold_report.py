"""Measure a lawful wait with one cohort, preserving early stops and a separate alarm probe."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import courier_report as old
from . import grid_policy as grid
from . import recognition_report as prior
from . import recognition_sources as controls
from . import threshold_archive as archive
from . import threshold_audit as audit
from . import threshold_foot as walk
from . import threshold_pairing as coupling
from . import threshold_pursuit as foes
from . import threshold_trials as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = trial.PUBLIC
TAGS = ("gate", "edge", "alarm", "aligned", "center", "press")
CORE = ("through", "wait", "dodge", "edge", "paired-wait", "paired-edge")
ALARM = ("idle", "evade", "assess")
MIDDLE = ("middle-pass", "middle-wait")
SMALL = (*ALARM, *MIDDLE)
INDICATORS = (
    "first",
    "arrived",
    "checked",
    "took",
    "exitedRoom",
    "atCove",
    "installed",
    "down",
    "shapeUses",
)
METRICS = (
    *INDICATORS,
    "interveningHits",
    "missedChecks",
    "dexAdvantages",
    "slams",
    "slamHits",
    "nextTurn",
    "firstWindow",
    "reachedBeforeReply",
)
REFERENCES = ("guide", "guard", "netGuide", "netGuard")
SOLVED = ("through", "wait", "dodge", "edge")
DETAILS = (
    "end",
    "spentAtGate",
    "timeAtGate",
    "leave",
    "install",
    "endHP",
    "hitTape",
    "sporeTape",
    "lastSeen",
    "debit",
    "returned",
    "position",
)


def key(row):
    return row["grid"], "mixed", row["seat"], row["plan"], int(row["seed"])


def baseline():
    manifest = {key(a): a for a in controls.receipt.read_prior(prior.PUBLIC, "hands")}
    refs = {
        key(a): (int(a["rogue"]), int(a["cleric"]))
        for a in controls.receipt.read_prior(old.PUBLIC, "paired")
        if a["order"] == "search"
    }
    older = {
        key(a): a
        for a in controls.receipt.read_prior(old.PUBLIC, "delivery")
        if a["order"] == "search"
    }
    require(
        len(manifest) == 1024 and refs.keys() == manifest.keys() == older.keys(),
        "wrong denominators",
    )
    result = {}
    for k, x in manifest.items():
        entry = older[k]
        require(
            x["first"] == entry["first"] and x["aware_arrived"] == entry["arrived"],
            "first contact changed",
        )
        if int(x["aware_arrived"]):
            continue
        stats = {n: int(entry[n]) for n in INDICATORS}
        require(
            not stats["installed"] and not stats["took"] and not any(refs[k]),
            "uncontrolled earlier outcome",
        )
        result[k] = {
            **dict.fromkeys(METRICS, 0),
            **dict.fromkeys(DETAILS, ""),
            **stats,
            "end": entry["end"],
        }
    return manifest, refs, result


def episode(r, stats, hits, adv):
    q = r["route"]
    z = r["carrierTest"]
    b = z["room"]
    events = b["events"]
    first = next(e for e in events if e["op"] == "opposition")
    firstStrike = [
        x[3:] for x in b["room"]["tape"] if x[2] == "hit" and x[3] == audit.W
    ]
    compared = [
        v
        for v in events
        if v["op"] in ("identify", "later-check", "edge-check", "center-check")
    ]
    arrival = b["arrived"]
    hold = q.get("pause")
    return {
        **{x: stats[x] for x in INDICATORS},
        "checked": int(bool(compared)),
        "missedChecks": sum(int(x["op"] == "missed-check") for x in events),
        "interveningHits": sum(
            bool(x["hit"]) for x in q["watch"] if hold and x["round"] == hold["k"]
        ),
        "dexAdvantages": adv,
        "slams": sum(len(x["melee"]["attacks"]) for x in q["watch"] if x.get("melee")),
        "slamHits": sum(
            int(a["hit"])
            for x in q["watch"]
            if x.get("melee")
            for a in x["melee"]["attacks"]
        ),
        "nextTurn": int(
            any(
                ref["at"] == arrival["t"] + 6 and ref["view"]["hp"] > 0
                for ref in q["deep"]["records"]
            )
        ),
        "firstWindow": int(
            any(e["op"] == "pick" and e["at"] == arrival["t"] for e in events)
        ),
        "reachedBeforeReply": int(
            any(e["op"] == "threshold" and e["at"] == arrival["t"] for e in events)
        ),
        **{n: stats[n] for n in DETAILS[:6]},
        "hitTape": digest(firstStrike),
        "sporeTape": digest(hits),
        "lastSeen": z["at"],
        "debit": compared[0]["at"] if compared else "",
        "returned": int(bool(hold and hold["resumed"])),
        "position": "/".join(map(str, first["point"])),
    }


def fingerprint(r):
    room = r["carrierTest"]["room"]
    return digest(
        [
            r["final"],
            r["carrierTest"]["after"],
            room["room"]["tape"],
            r["route"]["watch"],
            r["route"]["turns"],
            r["route"]["outcome"],
        ]
    )


def assemble(fetch):
    prior_values, refs, outside = baseline()
    records = {}
    points = {}
    errors = {m: {s: [] for s in trial.survey.source.seeds()} for m in grid.MODES}
    cases = {}
    states = {}
    changed = set()
    targets = {}
    pursuits = []
    controls_at_gate = controls.signed(prior.PUBLIC, "damage")
    for k, j, r in prior.archive.restore(controls_at_gate, "damage"):
        start = k[:-1]
        require(start not in points and start not in outside, "repeated control")
        points[start] = audit.before(r)
        opportunity = foes.opportunity(k[0], r)
        if opportunity:
            targets[(*start, "through")] = opportunity
        row = old.summarize(r)
        x = prior_values[start]
        require(
            all(str(row[n]) == x["aware_" + n] for n in prior.CARGO),
            "different earlier policy",
        )
        try:
            hits = audit.spore(k[0], r, False)
            cases[start, "through"] = episode(r, row, hits, 0)
        except grid.RangeConflict as e:
            errors[k[0]][k[4]].append(str(e))
    require(
        len(points) == 650 and points.keys() | outside.keys() == prior_values.keys(),
        "missing opening",
    )
    counts = Counter()
    for tag in TAGS:
        if tag == "press":
            require(
                foes.choices(targets) == foes.STARTS.read_bytes(),
                "missed an available pursuit",
            )
        part = fetch(tag)
        records.update(part)
        for k, j, r in archive.restore(part, tag):
            counts[tag] += 1
            start = k[:-1]
            mode = k[-1]
            arm = (
                "paired-" + mode
                if tag == "aligned"
                else "chase-" + mode
                if tag == "press"
                else mode
            )
            require(
                audit.before(r) == points[start] and (start, arm) not in cases,
                "pre-decision mismatch",
            )
            if (
                tag in ("gate", "edge")
                and mode in ("wait", "edge")
                and coupling.activated(r)
            ):
                changed.add(k)
            if tag in ("gate", "edge") and mode != "dodge":
                opportunity = foes.opportunity(k[0], r)
                if opportunity:
                    targets[k] = opportunity
            if tag == "aligned":
                require(k in changed, "unearned retest")
            try:
                row, _, hits, adv = audit.verify(tag, k, j, r)
                candidate = episode(r, row, hits, adv)
                if tag == "press":
                    expected = targets.pop(k)
                    wave, watcher, path, _, recharge = expected
                    actual = [x for x in r["route"]["watch"] if "close" in x]
                    require(
                        len(actual) == 1 and foes.opportunity(k[0], r) == expected,
                        "wrong pre-contact state",
                    )
                    base = cases[start, mode]
                    pursuits.append(
                        {
                            **prior.describe(start),
                            "order": mode,
                            "round": wave,
                            "actor": watcher,
                            "recharge": recharge,
                            "feet": path["feet"],
                            "slams": candidate["slams"],
                            "hits": candidate["slamHits"],
                            "installedBefore": base["installed"],
                            "installed": candidate["installed"],
                            "downBefore": base["down"],
                            "down": candidate["down"],
                            "usesBefore": base["shapeUses"],
                            "uses": candidate["shapeUses"],
                        }
                    )
                else:
                    cases[start, arm] = candidate
                if mode in ("wait", "dodge") and tag == "gate":
                    states[start, mode] = fingerprint(r)
            except grid.RangeConflict as e:
                errors[k[0]][k[4]].append(str(e))
    require(
        counts["gate"] == 1300
        and counts["edge"] == 650
        and counts["alarm"] * 2 == counts["center"] * 3
        and counts["aligned"] == len(changed)
        and changed == coupling.selected(),
        "wrong retest population",
    )

    def inspect(m, k, conflicts):
        grid.consistent(not conflicts, str(conflicts))

    require(not targets and len(pursuits) == counts["press"], "missing chase replay")
    records["pursuit.csv"] = csv(pursuits)
    walkers = fetch("foot")
    records.update(walkers)
    details, walking_goals, counts["foot"] = walk.benchmark(
        archive.restore(walkers, "foot"), errors
    )
    records["walkers.csv"] = csv(details)
    decision = grid.choose(errors, inspect)
    rows = []
    pairs = []
    for k, origin in sorted(prior_values.items()):
        if errors[k[0]][k[4]]:
            continue

        def reference(row, name, k=k):
            if name not in SOLVED:
                return dict.fromkeys(REFERENCES, "")
            guide, guard = (
                walking_goals[k[0], k[-1], name, id_] for id_ in ("rogue", "cleric")
            )
            if name == "through":
                require((guide, guard) == refs[k], "wrong bank control")
            value = row["installed"]
            return {
                "guide": guide,
                "guard": guard,
                "netGuide": value - guide,
                "netGuard": value - guard,
            }

        labels = CORE + SMALL if (k[4] - 1) % 8 == 0 else CORE
        plan = prior.describe(k)
        if k in outside:
            series = dict.fromkeys(labels, outside[k])
        else:
            require(
                states[k, "wait"] == states[k, "dodge"],
                "unexplained defence in the passage",
            )
            series = {}
            for name in labels:
                token = name.removeprefix("paired-")
                if name != token and (*k, token) not in changed:
                    series[name] = series[token]
                else:
                    series[name] = cases.pop((k, name))
        for name, result in series.items():
            control = series[
                "idle"
                if name in ALARM
                else "wait"
                if name == "middle-wait"
                else "through"
            ]
            rows.append(
                {
                    **plan,
                    "order": name,
                    **result,
                    **reference(result, name),
                    "gain": int(result["installed"] > control["installed"]),
                    "loss": int(result["installed"] < control["installed"]),
                }
            )
        if k in points:
            base = series["through"]
            for mode in ("wait", "edge"):
                a, b = series[mode], series["paired-" + mode]
                pairs.append(
                    {
                        **plan,
                        "order": mode,
                        "baseline": base["installed"],
                        "calendar": a["installed"],
                        "aligned": b["installed"],
                        "activated": int((*k, mode) in changed),
                        "roomSame": int(base["hitTape"] == a["hitTape"]),
                        "sporeSame": int(base["sporeTape"] == b["sporeTape"]),
                        "reversed": int(a["installed"] != b["installed"]),
                    }
                )
    require(not cases or decision["quarantined"], "unreported outcome")
    return records, counts, decision, rows, pairs


def summaries(rows, decision):
    groups = defaultdict(list)
    columns = ("grid", "team", "seat", "plan", "batch", "order")
    for r in rows:
        groups[tuple(r[n] for n in columns)].append(r)
    results = []
    for group, items in sorted(groups.items()):
        count = 8 if group[-1] in SMALL else 64
        if group[0] in decision["quarantined"]:
            continue
        require(len({r["seed"] for r in items}) == len(items) == count, "lost start")
        results.append(
            {
                **dict(zip(columns, group, strict=True)),
                "n": count,
                **(
                    prior.total(items, REFERENCES)
                    if group[-1] in SOLVED
                    else dict.fromkeys(REFERENCES, "")
                ),
                **prior.total(
                    items,
                    (
                        *METRICS,
                        "gain",
                        "loss",
                    ),
                ),
            }
        )
    return results


def render(fetch):
    data, runs, decision, rows, pairs = assemble(fetch)
    data["positions.csv"] = csv(audit.samples())
    data["episodes.csv"] = csv(rows)
    data["seeds.csv"] = csv(pairs)
    data["groups.csv"] = csv(summaries(rows, decision))
    facts = {}
    for lang in ("src", "cn"):
        actions = json.loads(
            (ROOT / ("5etools-" + lang) / "data/actions.json").read_bytes()
        )["action"]
        facts[lang] = digest(actions[11])
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": decision,
            "runs": runs,
            "sight": {
                m: audit.sight(m)
                for m in grid.MODES
                if m not in decision["quarantined"]
            },
            "source": prior.chapter(),
            "dodge": facts,
            "ancestors": {
                root.name: sha((root / "summary.json").read_bytes())
                for root in (prior.PUBLIC, old.PUBLIC)
            },
            "code": {
                p.name: sha(p.read_bytes())
                for p in sorted(HERE.glob("threshold_*"))
                if p.is_file()
            },
            "files": {name: sha(buf) for name, buf in data.items()},
        }
    )
    return data


def verify(root=PUBLIC):
    data = render(lambda tag: controls.signed(root, tag))
    require(
        set(data) == {f.name for f in root.iterdir()}
        and all((root / n).read_bytes() == b for n, b in data.items()),
        "changed threshold evidence",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", nargs=2, type=Path)
    a = parser.parse_args()
    if a.generate:
        src, dst = a.generate
        require(
            not dst.exists() and not dst.resolve().is_relative_to(ROOT),
            "new external result required",
        )
        blobs = render(lambda tag: archive.pack(src / tag, tag))
        for name, body in blobs.items():
            write(dst / name, body)
        print(json.loads(blobs["summary.json"])["runs"])
    else:
        print(verify()["runs"])
