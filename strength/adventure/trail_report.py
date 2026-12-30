"""Accept only complete same-draw comparisons. No ranking or policy selection."""

import csv
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as tab
from . import militia_report as previous
from . import trail_after as later
from . import trail_handoff as bridge
from . import trail_reach as move
from . import trail_trials as study
from .chain_catalog import read, require
from .live_pilot import sha
from .margin_review import LABELS, classify
from .militia_replay import draw, tape
from .trail_cards import load
from .trail_round import Field, Round, assemble
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "trail_sources.json"
HISTORY = ROOT / "docs/work-notes/militia-20261219/history.csv"
SHOW = ("open", "quiet", "quietSaves", "quietNoAid", "guide", "guideSaves", "knownDead", "risk", "riskSaves")
MEASURES = (
    "redirect",
    "delayed",
    "prompt",
    "anyBefore",
    "falls",
    "lost",
    "up",
    "allUp",
    "active",
    "recovered",
    "helpedUp",
    "soldierTurns",
    "noPartyTurn",
    "acting",
    "ownDown",
    "othersDown",
    "partyDown",
    "crewAndMilitia",
    "slots",
    "wasted",
)
UNIT = {
    "firstAllUp",
    "allAwake",
    "allAlive",
    "noneAlone",
    "noneAlive",
    "atLeastOne",
    "canWalk",
    "onlyStable",
    "gain",
    "loss",
    "redirect",
    "delayed",
    "prompt",
    "anyBefore",
    "allUp",
    "noPartyTurn",
    "ownDown",
    "crewAndMilitia",
    "help_all",
    "solo_all",
}
SHIFTS = (
    ("open", "quiet"),
    ("open", "quietSaves"),
    ("quiet", "guide"),
    ("quietSaves", "guideSaves"),
    ("quiet", "quietSaves"),
    ("quietNoAid", "quietSaves"),
    ("quiet", "knownDead"),
    ("quiet", "noParry"),
    ("quiet", "risk"),
    ("risk", "riskSaves"),
    ("quietSaves", "riskSaves"),
    ("quietSaves", "troopFirst"),
    ("quiet", "pummel"),
    ("open", "openPummel"),
    ("quiet", "noRead"),
    ("quiet", "tie"),
    ("quiet", "noRelay"),
)
AUX = ("solo_safe", "solo_all", "help_safe", "help_all", "help_awake", "help_stable", "more", "less")
TRAVEL = (
    "up",
    "allUp",
    "helpedUp",
    "soldierTurns",
    "stable",
    "solo_safe",
    "help_safe",
    "help_all",
    "help_awake",
    "pool",
    "slots",
)


def verify():
    previous.verify()
    pins = json.loads(PINS.read_bytes())
    require(len(pins["refs"]) == len({(f, k) for f, k, _ in pins["refs"]}) == 67, "missing rule")
    for f, k, h in pins["refs"]:
        require(digest(read(f, k)) == h, "changed source " + f + k)
    require(
        pins["previous"] == sha(previous.PINS.read_bytes()) and pins["history"] == sha(HISTORY.read_bytes()),
        "prior changed",
    )
    return pins


def check(row, case, n):
    require(all(type(x) is int and x >= 0 for x in row.values()), "not a count")
    require(
        row["recognized"] == n
        and row["prompt"] + row["delayed"] == n
        and row["prompt"] <= n
        and row["redirect"] <= row["redirected"] <= row["redirect"] * 3,
        "bad intervention",
    )
    require(
        row["up"] + row["unresolved"] + row["lost"] == 3 * n
        and row["up"] + row["unresolved"] == row["alive"]
        and row["active"] <= row["up"]
        and row["stable"] <= row["unresolved"]
        and row["helpedUp"] <= row["recovered"] <= row["falls"],
        "missing or duplicated NPC",
    )
    require(
        row["acting"] == row["ownTurn"] + row["othersTurn"] <= 4 * n
        and row["partyDown"] == row["ownDown"] + row["othersDown"] <= 4 * n
        and row["crewAndMilitia"] <= row["allUp"] <= n,
        "mixed groups",
    )
    require(
        row["blockedHits"] <= row["parry"] <= 4 * n
        and row["stuns"] <= 2 * n
        and row["bowHits"] <= row["bows"] <= 3 * n,
        "invalid action budget",
    )
    if case.approach == "open":
        require(
            row["beforeZero"] == row["falls"] == row["atVeterans"] == 0 and row["allUp"] == n, "stale health"
        )
    if case.approach == "quiet":
        require(
            row["prompt"] == n and not row["delayed"] and not row["noPartyTurn"], "penalty for low initiative"
        )
    if case.approach == "guide":
        require(row["arrowsLeft"] == 19 * n, "missing or extra shot")
    if not case.saves:
        require(row["lost"] == row["falls"] and not row["recovered"], "revived corpse")
    if not case.heal:
        require(not row["rescues"], "unpaid recovery")
    if "neither" in row:
        require(
            row["frontOnly"] + row["lateOnly"] + row["frontBoth"] + row["neither"] == n
            and row["frontBoth"] + row["lateOnly"] == row["crewAndMilitia"],
            "different opening",
        )


