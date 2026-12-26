"""Paired exposures and complete-job contributions including unposted parties."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from ..storage import ROOT
from . import egress_choice as ledge
from . import egress_line as line
from . import egress_tactics as tactics
from . import rally_report as earlier
from .chain_catalog import read, require
from .chapter_trials import save
from .choice_review import schedules
from .egress_trials import CUES, KEYS, POLICIES, basecases, boards
from .live_pilot import sha
from .rally_trials import SUPPLIES
from .secure_checks import direction
from .validation import digest

HERE = Path(__file__).parent
PRIOR = ROOT / "docs/work-notes/rally-20261219"
PINS = HERE / "egress_sources.json"
RULES = (
    *POLICIES,
    *(k for k in ledge.OPTIONS if k != "floor"),
    "yield",
    "handover",
    *(n for n in tactics.ARMS if n not in POLICIES),
)
PAIRS = (
    ("prior", "floor"),
    ("floor", "spare"),
    ("spare", "press"),
    ("spare", "low"),
    ("spare", "high"),
    ("high", "expose"),
    ("openFloor", "expose"),
    ("floor", "openFloor"),
    ("low", "lowOpen"),
    ("stay", "high"),
    ("high", "highPress"),
    ("high", "check"),
    ("check", "safeOnly"),
    ("check", "checkGround"),
    ("check", "exposedCheck"),
    ("check", "tenth"),
    ("floor", "look"),
    ("floor", "healOnly"),
    ("look", "wait"),
    ("wait", "yield"),
    ("healOnly", "handover"),
    ("wait", "highLook"),
    ("wait", "lowLook"),
    ("check", "checkLook"),
    ("checkLook", "openHigh"),
    ("openFloor", "openLook"),
    ("openLook", "openWait"),
    ("floor", "check"),
    ("floor", "yield"),
    ("spare", "treated"),
    ("spare", "fit"),
    ("spare", "screen"),
    ("treated", "fit"),
    ("press", "treated"),
    ("press", "fit"),
    ("treated", "balance"),
    ("handover", "balance"),
    ("balance", "alert"),
    ("balance", "back"),
    ("back", "backOpen"),
    ("openFloor", "openPress"),
    ("openPress", "alert"),
    ("check", "back"),
    ("floor", "balance"),
    ("floor", "fit"),
    ("floor", "treated"),
)
SIGNALS = (
    "delivered",
    "returned",
    "outside",
    "dead",
    "passed",
    "selfSafe",
    "otherSafe",
    "selfDead",
    "otherDead",
    "totalSlots",
)
DIV = {"outside": 4, "passed": 4, "dead": 4, "otherSafe": 3, "otherDead": 3}
STUDY = (
    "floor",
    "spare",
    "press",
    "high",
    "stay",
    "check",
    "safeOnly",
    "exposedCheck",
    "yield",
    "healOnly",
    "look",
    "wait",
    "checkLook",
    "balance",
    "treated",
    "fit",
    "screen",
    "alert",
    "back",
    "backOpen",
)
CASESETS = ("floor", "check", "safeOnly", "press", "high", "expose", "wait", "checkLook")


def verify():
    earlier.verify()
    pins = json.loads(PINS.read_bytes())
    for name, h in pins["files"].items():
        require(sha((ROOT / name).read_bytes()) == h, "new dependency " + name)
    for f, k, h in pins["objects"]:
        require(digest(read(f, k)) == h, "changed rule " + f + k)
    require(len(pins["objects"]) == len({(f, k) for f, k, h in pins["objects"]}), "duplicate rule")
    require(len(set(RULES)) == len(RULES) and len(set(KEYS)) == len(KEYS), "duplicate column")
    return pins


def rows(name):
    with gzip.open(PRIOR / (name + ".csv.gz"), "rt", encoding="utf-8-sig") as stream:
        yield from csv.DictReader(stream)


def facts(raw, hero, i, j):
    x = dict(zip(KEYS, raw, strict=True))
    x["urgent"] = x.pop("cue")
    x["rescuerDropped"] = x.pop("dropAfter")
    outer, died, crossed = x["outside"], x["dead"], x["passed"]
    h, t = outer >> j & 1, outer >> i & 1
    require(
        0 <= i < 4
        and 0 <= j < 4
        and i != j
        and 0 <= outer <= 15
        and 0 <= died <= 15
        and not (outer & died)
        and not (crossed & ~outer)
        and 0 <= x["returned"] <= x["delivered"] <= x["acquired"] <= 1
        and x["delivered"] == int(bool(crossed))
        and x["returned"] == int(crossed == 15)
        and x["buddySafe"] == h
        and x["leadSafe"] == t
        and x["bothOut"] == h * t
        and x["leadLost"] == (died >> i & 1)
        and x["buddyLost"] == (died >> j & 1),
        "unmatched outcome",
    )
    raised = int(x["rescued"] > 0)
    require(
        x["postSafe"] == raised * t
        and x["postDeath"] == raised * x["leadLost"]
        and x["postBoth"] == h * t * raised
        and x["returnedAfterAid"] == h * raised
        and x["lowerAid"] <= x["rescued"]
        and x["firstLift"] <= raised
        and x["firstLift"] <= x["up"]
        and x["actedAfter"] <= raised
        and x["oaDown"] <= x["oaHit"] <= x["opportunity"]
        and x["sameTurn"] <= x["attemptLeave"] <= x["up"] <= x["planned"] <= x["acquired"]
        and x["staged"] + x["failedStage"] + x["noRoom"] == x["stageTry"]
        and x["wasHelper"] == int(j == hero),
        "unpaid or duplicate effect",
    )
    x["outside"] = outer.bit_count()
    x["dead"] = died.bit_count()
    x["passed"] = crossed.bit_count()
    x.update(
        n=1,
        treated=raised,
        threatened=int(x["windows"] > 0),
        outBoth=h * t,
        below=int(x["lowerAid"] > 0),
        helpedDead=x["buddyLost"] * raised,
        declinedButAided=raised * int(x["declined"] > 0),
        lastTurn=int(x["ownOutTurn"] >= 9),
        shaken=x["slipped"],
        postUnclear=raised * (1 - h - x["buddyLost"]),
        budgetShort=int(x["planned"] and x["margin"] < 0),
        savedByHero=int(hero == j) * raised,
        savedHero=int(hero == i) * raised,
        selfSafe=outer >> hero & 1,
        selfDead=died >> hero & 1,
        otherSafe=x["outside"] - (outer >> hero & 1),
        otherDead=x["dead"] - (died >> hero & 1),
    )
    return x


def joined(primary, look, rope, policy):
    values = {}
    proof = {}
    for name, (v, log) in zip(POLICIES, primary, strict=True):
        values[name] = v
        if log:
            proof[name] = log
    approach = {}
    for name, (v, log) in zip(ledge.OPTIONS, look, strict=True):
        part = v[: len(KEYS)]
        approach[name] = dict(zip(ledge.EXTRA, v[len(KEYS) :], strict=True))
        require(values.setdefault(name, part) == part, "different wall")
        if log:
            proof[name] = log
    aids = {}
    for name, (v, record, log) in zip(line.ARMS, rope, strict=True):
        require(values.setdefault(name, v) == v, "changed attack trace " + name)
        aids[name] = dict(zip(line.EXTRA, record, strict=True))
        if log:
            require(aids[name]["opposed"], "no line")
    choices = {}
    for name, (v, record, log) in zip(tactics.ARMS, policy, strict=True):
        require(values.setdefault(name, v) == v, "nonidentical retreat " + name)
        choices[name] = dict(zip(tactics.EXTRA, record, strict=True))
        if log:
            proof[name] = log
    # No counterfactual differences before a visible treatment.
    for name in ("press", "treated", "fit", "screen"):
        require(
            all(
                choices[name][t] == choices["spare"][t]
                for t in (
                    "knows",
                    "justHealed",
                    "readyHP",
                    "spareMovement",
                    "ropeNow",
                    "canShield",
                    "spent",
                    "postActionHP",
                    "stepPlan",
                )
            ),
            "earlier intervention",
        )
    require(set(values) == set(RULES), "missing route")
    return values, proof, approach, aids, choices


def ledger(key, v, i, j):
    name = key[-1]
    steps, actions = v
    heals = [e for e in actions if e[1] not in ("down", "saw")]
    require(all(0 < turn <= 10 and hp > 0 for turn, k, hp in heals), "unobserved heal")
    lower = [e for e in steps if e[1] == "below"]
    if name not in ("prior", "expose", "openHigh"):
        require(all(not (a[2] < 85 == b[2] and b[1] > 0) for _, __, a, b, *_ in lower), "through floor")
    return len(heals), len(lower)


def compare(a, b, r):
    r["gain"] += int(b["delivered"] > a["delivered"])
    r["loss"] += int(b["delivered"] < a["delivered"])
    r["bothGain"] += int(b["bothOut"] > a["bothOut"])
    r["bothLoss"] += int(b["bothOut"] < a["bothOut"])
    r["savedHelper"] += int(b["buddyLost"] < a["buddyLost"])
    r["lostHelper"] += int(b["buddyLost"] > a["buddyLost"])
    r["savedLead"] += int(b["leadLost"] < a["leadLost"])
    r["lostLead"] += int(b["leadLost"] > a["leadLost"])
    r["moreSafe"] += int(b["outside"] > a["outside"])
    r["lessSafe"] += int(b["outside"] < a["outside"])
    r["commonTreatment"] += a["treated"] * b["treated"]
    r["oldReturned"] += a["returnedAfterAid"] * b["treated"]
    r["newReturned"] += b["returnedAfterAid"] * a["treated"]
    r["oldPair"] += a["postBoth"] * b["treated"]
    r["newPair"] += b["postBoth"] * a["treated"]
    r["oldOnly"] += int(a["treated"] and not b["treated"])
    r["newOnly"] += int(b["treated"] and not a["treated"])


def accumulate(all_sets, actors, tables):
    totals = defaultdict(Counter)
    ability = defaultdict(Counter)
    cues = defaultdict(Counter)
    differences = defaultdict(Counter)
    sees = defaultdict(Counter)
    rolls = defaultdict(Counter)
    events = defaultdict(list)
    firsthelp = defaultdict(Counter)
    casts = defaultdict(Counter)
    for first, second, third, fourth in zip(*all_sets, strict=True):
        seed, k, m, items = first
        require(first[:3] == second[:3] == third[:3] == fourth[:3], "not the same team")
        _, seats, trio = actors[seed]
        hero = seats.index(0)
        names = [trio[x - 1] if x else k.split("/")[0] for x in seats]
        batch = seed // 10000
        group = "six" if batch < 967003 else "four"
        for a, b, c, d in zip(items, second[3], third[3], fourth[3], strict=True):
            pre, i, j, data = a
            require(a[:3] == b[:3] == c[:3] == d[:3], "different participants")
            for cue, raw, other, harness, command in zip(CUES, data, b[3], c[3], d[3], strict=True):
                q = (group, m, pre, cue)
                combined, w, sight, cost, decisions = joined(raw, other, harness, command)
                states = {}
                for label, row in combined.items():
                    x = states[label] = facts(row, hero, i, j)
                    addr = (k, pre + "/" + cue + "/" + label, m, batch)
                    totals[addr].update(x)
                    if label in CASESETS:
                        if x["planned"]:
                            cover = (
                                "rightAway"
                                if x["immediate"] and x["free"]
                                else "noLine"
                                if not x["free"]
                                else "later"
                            )
                            condition = "hurt" if x["injured"] else "fit"
                            timed = "short" if x["margin"] < 0 else "exact" if x["margin"] == 0 else "extra"
                            for kind, name in (
                                ("return", cover),
                                ("body", condition),
                                ("window", timed),
                                ("class", names[j]),
                            ):
                                ability[(*q, label, kind, name)].update(x)
                        if label in w:
                            heals, below = ledger((*q, label), w[label], i, j)
                            require(heals == x["rescued"] and below == x["lowerAid"], "inconsistent rescue")
                            if heals or x["fell"] or x["oaDown"] or x["sameTurn"]:
                                events[(*q, label)].append(
                                    {
                                        "sample": group,
                                        "grid": m,
                                        "plan": pre,
                                        "cue": cue,
                                        "policy": label,
                                        "seed": seed,
                                        "path": k,
                                        "hero": hero,
                                        "collector": i,
                                        "helper": j,
                                        "class": names[j],
                                        "startHP": x["initialHP"],
                                        "leadSafe": x["leadSafe"],
                                        "helperSafe": x["buddySafe"],
                                        "leadDead": x["leadLost"],
                                        "helperDead": x["buddyLost"],
                                        "delivered": x["delivered"],
                                        "detail": json.dumps(w[label], separators=(",", ":")),
                                    }
                                )
                    if label in STUDY and x["treated"]:
                        cues[(*q, label)].update(x)
                for name, v in sight.items():
                    r = sees[(*q, name)]
                    r.update(v)
                    r["sawAlive"] += v["sighted"] - v["watchDown"]
                    require(v["fromWell"] <= v["watchDown"] <= v["sighted"], "false observation")
                for name, v in cost.items():
                    require(
                        v["passed"] <= v["opposed"] and v["afterSwitch"] <= v["afterSight"],
                        "undocumented switch",
                    )
                    rolls[(*q, name)].update(v)
                for name, v in decisions.items():
                    x = states[name]
                    require(
                        v["justHealed"] == x["firstLift"]
                        and v["direct"] == x["recoverBeforeLeave"]
                        and not (v["spent"] and v["charge"]),
                        "invalid tactical expense",
                    )
                    casts[(*q, name)].update(n=1, **v)
                    if v["justHealed"] and name in ("spare", "press", "treated", "fit", "screen"):
                        for status in ("all", "fit" if v["readyHP"] else "hurt"):
                            target = firsthelp[(*q, name, status)]
                            target.update(
                                **{
                                    k: x[k]
                                    for k in (
                                        "buddySafe",
                                        "leadSafe",
                                        "buddyLost",
                                        "leadLost",
                                        "bothOut",
                                        "delivered",
                                        "returned",
                                        "opportunity",
                                        "oaHit",
                                        "oaDown",
                                        "featherCost",
                                        "paidAid",
                                        "sameTurn",
                                        "dropped",
                                        "spare",
                                        "afterCare",
                                        "totalSlots",
                                    )
                                }
                            )
                            target.update(n=1, **v)
                for old, new in PAIRS:
                    compare(states[old], states[new], differences[(*q, old, new)])
    for ident in sorted(events):
        tables["examples"].extend(events[ident])
    for title, store, fields in (
        ("availability", ability, ("policy", "factor", "value")),
        ("treated", cues, ("policy",)),
        ("differences", differences, ("base", "policy")),
        ("sight", sees, ("policy",)),
        ("line", rolls, ("policy",)),
        ("firstAid", firsthelp, ("policy", "status")),
        ("options", casts, ("policy",)),
    ):
        for key, c in sorted(store.items()):
            tables[title].append(
                {**dict(zip(("sample", "grid", "plan", "cue", *fields), key, strict=True)), **c}
            )
    return totals


def populations(totals, tables, modes, plans):
    old = {
        (r["path"], r["mode"], r["plan"], r["policy"], int(r["batch"])): r
        for r in rows("panels")
        if r["policy"] in CUES and r["mode"] in modes
    }
    measured = {}
    for group in ("six", "four"):
        cases = basecases(group)
        batches = sorted({s // 10000 for s, _, _ in cases})
        require(len(batches) * 286 == len(cases), "wrong panels")
        for m in sorted(modes):
            for pre in SUPPLIES:
                for cue in CUES:
                    for name in RULES:
                        jobs = {}
                        for k in earlier.PATHS:
                            partial = Counter()
                            total = Counter()
                            for batch in batches:
                                previous = old[k, m, pre, cue, batch]
                                baseline = totals[k, pre + "/" + cue + "/prior", m, batch]
                                key = (k, pre + "/" + cue + "/" + name, m, batch)
                                result = totals[key]
                                require(
                                    result["n"] == baseline["n"] == int(previous["posted"]),
                                    "different eligibility",
                                )
                                v = measured[key] = {
                                    t: int(previous[t]) + result[t] - baseline[t] for t in SIGNALS
                                }
                                require(
                                    0 <= v["returned"] <= v["delivered"] <= 286
                                    and v["passed"] <= v["outside"]
                                    and v["dead"] + v["outside"] <= 4 * 286
                                    and min(v.values()) >= 0,
                                    "damaged denominator",
                                )
                                total.update(v)
                                partial.update(result)
                                tables["panels"].append(
                                    {
                                        "sample": group,
                                        "grid": m,
                                        "plan": pre,
                                        "cue": cue,
                                        "policy": name,
                                        "path": k,
                                        "batch": batch,
                                        "n": 286,
                                        "posted": result["n"],
                                        **v,
                                    }
                                )
                            label = {
                                "sample": group,
                                "grid": m,
                                "plan": pre,
                                "cue": cue,
                                "policy": name,
                                "path": k,
                            }
                            tables["same"].append({**label, **partial})
                            tables["whole"].append({**label, "n": len(cases), **total})
                            jobs[k] = total
                        for metric in SIGNALS:
                            ref = jobs["Ref"][metric]
                            scale = F(1 if metric == "totalSlots" else 100, len(cases) * DIV.get(metric, 1))
                            for who, rule in plans.items():
                                points = rule.describe(
                                    {k: (jobs[k][metric] - ref) * scale for k in rule.paths}
                                )
                                tables["net"].append(
                                    {
                                        "sample": group,
                                        "grid": m,
                                        "plan": pre,
                                        "cue": cue,
                                        "policy": name,
                                        "metric": metric,
                                        "class": who,
                                        "n": len(cases),
                                        "ref": float(ref * scale),
                                        "value": float(points.point + ref * scale),
                                        "net": float(points.point),
                                        "low": float(points.low),
                                        "high": float(points.high),
                                    }
                                )
        pairs = [(f"{p}/{cue}/{a}", f"{p}/{cue}/{b}") for p in SUPPLIES for cue in CUES for a, b in PAIRS]
        pairs.extend((f"{p}/distress/{k}", f"{p}/quietCall/{k}") for p in SUPPLIES for k in STUDY)
        for b in range(0, len(batches), 2):
            direction(
                tables, "egress-" + str(batches[b]), measured, "Ref", pairs, SIGNALS, batches[b : b + 2]
            )


def load(folder, key):
    v = json.loads((folder / "sums.json").read_bytes())
    require(digest(v) == key, "different run " + folder.name)
    return v


def report(inputs, folder, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "external directory required"
    )
    pins = verify()
    tables = defaultdict(list)
    with (PRIOR / "history.csv").open(encoding="utf-8-sig") as f:
        tables["history"].extend(csv.DictReader(f))
    plans = schedules(inputs / "books", tables)
    prior = json.loads((PRIOR / "audit.json").read_bytes())
    maps, selection = boards()
    actors = {s: (s, seats, trio) for series in ("six", "four") for s, seats, trio in basecases(series)}
    inputs_ = []
    for name in ("match", "ledge", "rope", "judgment"):
        dataset = load(folder / name, pins["runs"][name])
        require(
            len(dataset) == len({tuple(r[:3]) for r in dataset}) and all(r[0] in actors for r in dataset),
            "unpaired job",
        )
        if name in ("match", "ledge"):
            pilot = load(folder / ("spot" if name == "match" else "sample"), pins["pilot"][name])
            require(dataset[::71] == pilot, "worker partition changed a trajectory")
        inputs_.append(dataset)
        print(name, len(dataset), flush=True)
    n = len(inputs_[0])
    require(n == prior["paired"] or selection["quarantined"], "partial roster")
    totals = accumulate(inputs_, actors, tables)
    del inputs_, dataset
    population = sum(v["n"] for (k, name, m, b), v in totals.items() if name.endswith("quietCall/prior"))
    require(population == prior["effective"] or selection["quarantined"], "missing condition")
    print("conditions", population, flush=True)
    populations(totals, tables, maps, plans)
    added = [r for r in tables["history"] if r["scope"].startswith("secure-egress-")]
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in added) == len(tables["opposite"]),
        "reversal mismatch",
    )
    files = []
    out.mkdir()
    for key, data in sorted(tables.items()):
        require(data and all(set(v) == set(data[0]) for v in data), "different headers " + key)
        require(all(r.get("cue", CUES[0]) in CUES for r in data), "signal label collision")
        files.append(save(out, key, data, compress=key not in ("weights", "history")))
    audit = {
        "schema": 1,
        "formal": False,
        "weightsChanged": False,
        "maps": selection,
        "policies": RULES,
        "cues": CUES,
        "posts": n,
        "conditions": population,
        "prior": sha(PINS.read_bytes()),
        "comparisons": PAIRS,
        "files": files,
        "code": {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("egress_*.py"))},
        "reversalChecks": sum(r["n"] for r in added),
        "opposite": len(tables["opposite"]),
        "both": sum(x["both"] for x in tables["opposite"]),
    }
    (out / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n")
    print(audit["reversalChecks"], audit["opposite"], audit["both"], len(files))


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
