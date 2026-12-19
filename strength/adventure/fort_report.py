"""Paired station evidence, including failures and unresolved personnel. No scoring writes."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as tab
from . import fort_access as access
from . import fort_company as company
from . import fort_follow as follow
from . import fort_map as board
from . import fort_trials as trial
from . import station_report as previous
from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "fort_sources.json"
HISTORY = ROOT / "docs/work-notes/station-20261219/history.csv"
STUDIES = ("screen", "verify", "roster", "company")
BASE = ("Ref", "replacement", "")
NAMES = (
    "court",
    "roof",
    "clear",
    "allied",
    "stone",
    "outAll",
    "norUp",
    "norDead",
    "allUp",
    "ownUp",
    "otherUp",
    "ownDeath",
    "othersDeath",
    "ownPending",
    "pending",
    "dead",
    "stable",
    "firstLoss",
    "attempted",
    "gate",
    "turns",
    "preSlots",
    "stop-dead",
    "stop-incapacitated",
    "stop-lost-commander",
    "combatRounds",
    "slots",
    "raised",
    "wardUsed",
    "stunAttempt",
    "heroTarget",
    "stunWalk",
    "counter",
    "stopped",
    "divert",
    "partyDamage",
    "militiaDamage",
    "stop-window",
)
REWARDS = ("loaded", "spentRing", "assignedWand", "wandUses", "wandWorked", "wandLost")
CHANGES = (
    "court",
    "roof",
    "allied",
    "ownUp",
    "teamUp",
    "ownAliveOrStable",
    "teamAliveOrStable",
    "forceAllied",
    "forceOrRay",
    "norUp",
    "outAll",
)
VERSUS = {
    "longPrepared": "long",
    "alert": "prepared",
    "longReady": "long",
    "longBoth": "longReady",
    "ring": "ready",
    "wand": "ready",
    "both": "ready",
    "fourBoth": "fourReady",
    "ready": "six",
    "long": "six",
    "sixty": "six",
    "hundred": "six",
}


def verify():
    previous.verify()
    pins = json.loads(PINS.read_bytes())
    refs = pins["refs"]
    require(
        len(refs) == len({(f, p) for f, p, _ in refs}) == 73
        and set(pins["runs"]) == set(STUDIES)
        and set(pins["access"]) == {"roster", "company"},
        "source selection",
    )
    require(
        sha(previous.PINS.read_bytes()) == pins["base"] and sha(HISTORY.read_bytes()) == pins["prior"],
        "previous station evidence",
    )
    for f, p, h in refs:
        require(digest(read(f, p)) == h, "inspect " + f + p)
    return pins


def inputs_tag(name):
    if name == "company":
        return company.BATCHES, company.N, tuple(company.PLANS)
    return trial.SEEDS[name], trial.COUNT[name], trial.choices(name)


def seats(name, arm):
    return company.PLANS[arm][0] if name == "company" else 4


def check(r, n, people):
    require(all(type(v) is int and v >= 0 for v in r.values()), "unpriced or negative count")
    require(sum(r.get("stop-" + s, 0) for s in trial.STOPS) == n, "missing ending")
    require(
        n
        >= r["court"]
        >= r["roof"]
        >= r["clear"]
        == r.get("stop-cleared", 0)
        == r["post"]
        >= r["met"]
        >= r["allied"]
        >= r["stone"],
        "missing stage",
    )
    require(r["norUp"] >= r["met"] and r["norUp"] + r["norDead"] + r["norDying"] <= n, "commander state")
    require(
        r["allUp"] <= r["ownUp"] <= n
        and r["standing"] == r["ownUp"] + r["otherUp"]
        and r["livingZero"] == r["pending"] + r["stable"]
        and r["dead"] == r["ownDeath"] + r["othersDeath"]
        and r["standing"] + r["livingZero"] + r["dead"] == people * n
        and r["ownUp"] + r["ownStable"] + r["ownPending"] + r["ownDeath"] == n,
        "unreconciled people",
    )
    require(
        r["heroSpent"] <= r["slots"]
        and r["allyHealing"] <= r["raised"]
        and r["heroTarget"] <= r["stunAttempt"] <= 2 * n
        and r["stopped"] <= r["counter"]
        and r["partyDamage"] + r["militiaDamage"] == r["damage"]
        and r["withdrawn"] >= 3 * r["outAll"]
        and r["combatRounds"] <= 40 * n,
        "unreconciled turn",
    )
    if "size" in r:
        require(
            r["size"] == people * n
            and r["spentRing"] <= r["loaded"] <= n
            and r["wandWorked"] <= r["wandUses"] <= 7 * r["assignedWand"] <= 7 * n
            and 7 * r["wandLost"] <= r["wandUses"],
            "unpaid rewards",
        )


def validate(name, data, jobs, modes):
    batches, n, arms = inputs_tag(name)
    labels = {m + "/" + a for m, a in product(modes, arms)}
    required = set(product(jobs, batches))
    rows = {}
    for key, b, cases, examples in data:
        key = tuple(key)
        require((key, b) in required and set(cases) == labels, "missing or extra trial")
        required.remove((key, b))
        for label, r in cases.items():
            mode, arm = label.split("/")
            check(r, n, seats(name, arm))
            other = VERSUS.get(arm, "four") if name == "company" else "standard"
            ref = cases[mode + "/" + other]
            fields = (
                ("allied",) if name == "company" else ("court", "roof", "allied", "clear", "norDead", "allUp")
            )
            for field in fields:
                hi, lo = ("gain", "loss") if name == "company" else (field + "More", field + "Less")
                require(
                    r[field] - ref[field] == r[hi] - r[lo]
                    and r[hi] <= min(r[field], n - ref[field])
                    and r[lo] <= min(ref[field], n - r[field]),
                    "unmatched arm",
                )
            rows[key, b, mode, arm] = Counter(r)
        for token, seed in examples.items():
            label, metric = (token, "allied") if name == "company" else token.rsplit("/", 1)
            require(
                label in labels and cases[label][metric] > 0 and 0 <= seed - 10000 * b < n, "invalid witness"
            )
    require(not required, "missing paired opening")
    return rows


def ref_key(k):
    return (*BASE, k[3])


def outcome(v, metric, n, size):
    if metric == "teamUp":
        return v["otherUp"], n * (size - 1)
    if metric == "ownAliveOrStable":
        return v["ownUp"] + v["ownStable"], n
    if metric == "teamAliveOrStable":
        return v["otherUp"] + v["stable"] - v["ownStable"], n * (size - 1)
    return v[metric], n


def margin(v, ref, metric, n, size):
    x, d = outcome(v, metric, n, size)
    y, _ = outcome(ref, metric, n, size)
    return x, y, d


def paired(rows, study, jobs, modes, primary):
    batches, n, arms = inputs_tag(study)
    start = "four" if study == "company" else "standard"
    for k in sorted(jobs):
        if k[:3] == BASE:
            continue

        def conditions(k=k):
            for mode, arm in product(modes, arms):
                here = (k, mode, arm)
                if mode != primary:
                    yield (k, primary, arm), here
                    continue
                if arm != start:
                    before = (
                        VERSUS.get(arm, start)
                        if study == "company"
                        else {"longPrepared": "long", "alert": "prepared"}.get(arm, start)
                    )
                    yield (k, mode, before), here
                if k[3] != "Ref":
                    yield ((*k[:3], "Ref"), mode, arm), here
                if k[3] == "mobile":
                    yield ((*k[:3], "adventurers"), mode, arm), here

        for old, new in conditions():
            for metric in CHANGES:
                diffs = []
                for batch in batches:

                    def cell(target, metric=metric, batch=batch):
                        who, m, a = target
                        return margin(
                            rows[who, batch, m, a],
                            rows[ref_key(who), batch, m, a],
                            metric,
                            n,
                            seats(study, a),
                        )

                    x, y, total = cell(new)
                    u, v, prior = cell(old)
                    # Common denominator for groups of 3, 4 or 5 others.
                    scale = 1 if total == prior else 60 // (total // n)
                    scale0 = 1 if total == prior else 60 // (prior // n)
                    diffs.append((x * scale - u * scale0, y * scale - v * scale0, total * scale))
                first, second, div = map(sum, zip(*diffs, strict=True))
                kind = classify((first, first), (second, second))
                steady = all(classify((a, a), (b, b)) == kind for a, b, _ in diffs)

                def title(tag):
                    who, m, a = tag
                    return "/".join((who[3], m, a))

                yield (study, k[3], title(old), title(new), metric), k, kind, steady, first, second, div


def count_rows(rows, name):
    columns = sorted(set().union(*(r.keys() for r in rows.values())) | {"stop-" + k for k in trial.STOPS})
    for (k, b, mode, arm), v in sorted(rows.items()):
        yield {
            **tab.named(k),
            "batch": b,
            "mode": mode,
            "arm": arm,
            "n": inputs_tag(name)[1],
            **{j: v[j] for j in columns},
        }


def aggregate(name, rows, jobs, panels, primary, results):
    batches, n, _arms = inputs_tag(name)
    allrows = defaultdict(Counter)
    totals = defaultdict(Counter)
    for (k, b, m, a), r in rows.items():
        allrows[k, m, a].update(r)
        for v in (b, "both"):
            q = totals[k[3], v, m, a, k[:3] == BASE]
            q.update(r)
            q["samples"] += n
    for (anchor, b, m, a, base), v in totals.items():
        s = seats(name, a)
        key = {
            "study": name,
            "anchor": anchor,
            "batch": b,
            "mode": m,
            "arm": a,
            "seats": s,
            "role": "replacement" if base else "tested",
            "n": v["samples"],
        }
        results["totals"].append(
            {**key, **{h: v[h] for h in NAMES + REWARDS + tuple("access_" + j for j in access.FIELDS)}}
        )
        if b == "both" and m == primary and not base:
            ref = totals[anchor, b, m, a, True]
            results["stages"].append(
                {
                    **key,
                    **{
                        h: v[h]
                        for h in (
                            "court",
                            "roof",
                            "clear",
                            "met",
                            "access_closed",
                            "access_noLocksmith",
                            "access_force",
                            "forceAllied",
                            "forceOrRay",
                            "access_allOptions",
                            "access_key",
                            "allied",
                            "stone",
                            "norDead",
                            "stop-window",
                            "attempted",
                            "firstLoss",
                            "stunAttempt",
                        )
                    },
                    "refN": ref["samples"],
                    "refAllied": ref["allied"],
                    "refForce": ref["forceAllied"],
                    "forceNetPP": tab.percent(
                        v["forceAllied"] / v["samples"] - ref["forceAllied"] / ref["samples"]
                    ),
                    "alliedNetPP": tab.percent(v["allied"] / v["samples"] - ref["allied"] / ref["samples"]),
                }
            )
    for (k, mode, arm), v in sorted(allrows.items()):
        ref = allrows[ref_key(k), mode, arm]
        size = seats(name, arm)
        trials = len(batches) * n
        z = {**tab.named(k), "study": name, "arm": arm, "mode": mode, "n": trials, "seats": size}
        for h in CHANGES:
            x, y, d = margin(v, ref, h, trials, size)
            z[h] = x
            z[h + "Net"] = x - y
        z.update(
            {h: v[h] for h in ("clear", "met", "stone", "dead", "pending", "ownPending", "slots", "raised")}
        )
        results["per-party"].append(z)
        if mode == primary and name == "roster" and arm in ("standard", "long", "longPrepared"):
            results["teams"].append(z)
    flags = defaultdict(Counter)
    for pair, k, kind, steady, a, b, d in paired(rows, name, jobs, panels, primary):
        flags[pair][kind] += 1
        if kind.startswith("opposite"):
            flags[pair]["bothBatches"] += int(steady)
            results["opposite"].append(
                {
                    **tab.named(k),
                    "study": name,
                    "before": pair[2],
                    "after": pair[3],
                    "metric": pair[4],
                    "change": a,
                    "reference": b,
                    "net": a - b,
                    "denominator": d,
                    "direction": kind,
                    "bothBatches": int(steady),
                }
            )
    for (_, anchor, a, b, h), counts in sorted(flags.items()):
        results["directions"].append(
            {
                "study": name,
                "anchor": anchor,
                "before": a,
                "after": b,
                "metric": h,
                **{t: counts[t] for t in LABELS},
                "bothBatches": counts["bothBatches"],
            }
        )


def history(trends):
    with HISTORY.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    scopes = sorted({(r["study"], r["anchor"]) for r in trends})
    for study, a in scopes:
        picked = [r for r in trends if r["study"] == study and r["anchor"] == a]
        values = {k: sum(r[k] for r in picked) for k in LABELS}
        rows.append({"scope": "fort-" + study + "-" + a, "n": sum(values.values()), **values})
    return rows


def reconcile(rows, replays):
    expected = {tag for tag, r in rows.items() if r["clear"] > r["met"]}
    for key, b, label, r, witness in replays:
        tag = tuple(key), b, *label.split("/")
        require(tag in expected, "unexpected access attempt")
        expected.remove(tag)
        v = rows[tag]
        require(
            set(r) == set(access.FIELDS) and all(type(j) is int and j >= 0 for j in r.values()),
            "invalid recovery",
        )
        require(
            r["replayed"] == v["clear"] - v["met"] == r["noCommander"] + r["noApproach"] + r["closed"],
            "lost survivor",
        )
        require(
            r["noLocksmith"] + r["testedLock"] == r["closed"]
            and r["force1"] <= r["force10"] <= r["force"] <= r["readyForce"] <= r["closed"],
            "invalid checks",
        )
        require(
            r["force"] <= r["fallback"] <= r["allOptions"] <= r["key"] <= r["closed"]
            and r["ray"] <= r["fallback"]
            and r["strike"] <= r["physical"] <= r["allOptions"],
            "summed alternatives",
        )
        require(
            all(r[method] > 0 and 0 <= seed - b * 10000 < 128 for method, seed in witness.items()),
            "wrong access example",
        )
        for h, count in r.items():
            v["access_" + h] = count
    require(not expected, "outstanding access replays")
    for v in rows.values():
        for h in access.FIELDS:
            v.setdefault("access_" + h, 0)
        v["forceAllied"] = v["allied"] + v["access_force"]
        v["forceOrRay"] = v["allied"] + v["access_fallback"]


def exhibit(row, job, name, seed, arm, panels, cards):
    mode = row["primary"]
    game = access.instance(job, seed, name, mode, panels[mode], arm, access.extensions(cards), True)
    answer = game.play()
    details = {
        "lineup": job[0],
        "seed": seed,
        "study": name,
        "arm": arm,
        "result": answer,
        "gateHP": game.room.gate.hp,
        "people": [
            {
                "name": h.name,
                "hp": h.hp,
                "maximum": h.life.maximum,
                "uses": h.used,
                "remaining": h.slots,
                "dead": h.life.dead,
                "stable": h.life.stable,
            }
            for h in game.party
        ],
        "story": [
            ev
            for ev in game.log
            if ev[2]
            in (
                "round-state",
                "retreat",
                "land",
                "reinforcements",
                "called",
                "locksmith",
                "audience",
                "arrive",
                "stable-awake",
                "end-state",
            )
        ],
    }
    if answer["clear"] and not answer["met"]:
        details["access"] = dict(access.examine(game, answer))
    return details


def confirmation_table(records, modes):
    from math import sqrt

    expected = {(m, b, 10000 * b + i) for m in modes for b in follow.SEEDS for i in range(follow.N)}
    totals = defaultdict(Counter)
    for m, b, seed, v in records:
        require((m, b, seed) in expected, "wrong or repeated confirmation")
        expected.remove((m, b, seed))
        for field in follow.MEASURE:
            a, u, c, w = [
                v[field + "/" + k] for k in ("original", "replacement", "changed", "otherReplacement")
            ]
            delta = c - a - w + u
            require(v[field + "/delta"] == delta and v[field + "/squares"] == delta**2, "lost pair")
            if field in ("allied", "forceAllied"):
                word = "".join(str(t) for t in (a, u, c, w))
                require(
                    len(word) == 4 and set(word) <= {"0", "1"} and v[field + "/" + word] == 1,
                    "unmatched branch",
                )
        for label in (b, "both"):
            totals[m, label].update(v)
            totals[m, label]["n"] += 1
    require(not expected, "incomplete replay")
    rows = []
    masks = []
    for (m, b), s in totals.items():
        n = s["n"]
        for field in follow.MEASURE:
            a, u, c, w = [
                s[field + "/" + k] for k in ("original", "replacement", "changed", "otherReplacement")
            ]
            delta = c - a - w + u
            sigma = sqrt(max(0, (n * s[field + "/squares"] - delta**2) / (n * n * (n - 1))))
            rows.append(
                {
                    "mode": m,
                    "batch": b,
                    "metric": field,
                    "n": n,
                    "RogueA": a,
                    "RefA": u,
                    "RogueB": c,
                    "RefB": w,
                    "change": c - a,
                    "reference": w - u,
                    "net": delta,
                    "average": f"{delta / n:.7f}",
                    "pairedSE": f"{sigma:.7f}",
                    "direction": classify((c - a, c - a), (w - u, w - u)),
                }
            )
            if field in ("allied", "forceAllied"):
                counts = {f"s{i:04b}": s[field + "/" + f"{i:04b}"] for i in range(16)}
                require(sum(counts.values()) == n, "missing pattern")
                masks.append(
                    {
                        "mode": m,
                        "batch": b,
                        "metric": field,
                        "n": n,
                        "positive": s[field + "/benefit"],
                        "negative": s[field + "/loss"],
                        **counts,
                    }
                )
    return rows, masks


def build(paths):
    *inputs, screen, confirmation, roster, large, gate4, gate6, heldout, out = paths
    require(len(inputs) == 8 and not out.resolve().is_relative_to(ROOT.resolve()), "external output")
    pins = verify()
    cards = trial.load(inputs, trial.SIGNATURE)
    panels, pick = trial.fields()
    primary = pick["primary"]
    results = defaultdict(list)
    samples = {}
    games = {}
    for name, path in zip(STUDIES, (screen, confirmation, roster, large), strict=True):
        data = previous.opened(path, pins["runs"][name])
        jobs = {t[0]: t for t in trial.roster(cards, "roster" if name == "company" else name)}
        rows = validate(name, data, jobs, panels)
        gates = (
            previous.opened(gate4 if name == "roster" else gate6, pins["access"][name])
            if name in pins["access"]
            else []
        )
        reconcile(rows, gates)
        aggregate(name, rows, jobs, panels, primary, results)
        results[name + "-counts"] = list(count_rows(rows, name))
        games[name] = len(rows) * inputs_tag(name)[1]
        for study, who, team, seed, arm in (
            ("roster", "Barbarian", "mobile", 5380790023, "standard"),
            ("company", "Monk", "mobile", 9361510014, "ready"),
        ):
            if study == name:
                for id_, role in ((who, "base"), ("Ref", "replacement")):
                    job = jobs[id_, role, "", team]
                    samples[who + "/" + id_] = exhibit(pick, job, name, seed, arm, panels, cards)
    results["confirmation"], results["matches"] = confirmation_table(
        previous.opened(heldout, pins["confirmation"]), panels
    )
    results["history"] = history(results["directions"])
    out.mkdir()
    files = []
    for name, rows in results.items():
        zipped = name.endswith("-counts") or name in ("per-party", "opposite", "directions", "totals")
        files.append(tab.save(out, name, rows, compress=zipped))
    paths = sorted(p for p in HERE.glob("fort_*") if p.suffix in (".py", ".mjs"))
    paths.extend(
        HERE / filename
        for filename in (
            "grid_geometry.mjs",
            "grid_policy.py",
            "rescue_targets.py",
            "abveku.py",
            "militia_replay.py",
            "landro_return.py",
            "trail_cards.py",
        )
    )
    paths.extend(sorted(HERE.glob("station_*.py")))
    audit = {
        "rankEligible": False,
        "formation": "station-only",
        "files": files,
        "selection": pick,
        "geometry": digest(board.verify()[0]),
        "games": games,
        "confirmation": {
            "keys": follow.KEYS,
            "batches": follow.SEEDS,
            "perBatch": follow.N,
            "games": len(panels) * len(follow.KEYS) * len(follow.SEEDS) * follow.N,
        },
        "hands": trial.SIGNATURE,
        "sources": sha(PINS.read_bytes()),
        "program": {p.name: sha(p.read_bytes()) for p in paths},
        "batches": {k: inputs_tag(k) for k in STUDIES},
        "witnesses": samples,
    }
    (out / "audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    return [r[:2] for r in files]


if __name__ == "__main__":
    print(build(list(map(Path, sys.argv[1:]))))