def check_after(start, r, n):
    for k in ("up", "falls", "soldierTurns", "recovered", "helpedUp", "slots", "natural", "stable"):
        require(start[k] == r[k], "mismatched initial state")
    for prefix in ("solo_", "help_"):
        require(
            r[prefix + "safe"] + r[prefix + "out"] == 3 * n
            and r[prefix + "awake"] + r[prefix + "stable"] == r[prefix + "safe"]
            and r[prefix + "all"] <= n
            and r[prefix + "successes"] <= r[prefix + "visits"],
            "casualty missing",
        )
    require(r["spared"] == r["help_safe"] - r["solo_safe"], "unmatched outcome")


def check_move(v, tag, n):
    require(
        v["lay"] + v["check"] + v["cure"] == v["moved"] <= n
        and v["tended"] <= v["moved"]
        and v["lay"] <= v["pool"]
        and v["surge"] <= v["actionDash"]
        and v["focus"] <= v["bonusDash"]
        and v["nearEnemy"] <= v["moved"]
        and v["help_awake"] <= v["help_safe"] <= 3 * n,
        "invalid physical rescue",
    )
    if tag == "spent":
        require(not v["surge"] and not v["focus"], "overspent limited resource")
    if tag != "touch":
        require(not v["cure"], "incorrect touch control")


def plan_keys(cards, name):
    jobs = study.group(cards, name)
    full = {t[0] for t in jobs}
    close = {
        t[0]
        for t in jobs
        if any(
            a.aid.pool
            or a.aid.fighter >= 2
            or a.aid.hand.entry.seat.swift
            or a.aid.hand.entry.seat.speed >= 50
            for a, _ in t[1]
        )
    }
    require(len(full) == (1096 if name == "all" else 28), "wrong denominator")
    return full, close


def received(folder, h, expected, identities, grids, name):
    raw = json.loads((folder / "sums.json").read_bytes())
    require(digest(raw) == h, "verify new results: " + folder.name)
    arms = {f"{m}/{x}" for m, x in product(grids, expected)}
    out = defaultdict(dict)
    for key, b, r in raw:
        k = tuple(key)
        require(
            k in identities and b in study.SEEDS[name] and b not in out[k] and r.keys() == arms,
            "unpaired trial",
        )
        out[k][b] = r
    require(identities == out.keys() and len(raw) == len(identities) * 2, "incomplete cohort")
    return dict(out)


def inspect(name, paths, hashes, groups, grids):
    full, close = groups
    cases = study.conditions(name)
    loaded = []
    for path, h, domain, cohort in zip(
        paths,
        hashes,
        (cases, later.STUDY, ("quietSaves", "spent", "quiet", "touch")),
        (full, full, close),
        strict=True,
    ):
        loaded.append(received(path, h, domain, cohort, grids, name))
    main, rescue, contact = loaded
    n = study.STARTS[name]
    for k, g in main.items():
        for b, arms in g.items():
            for idx, t in arms.items():
                code = idx.split("/")[1]
                check(t, cases[code], n)
                if code in later.STUDY:
                    check_after(t, rescue[k][b][idx], n)
            for idx, t in contact.get(k, {}).get(b, {}).items():
                check_move(t, idx.split("/")[1], n)
    return loaded


def receipts(data, name):
    keys = sorted({k for g in data.values() for r in g.values() for t in r.values() for k in t})
    return [
        {
            **tab.named(k),
            "study": name,
            "batch": b,
            "condition": label,
            "count": study.STARTS[name],
            **{h: x.get(h, "") for h in keys},
        }
        for k, g in sorted(data.items())
        for b, row in g.items()
        for label, x in sorted(row.items())
    ]


def total(g, tag):
    r = Counter()
    for row in g.values():
        r.update(row[tag])
    return r


def view(name, group, selected, attrs, primary):
    summaries = []
    for k, g in sorted(group.items()):
        ref = group[tab.REF + (k[3],)]
        for tag in selected:
            label = primary + "/" + tag
            a = total(g, label)
            b = total(ref, label)
            n = study.STARTS[name] * 2
            values = tab.delta(
                {h: F(a[h], n) for h in attrs}, {h: F(b[h], n) for h in attrs}, set(attrs) - UNIT
            )
            for field in attrs:
                if field not in a or field not in b:
                    require(
                        field in ("more", "less") and tag not in ("quietSaves", "quietNoAid"),
                        "missing measure",
                    )
                    values[field] = values[field + "Net"] = ""
            summaries.append({**tab.named(k), "study": name, "condition": tag, **values})
    return summaries


def combine(name, primary, rows, later_views, moving):
    # Assign the original result to a seat only after proving its budget
    # cannot fund an approach plus one of the tested forms of aid.
    out = {}
    for k, g in rows.items():
        out[k] = {}
        for b, t in g.items():
            base = primary + "/quietSaves"
            static = {**t[base], **later_views[k][b][base]}
            row = {"stationary": static}
            for label in ("quietSaves", "spent", "touch"):
                if k in moving:
                    rec = moving[k][b][primary + "/" + label]
                else:
                    rec = {a: static[a] for a in TRAVEL}
                    rec.update(
                        dict.fromkeys(
                            ("moved", "tended", "lay", "cure", "check", "nearEnemy", "focus", "surge"), 0
                        )
                    )
                row[label] = rec
            out[k][b] = row
    return out


def path_means(name, combined):
    extra = ("moved", "tended", "lay", "cure", "check", "nearEnemy", "focus", "surge")
    out = []
    n = study.STARTS[name] * 2
    for k, g in sorted(combined.items()):
        ref = combined[tab.REF + (k[3],)]
        for label in ("quietSaves", "spent", "touch"):
            a, b = total(g, label), total(ref, label)
            stats = tab.delta(
                {h: F(a[h], n) for h in TRAVEL + extra},
                {h: F(b[h], n) for h in TRAVEL + extra},
                set(TRAVEL) - UNIT,
            )
            out.append({**tab.named(k), "study": name, "condition": label, **stats})
    return out


def directions(name, grids, primary, main, rescue, combined):
    counts = Counter()
    flips = []

    def pair(scope, group, start, end, items):
        for k, g in group.items():
            if k[1] == "replacement":
                continue
            ref = group[tab.REF + (k[3],)]
            for old, new in items:
                changes = []
                for b in study.SEEDS[name]:
                    changes.append((g[b][end][new] - g[b][start][old], ref[b][end][new] - ref[b][start][old]))
                x, y = map(sum, zip(*changes, strict=True))
                flag = classify((x, x), (y, y))
                measure = old if old == new else old + " -> " + new
                counts[scope, k[3], measure, start + " -> " + end, flag] += 1
                if flag.startswith("opposite"):
                    flips.append(
                        {
                            **tab.named(k),
                            "study": name,
                            "scope": scope,
                            "metric": measure,
                            "start": start,
                            "end": end,
                            "own": x,
                            "substitute": y,
                            "net": x - y,
                            "bothBatches": all(classify((d, d), (e, e)) == flag for d, e in changes),
                        }
                    )

    cases = study.conditions(name)
    metrics = [(v, v) for v in ("allUp", "soldierTurns", "acting", "partyDown", "crewAndMilitia")]
    for a, b in SHIFTS:
        if a in cases and b in cases:
            pair("contact", main, primary + "/" + a, primary + "/" + b, metrics)
    for other in grids:
        if other == primary:
            continue
        for tag in cases:
            pair("contact", main, primary + "/" + tag, other + "/" + tag, metrics)
    for tag in later.STUDY:
        a = primary + "/" + tag
        pair(
            "after",
            rescue,
            a,
            a,
            (("solo_all", "help_all"), ("solo_safe", "help_safe"), ("solo_awake", "help_awake")),
        )
    pair("after", rescue, primary + "/quietNoAid", primary + "/quietSaves", [(x, x) for x in AUX[:5]])
    for left, right in (("stationary", "quietSaves"), ("spent", "quietSaves"), ("quietSaves", "touch")):
        pair(
            "movement",
            combined,
            left,
            right,
            [(x, x) for x in ("allUp", "soldierTurns", "help_all", "solo_safe", "help_awake")],
        )
    summaries = []
    for tag in ("contact", "after", "movement"):
        groups = Counter({k[1:]: v for k, v in counts.items() if k[0] == tag})
        summaries.extend(tab.summarize(groups, "road-" + name + "-" + tag))
    require(len(flips) == sum(r["opposite-up"] + r["opposite-down"] for r in summaries), "missing reversals")
    return summaries, flips


def history(rows):
    with HISTORY.open(encoding="utf-8-sig") as f:
        result = list(csv.DictReader(f))
    for scope in sorted({r["study"] for r in rows}):
        for anchor in ("Ref", "Bard"):
            subset = [r for r in rows if r["study"] == scope and r["anchor"] == anchor]
            stat = {h: sum(r[h] for r in subset) for h in LABELS}
            result.append({"scope": scope + "-" + anchor, "n": sum(stat.values()), **stat})
    return result


def witness(cards, field, paths):
    todo = {t[0][0]: t for t in study.group(cards, "fresh") if t[0][-1] == "Ref"}
    variants = study.conditions("fresh")
    out = {}
    for b in study.SEEDS["fresh"]:
        for i in range(study.STARTS["fresh"]):
            if len(out) == 5:
                return out
            seed = b * 10000 + i

            def replay(actor, label, mobile=False, *, seed=seed):
                g = Round(field, assemble(draw(todo[actor], seed)), tape(seed), variants[label], debug=True)
                if mobile:
                    move.play(g, paths)
                else:
                    g.play()
                return g

            def describe(g, *, seed=seed):
                result = g.result()
                return {
                    "seed": seed,
                    "order": g.order,
                    "log": g.line.log,
                    "activity": g.up,
                    "party": [p.hp for p in g.state.people],
                    "firstOpportunity": g.arrive.offer,
                    "exposed": g.arrive.exposed,
                    "diverted": g.arrive.redirected,
                    "spells": g.relief.spells,
                    "uses": [p.uses for p in g.state.people],
                    "final": g.line.hp,
                    "died": g.line.dead,
                    "rejoined": g.line.rejoined,
                    "deaths": [g.line.passed, g.line.fails],
                    "troopActions": result["soldierTurns"],
                    "prompt": result["prompt"],
                    "individual": g.arrive.personal_prompt,
                    "held": sorted(g.arrive.passed_by),
                    "slots": result["slots"],
                    "stable": g.line.stable,
                    "healingPool": result["pool"],
                }

            if "locked" not in out:
                x = replay("Ref", "open")
                if not x.up and len(x.arrive.redirected) == 3:
                    out["locked"] = describe(x)
            if "relief" not in out:
                y = replay("Cleric", "quietSaves")
                if y.line.rejoined:
                    out["relief"] = {"saves": describe(y), "death": describe(replay("Cleric", "quiet"))}
            if "waiting" not in out:
                z = replay("Ref", "guide")
                if z.line.dead and z.arrive.skipped:
                    cmp = replay("Ref", "quiet")
                    if not cmp.line.dead:
                        out["waiting"] = {"guide": describe(z), "first": describe(cmp)}
            if "walk" not in out:
                pal = replay("Paladin", "quietSaves", True)
                if pal.line.rejoined and pal.relief.trip:
                    out["walk"] = describe(pal)
            if "twenty" not in out:
                rescue = replay("Fighter", "quietSaves", True)
                if rescue.line.stable:
                    base = replay("Fighter", "quietSaves")
                    if base.line.natural:
                        out["twenty"] = {"medic": describe(rescue), "without": describe(base)}
    require(len(out) == 5, "look for changed first aid witness")
    return out


def handoff(folder, pins, grids, primary, cards, main, after, combined):
    source = received(folder, pins["handoff"], bridge.CASES, plan_keys(cards, "fresh")[0], grids, "fresh")
    n = study.STARTS["fresh"]
    for key, series in source.items():
        for b, entries in series.items():
            for tag, r in entries.items():
                mode, case = tag.split("/")
                counts = [r.setdefault("survivorMask" + str(i), 0) for i in range(8)]
                require(
                    sum(counts) == n
                    and counts[0] == r["noneAlive"]
                    and counts[7] == r["allAlive"]
                    and r["atLeastOne"] + r["noneAlive"] == n
                    and r["canWalk"] + r["onlyStable"] == r["atLeastOne"]
                    and r["awake"] + r["deaths"] + r["stable"] == 3 * n
                    and r["allAwake"] <= r["allAlive"] <= r["atLeastOne"],
                    "status or membership mismatch",
                )
                require(
                    r["gain"] - r["loss"] == r["atLeastOne"] - entries[mode + "/quiet"]["atLeastOne"],
                    "link broken",
                )
                if case != "mobile":
                    raw = main[key][b][tag]
                    require(
                        raw["allUp"] == r["firstAllUp"] and raw["partyDown"] == r["partyDown"],
                        "different opening",
                    )
                    if case in later.STUDY:
                        old = after[key][b][tag]
                        require(
                            old["help_all"] == r["allAlive"] and old["help_awake"] == r["awake"],
                            "later help changed",
                        )
                elif mode == primary:
                    trial = combined[key][b]["quietSaves"]
                    require(
                        trial["allUp"] == r["firstAllUp"] and trial["help_all"] == r["allAlive"],
                        "approach mismatch",
                    )
    attrs = (
        "firstAllUp",
        "allAwake",
        "allAlive",
        "noneAlone",
        "noneAlive",
        "atLeastOne",
        "canWalk",
        "onlyStable",
        "gain",
        "loss",
        "deaths",
        "stable",
        "awake",
        "partyDown",
    )
    return receipts(source, "fresh"), view("fresh", source, bridge.CASES, attrs, primary)


def build(paths):
    *inputs, start, end, reach, extra, late, mobile, check, out = paths
    require(len(inputs) == 6 and not out.resolve().is_relative_to(ROOT.resolve()), "external work only")
    pins = verify()
    cards = load(*inputs, study.SIGNATURE)
    boards, frames, plans, choice = move.prepare()
    primary = choice["primary"]
    grids = [k for k in boards if k not in choice["quarantined"]]
    require(choice == study.fields()[1], "roll over every affected panel before reporting")
    tables = defaultdict(list)
    for name, folders in (("all", (start, end, reach)), ("fresh", (extra, late, mobile))):
        result = inspect(name, folders, pins["runs"][name], plan_keys(cards, name), grids)
        main, rescue, _ = result
        combined = combine(name, primary, *result)
        for key, src in zip(("rounds", "recovery", "paths"), result, strict=True):
            tables[key].extend(receipts(src, name))
        tables["opening"].extend(view(name, main, SHOW, MEASURES, primary))
        tables["aftermath"].extend(view(name, rescue, later.STUDY, AUX, primary))
        tables["approach"].extend(path_means(name, combined))
        if name == "fresh":
            tables["survivors"], tables["handoff"] = handoff(
                check, pins, grids, primary, cards, main, rescue, combined
            )
        labels, flips = directions(name, grids, primary, main, rescue, combined)
        tables["directions"].extend(labels)
        tables["opposite"].extend(flips)
    tables["history"] = history(tables["directions"])
    field = Field(boards[primary], frames[primary])
    sketches = witness(cards, field, plans[primary])
    out.mkdir()
    files = [
        tab.save(out, k, r, compress=k not in {"directions", "history", "handoff"}) for k, r in tables.items()
    ]
    for k in ("opening", "aftermath", "approach"):
        files.append(tab.save(out, k + "-fresh", [r for r in tables[k] if r["study"] == "fresh"]))
    scripts = {
        p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("trail_*")) if p.suffix in (".mjs", ".py")
    }
    audit = {
        "rankEligible": False,
        "rules": sha(PINS.read_bytes()),
        "script": scripts,
        "files": files,
        "ruler": choice,
        "profiles": len(cards),
        "prices": study.SIGNATURE,
        "panels": digest(frames),
        "movement": digest(plans),
        "batches": study.SEEDS,
        "starts": study.STARTS,
        "soloSurvival": str(later.exact()),
        "examples": sketches,
    }
    (out / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return [f[:2] for f in files]


if __name__ == "__main__":
    print(build(list(map(Path, sys.argv[1:]))))
