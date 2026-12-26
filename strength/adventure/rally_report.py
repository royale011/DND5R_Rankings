"""Receipt checks, paired changes, controls and fixed-share net contributions."""

import csv
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from ..storage import ROOT
from .chain_catalog import read, require
from .chapter_trials import save
from .choice_review import names, schedules
from .live_pilot import sha
from .rally_response import CONTROLS, OBS, RECHECK
from .rally_tiers import summary
from .rally_trials import ARMS, FIELDS, SUPPLIES, TAGS, basecases, checked
from .reclaim_duty import KEYS, ORDERS
from .reclaim_report import verify as base
from .secure_checks import direction
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "rally_sources.json"
OLD = ROOT / "docs/work-notes/recovery-20261219"
PATHS = ("Ref", *names)
TREATMENTS = (*ARMS, *CONTROLS[1:], *("coord_" + k for k in RECHECK[1:]))
DIFFERENCES = (
    ("together", "solo"),
    ("together", "ordinary"),
    ("solo", "ordinary"),
    ("pair", "ordinary"),
    ("signal", "late"),
    ("signal", "ordinary"),
    ("common", "ordinary"),
    ("ordinary", "rehearsed"),
    ("ordinary", "inspect"),
    ("ordinary", "friend"),
    ("ordinary", "oneSecret"),
    ("friend", "twoSecrets"),
    ("oneSecret", "twoSecrets"),
    ("ordinary", "surprised"),
    ("ordinary", "bold"),
    ("ordinary", "independent"),
    ("ordinary", "unconfirmed"),
    ("friend", "warnPair"),
    ("ordinary", "sequential"),
    ("sequential", "wait"),
    ("sequential", "lip"),
    ("wait", "clash"),
    ("clash", "call"),
    ("ordinary", "call"),
    ("solo", "call"),
    ("pair", "call"),
    ("together", "call"),
    ("wait", "shout"),
    ("clash", "soundCall"),
    ("clash", "sightSound"),
    ("sightSound", "call"),
    ("soundCall", "call"),
    ("coord_common", "distress"),
    ("distress", "coord_rehearsed"),
    ("distress", "coord_inspect"),
    ("distress", "friend"),
    ("distress", "coord_surprised"),
    ("distress", "coord_bold"),
    ("distress", "coord_independent"),
    ("distress", "coord_oneSecret"),
    ("coord_oneSecret", "twoSecrets"),
    ("distress", "twoSecrets"),
    ("ordinary", "distress"),
    ("sequential", "distress"),
    ("call", "distress"),
    ("sightSound", "distress"),
    ("solo", "distress"),
    ("pair", "distress"),
    ("together", "distress"),
    ("distress", "quietCall"),
    ("wait", "watch"),
    ("watch", "quietCall"),
    ("quietCall", "call"),
    ("watch", "distress"),
    ("signal", "sequential"),
)
SIGNALS = (
    "delivered",
    "returned",
    "acquired",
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


def verify():
    base()
    manifest = json.loads(PINS.read_bytes())
    for f, h in manifest["files"].items():
        require(sha((ROOT / f).read_bytes()) == h, "changed dependency " + f)
    for f, k, h in manifest["objects"]:
        require(digest(read(f, k)) == h, "changed source " + f + k)
    require(len(manifest["objects"]) == len({(f, k) for f, k, h in manifest["objects"]}), "duplicate source")
    return manifest


def numbers(a, hero):
    v = dict(zip(FIELDS, a, strict=True))
    out, passed, dead = v["outside"], v["passed"], v["dead"]
    require(
        all(0 <= x < 16 for x in (out, passed, dead, v["rear"], v["exposed"]))
        and not out & dead
        and int(bool(v["portal"])) == v["portal"]
        and not (v["posted"] and v["portal"])
        and not passed & ~out
        and v["returned"] == int(passed == 15)
        and v["delivered"] == int(bool(passed))
        and v["delivered"] <= v["acquired"] <= v["present"]
        and not v["rear"] & ~out
        and not v["rear"] & v["exposed"],
        "invalid endpoint",
    )
    require(
        0
        <= v["firstLift"]
        <= v["couldAct"]
        <= v["sawDown"]
        <= int(v["arrived"] > 0)
        <= v["posted"]
        <= v["attempt"]
        and v["sawDown"] + v["sawStanding"] + v["foundDead"] == int(v["arrived"] > 0)
        and v["postSafe"] + v["postDeath"] <= int(v["rescued"] > 0)
        and not (v["rescued"] and not v["arrived"])
        and (not v["posted"] or 0 < v["leader"] != v["helper"] > 0 and v["fit"])
        and v["shared"] == int(v["consent"] > 0)
        and v["consent"] <= 2
        and v["boons"] <= 4 * v["shared"]
        and (not v["hollow"] or v["inspect"] and not v["known"])
        and (not v["known"] or not v["posted"]),
        "missing witness or payment",
    )
    r = {
        k: v[k]
        for k in FIELDS
        if k
        not in (
            "outside",
            "arrived",
            "dead",
            "passed",
            "leader",
            "helper",
            "action",
            "eta",
            "exposed",
            "rear",
        )
    }
    r.update(
        outside=out.bit_count(),
        passed=passed.bit_count(),
        dead=dead.bit_count(),
        selfSafe=out >> hero & 1,
        selfDead=dead >> hero & 1,
        unresolved=4 - out.bit_count() - dead.bit_count(),
        checked=int(v["arrived"] > 0),
        firstTurn=int(v["arrived"] == 1),
        everHelped=int(v["rescued"] > 0),
        activated=v["posted"] * v["acquired"],
        otherSafe=out.bit_count() - (out >> hero & 1),
        otherDead=dead.bit_count() - (dead >> hero & 1),
        accepted=int(v["leader"] == hero + 1 and v["posted"]),
        assignedHere=int(v["helper"] == hero + 1 and v["posted"]),
        missedWindow=int(bool(v["sawDown"]) and not v["couldAct"]),
        helpedAgain=int(v["rescued"] > 1),
        teamSafe=int(out == 15),
        laterAid=int(v["rescued"] > 0 and not v["firstLift"]),
    )
    for i, k in enumerate(TAGS):
        r["chose_" + k] = int(v["present"] and v["action"] == i)
    return r


def witness(raw, leader, helper, log):
    v = dict(zip(FIELDS, raw, strict=True))
    require(leader == v["leader"] and helper == v["helper"] and v["posted"] == 1, "different roles")
    seen = [event for event in log if event[1] == "saw"]
    downs = [event for event in log if event[1] == "down"]
    lifts = [event for event in log if event[1] not in ("down", "saw")]
    require(
        len(seen) == int(bool(v["arrived"]))
        and (not seen or seen[0][0] == v["arrived"])
        and len(downs) == v["down"]
        and len(lifts) == v["rescued"]
        and all(0 <= turn <= 9 and hp > 0 and turn >= v["arrived"] for turn, label, hp in lifts),
        "unconfirmed action",
    )
    return v


def presence(study, chosen, s, m, k, hero, arms, tables, tally, helper_trials):
    v = {
        key: dict(zip(FIELDS, x, strict=True))
        for key, x in arms.items()
        if key in ("ordinary", "solo", "pair", "together", *CONTROLS[1:])
    }
    first = v["ordinary"]
    lead, helper = first["leader"] - 1, first["helper"] - 1
    require(0 <= lead != helper >= 0 and first["posted"], "no standby")
    for tag, u in v.items():
        require(u["leader"] - 1 == lead and u["helper"] - 1 == helper, "different job")
        x = tally[k, m, chosen, tag]
        x.update(
            n=1,
            delivered=u["delivered"],
            returned=u["returned"],
            acquired=u["acquired"],
            outside=u["outside"].bit_count(),
            dead=u["dead"].bit_count(),
            passed=u["passed"].bit_count(),
            volunteered=int(lead == hero),
            stoodBy=int(helper == hero),
            heroSafe=(u["outside"] >> hero) & 1,
            raised=int(u["rescued"] > 0),
            activated=int(u["posted"] and u["acquired"]),
            leadOutside=(u["outside"] >> lead) & 1,
            buddyOutside=(u["outside"] >> helper) & 1,
            leadDeath=(u["dead"] >> lead) & 1,
            buddyDeath=(u["dead"] >> helper) & 1,
            another=int(bool(u["dead"] & ~(1 << lead | 1 << helper))),
            priorLost=int(first["delivered"] and not u["delivered"]),
            priorGain=int(not first["delivered"] and u["delivered"]),
            leadSaved=int(bool(first["dead"] & ~u["dead"] & (1 << lead))),
            leadLoss=int(bool(u["dead"] & ~first["dead"] & (1 << lead))),
            partnerSaved=int(bool(first["dead"] & ~u["dead"] & (1 << helper))),
            partnerLoss=int(bool(u["dead"] & ~first["dead"] & (1 << helper))),
            activeTeam=int(not u["noSplit"]),
        )
    for tag, events in helper_trials:
        x = v[tag]
        if events or x["rescued"]:
            tables["events"].append(
                {
                    "sample": study,
                    "seed": s,
                    "path": k,
                    "mode": m,
                    "preparation": chosen,
                    "policy": tag,
                    "hero": hero,
                    "lead": lead,
                    "helper": helper,
                    "shaken": x["slipped"],
                    "guardBeforeAid": x["earlyEnemy"],
                    "helperBeforeLead": x["beforeMove"],
                    "saw": x["arrived"],
                    "healCount": x["rescued"],
                    "acted": x["actedAfter"],
                    "leadSafe": x["leadSafe"],
                    "helperSafe": x["buddySafe"],
                    "helperDead": x["buddyLost"],
                    "leadDead": x["leadLost"],
                    "delivered": x["delivered"],
                    "trace": json.dumps(events, separators=(",", ":")),
                }
            )


def check_prior(actual, old):
    for tag in ("together", "solo"):
        for i, t in enumerate(KEYS):
            if actual[tag][i] != old[ORDERS.index(tag)][i]:
                require(False, "reconcile " + tag + " " + t)


def combine(arms, extra, hero):
    source = {k: a for k, a in zip(ARMS, arms, strict=True)}
    actions = []
    info = {}
    expected = {tag for tag in RECHECK if source[tag][FIELDS.index("posted")]}
    require(expected == {t for t, series in extra} and len(expected) == len(extra), "missing branch")
    for tag in RECHECK[1:]:
        source["coord_" + tag] = source[tag]
    for tag in CONTROLS[1:]:
        source[tag] = source["ordinary"]
    for tag, series in extra:
        if tag == "ordinary":
            for name, (result, obs, log) in zip(CONTROLS, series, strict=True):
                require(
                    result[FIELDS.index("posted")] == 1 and result[-3:] == source["ordinary"][-3:],
                    "helper changed after distress",
                )
                if name == "reserved":
                    require(source["ordinary"] == result, "different clock")
                    name = "ordinary"
                else:
                    source[name] = result
                info[name] = dict(zip(OBS, obs, strict=True))
                if name in ("ordinary", "call", "distress"):
                    witness(result, result[-3], result[-2], log)
                    actions.append((name, log))
        else:
            ((result, obs, log),) = series
            require(
                result[-3:] == source[tag][-3:] and result[FIELDS.index("posted")] == 1, "replaced helper"
            )
            source["coord_" + tag] = result
    require(source["together"] == source["cautious"] and set(source) == set(TREATMENTS), "invalid controls")
    cache = {}
    for k in TREATMENTS:
        values = source[k]
        item = tuple(values)
        if item not in cache:
            cache[item] = numbers(values, hero)
    return source, {k: cache[tuple(source[k])] for k in TREATMENTS}, actions, info


def result_vector(row, hero):
    x = dict(zip(KEYS, row[: len(KEYS)], strict=True))
    require(
        0 <= x["returned"] <= x["delivered"] <= x["acquired"] <= 1
        and x["returned"] == int(x["passed"] == 15)
        and x["delivered"] == int(x["passed"] > 0)
        and not x["passed"] & ~x["outside"]
        and not x["dead"] & x["outside"]
        and not x["rear"] & x["exposed"],
        "invalid change of personnel",
    )
    x.update(selfSafe=x["outside"] >> hero & 1, selfDead=x["dead"] >> hero & 1)
    for k in ("passed", "outside", "dead"):
        x[k] = x[k].bit_count()
    x.update(otherSafe=x["outside"] - x["selfSafe"], otherDead=x["dead"] - x["selfDead"])
    return x


def health_check(condition, source, hero, delta, details, ident):
    from .rally_condition import choice

    receipt, variant = condition
    lead, helper, h, m, v, n, independent, own, total, strong, selection = receipt
    original = source["quietCall"]
    require(
        original[-3] == 1 + lead
        and original[-2] == 1 + helper
        and min(h, v) > 0
        and h * 2 > m
        and choice(v * 2 > n, independent, total, strong) == selection,
        "unobserved condition",
    )
    require((selection == "fitGroup") == bool(variant), "missing fallback")
    adjusted = variant if variant else source[selection]
    before = result_vector(original, hero)
    after = result_vector(adjusted, hero)
    for field in SIGNALS:
        delta[field] += after[field] - before[field]
    for arm, row in (
        ("quietCall", original),
        ("check", adjusted),
        ("solo", source["solo"]),
        ("together", source["together"]),
    ):
        r = details[(*ident, selection, arm)]
        r.update(
            n=1,
            hurt=int(v * 2 <= n),
            ownExit=int(own),
            selfExit=int(independent),
            heroLead=int(hero == lead),
            heroHelp=int(hero == helper),
            delivered=row[0],
            returned=row[1],
            outside=row[3].bit_count(),
            dead=row[4].bit_count(),
            leadDead=row[4] >> lead & 1,
            helperDead=row[4] >> helper & 1,
            leadSafe=row[3] >> lead & 1,
            helperSafe=row[3] >> helper & 1,
            stayed=int(row[10] >> helper & 1),
            cost=row[7],
            gain=int(row[0] > original[0]),
            loss=int(row[0] < original[0]),
        )


def fitness_tables(group, batches, modes, deltas, counts, totals, tables):
    for (k, m, pre, selected, tag), values in sorted(counts.items()):
        tables["condition"].append(
            {"sample": group, "path": k, "mode": m, "plan": pre, "choice": selected, "policy": tag, **values}
        )
    full = {}
    for (k, policy, m, b), r in list(totals.items()):
        if not policy.endswith("/quietCall"):
            continue
        pre = policy.split("/")[0]
        prior = Counter({f: r[f] for f in SIGNALS})
        changed = prior.copy()
        changed.update(deltas[k, m, pre, b])
        require(
            all(changed[f] >= 0 for f in SIGNALS) and changed["outside"] + changed["dead"] <= 4 * 286,
            "invalid health extension",
        )
        require(changed["returned"] <= changed["delivered"] <= changed["acquired"] <= 286, "inconsistent arm")
        full[k, pre + "/quietCall", m, b] = prior
        full[k, pre + "/health", m, b] = changed
    for j in range(0, len(batches), 2):
        direction(
            tables,
            "rally-condition-" + str(batches[j]),
            full,
            "Ref",
            [(p + "/quietCall", p + "/health") for p in SUPPLIES],
            SIGNALS,
            batches[j : j + 2],
        )
    for k, m, p in ((k, m, p) for k in PATHS for m in modes for p in SUPPLIES):
        all_counts = Counter()
        for b in batches:
            all_counts.update(full[k, p + "/health", m, b])
        tables["conditionPaths"].append(
            {"sample": group, "mode": m, "path": k, "plan": p, "n": 286 * len(batches), **all_counts}
        )
    return full


def process(group, actors, raw, controls, previous, modes, tables, health):
    delta = defaultdict(Counter)
    health_rows = defaultdict(Counter)
    totals = defaultdict(Counter)
    chosen = defaultdict(Counter)
    deltas = defaultdict(Counter)
    cues = defaultdict(Counter)
    tracking = defaultdict(Counter)
    proof = defaultdict(Counter)
    prior_diff = Counter()
    batches = sorted({v[0] // 10000 for v in actors})
    require(
        len(actors) == 286 * len(batches) and len({s for s, _, _ in actors}) == len(raw),
        "incomplete panels",
    )
    wanted = {(k, m) for k in PATHS for m in modes}
    expected = 0
    for (seed, seats, trio), (s, rows) in zip(sorted(actors), raw, strict=True):
        require(
            seed == s and len(rows) == len(wanted) and {(k, m) for k, m, x in rows} == wanted, "lost subject"
        )
        old = {(k, m): series for k, m, series in previous[s]}
        hero = seats.index(0)
        batch = seed // 10000
        for k, m, policies in rows:
            people = tuple(k.split("/")[0] if not t else trio[t - 1] for t in seats)
            for j, (pre, (arms, _)) in enumerate(zip(SUPPLIES, policies, strict=True)):
                follow = controls.pop((seed, k, m, pre), [])
                expected += int(bool(follow))
                source, v, actions, info = combine(arms, follow, hero)
                check_prior(source, old[k, m][j])
                if source["solo"][: len(KEYS)] != old[k, m][j][ORDERS.index("solo")]:
                    prior_diff["solo"] += 1
                if info:
                    presence(group, pre, s, m, k, hero, source, tables, chosen, actions)
                    health_check(
                        health.pop((seed, k, m, pre)),
                        source,
                        hero,
                        delta[k, m, pre, batch],
                        health_rows,
                        (k, m, pre),
                    )
                    for left, right in (
                        ("clash", "sightSound"),
                        ("sightSound", "call"),
                        ("clash", "soundCall"),
                        ("wait", "shout"),
                        ("ordinary", "sequential"),
                        ("sequential", "call"),
                        ("solo", "call"),
                        ("pair", "call"),
                        ("call", "distress"),
                        ("sightSound", "distress"),
                        ("watch", "quietCall"),
                        ("quietCall", "distress"),
                        ("solo", "distress"),
                        ("pair", "distress"),
                        ("together", "distress"),
                    ):
                        u, w = source[left], source[right]
                        z = proof[k, m, pre, left, right]
                        z.update(
                            n=1,
                            newAlarm=int(
                                right in info
                                and left in info
                                and info[right]["extraCue"] > info[left]["extraCue"]
                            ),
                            rosterChanged=int(u[: len(KEYS)] != w[: len(KEYS)]),
                            gain=int(w[0] > u[0]),
                            loss=int(w[0] < u[0]),
                            changedOutcome=int(u[:6] != w[:6]),
                            spentMore=int(w[7] > u[7]),
                            spentLess=int(w[7] < u[7]),
                            firstLook=int(v[right]["checked"] > v[left]["checked"]),
                            noLook=int(v[right]["checked"] < v[left]["checked"]),
                            crossed=v[right]["passedAlly"],
                            alternate=v[right]["steppedAside"],
                            safeGain=(w[3] & ~u[3]).bit_count(),
                            safeLoss=(u[3] & ~w[3]).bit_count(),
                            newDead=(w[4] & ~u[4]).bit_count(),
                            saved=(u[4] & ~w[4]).bit_count(),
                        )
                    for name, flags in info.items():
                        a = cues[k, m, pre, name]
                        a.update(flags)
                        a.update(
                            n=1,
                            acquired=v[name]["acquired"],
                            checked=v[name]["checked"],
                            relieved=v[name]["everHelped"],
                            paid=v[name]["paidAid"],
                            leadLost=v[name]["leadLost"],
                            buddyLost=v[name]["buddyLost"],
                            delivered=v[name]["delivered"],
                        )
                for name, values in v.items():
                    totals[k, pre + "/" + name, m, batch].update(values)
                for name in ("ordinary", "call", "distress", "quietCall", "coord_common", "coord_rehearsed"):
                    if v[name]["posted"] and v[name]["acquired"]:
                        seat = source[name][-2] - 1
                        turn = "before" if v[name]["beforeMove"] else "after"
                        danger = "earlier" if v[name]["earlyEnemy"] else "later"
                        sch = "prone" if v[name]["slipped"] else "standing"
                        for detail, actor in (
                            ("turn", turn + "/" + danger + "/" + sch),
                            ("partner", people[seat]),
                        ):
                            z = tracking[m, pre, name, detail, actor]
                            z.update(n=1)
                            z.update(v[name])
                for first, last in DIFFERENCES:
                    a, b = v[first], v[last]
                    r = deltas[k, m, pre, first, last]
                    r["gain"] += int(a["delivered"] < b["delivered"])
                    r["loss"] += int(a["delivered"] > b["delivered"])
                    r["moreSafe"] += int(a["outside"] < b["outside"])
                    r["lessSafe"] += int(a["outside"] > b["outside"])
                    r["moreDeaths"] += int(a["dead"] < b["dead"])
                    r["lessDeaths"] += int(a["dead"] > b["dead"])
                    r["changedDuty"] += int(source[first][-4] != source[last][-4])
                    r["changedHelper"] += int(source[first][-2] != source[last][-2])
                    r["netLives"] += b["outside"] - a["outside"]
    for (path, mode, pre, left, right), v in sorted(proof.items()):
        tables["cuePairs"].append(
            {"sample": group, "mode": mode, "path": path, "plan": pre, "base": left, "policy": right, **v}
        )
    for (path, mode, pre, policy), x in sorted(chosen.items()):
        tables["posted"].append(
            {"sample": group, "path": path, "mode": mode, "plan": pre, "policy": policy, **x}
        )
    for (path, mode, pre, policy), x in sorted(cues.items()):
        tables["signals"].append(
            {"sample": group, "path": path, "mode": mode, "plan": pre, "policy": policy, **x}
        )
    for (mode, pre, policy, detail, condition), v in sorted(tracking.items()):
        tables["windows"].append(
            {
                "sample": group,
                "mode": mode,
                "plan": pre,
                "policy": policy,
                "type": detail,
                "case": condition,
                **v,
            }
        )
    for (path, mode, pre, a, b), v in sorted(deltas.items()):
        ref = deltas["Ref", mode, pre, a, b]
        tables["changes"].append(
            {
                "sample": group,
                "mode": mode,
                "path": path,
                "plan": pre,
                "base": a,
                "policy": b,
                "n": len(raw),
                **v,
                "refGain": ref["gain"],
                "refLoss": ref["loss"],
                "change": v["gain"] - v["loss"] - ref["gain"] + ref["loss"],
            }
        )
    comparisons = [(p + "/" + a, p + "/" + b) for p in SUPPLIES for a, b in DIFFERENCES]
    # Partition by preparation for the audit instead of comparing across
    # cohorts with different equipment and rest assumptions.
    for j in range(0, len(batches), 2):
        direction(tables, "rally-" + str(batches[j]), totals, "Ref", comparisons, SIGNALS, batches[j : j + 2])
    for (path, name, mode, b), counts in sorted(totals.items()):
        pre, tag = name.split("/")
        tables["panels"].append(
            {
                "sample": group,
                "mode": mode,
                "path": path,
                "plan": pre,
                "policy": tag,
                "batch": b,
                "n": 286,
                **counts,
            }
        )
    fitness_tables(group, batches, modes, delta, health_rows, totals, tables)
    return totals, batches, dict(prior_diff), expected


def complete(totals, batches, group, modes, plans, tables):
    n = 286 * len(batches)
    for mode in modes:
        for pre in SUPPLIES:
            for tag in TREATMENTS:
                jobs = {}
                for k in PATHS:
                    result = Counter()
                    for b in batches:
                        r = totals[k, pre + "/" + tag, mode, b]
                        require(r and 0 <= r["present"] <= 286, "partial panel")
                        result.update(r)
                    jobs[k] = result
                    tables["paths"].append(
                        {
                            "sample": group,
                            "mode": mode,
                            "path": k,
                            "plan": pre,
                            "policy": tag,
                            "n": n,
                            **result,
                        }
                    )
                for signal in SIGNALS:
                    ref = jobs["Ref"][signal]
                    scale = F(1 if signal == "totalSlots" else 100, n * DIV.get(signal, 1))
                    for identity, schedule in plans.items():
                        parts = {k: (jobs[k][signal] - ref) * scale for k in schedule.paths}
                        r = schedule.describe(parts)
                        tables["net"].append(
                            {
                                "sample": group,
                                "mode": mode,
                                "plan": pre,
                                "policy": tag,
                                "identity": identity,
                                "metric": signal,
                                "n": n,
                                "ref": float(ref * scale),
                                "mean": float(r.point + ref * scale),
                                "net": float(r.point),
                                "low": float(r.low),
                                "high": float(r.high),
                                "numerator": r.point.numerator,
                                "denominator": r.point.denominator,
                            }
                        )


def load(path, expected):
    data = json.loads((path / "sums.json").read_bytes())
    require(digest(data) == expected, "wrong run " + path.name)
    return data


def generate(jobs, prior, folder, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "new external path")
    manifest = verify()
    tables = defaultdict(list)
    with (OLD / "history.csv").open(encoding="utf-8-sig") as fp:
        tables["history"].extend(csv.DictReader(fp))
    plans = schedules(jobs / "books", tables)
    ledger = json.loads((folder / "profiles.json").read_bytes())
    require(digest(ledger) == manifest["profiles"], "different tier cases")
    summary(ledger, tables)
    old = dict(load(prior / "duty", manifest["prior"]))
    maps, decision = checked()
    modes = tuple(sorted(maps))
    runs = manifest["runs"]
    pilot = dict(load(folder / "pilot", runs["pilot"]))
    require(set(pilot) == {s for s, _, _ in basecases("pilot")}, "pilot cohort")
    response = load(folder / "response", runs["response"])
    health = {}
    for seed, k, m, records in load(folder / "fitness", runs["fitness"]):
        for pre, receipt, alternative in records:
            require((seed, k, m, pre) not in health, "duplicate health check")
            health[seed, k, m, pre] = (receipt, alternative)
    selected = {}
    for s, k, m, rows in response:
        for pre, interventions in rows:
            require((s, k, m, pre) not in selected, "repeated policy")
            selected[s, k, m, pre] = interventions
    require(health.keys() == selected.keys(), "different fitness panel")
    size = len(selected)
    print("same-person replays", len(response), size, flush=True)
    audit = {}
    require(len(old) == sum(len(basecases(g)) for g in ("six", "four")), "earlier openings")
    for group in ("six", "four"):
        cases = basecases(group)
        raw = load(folder / group, runs[group])
        if group == "six":
            require(all(pilot[seed] == rows for seed, rows in raw if seed in pilot), "parallel drift")
        totals, batches, diffs, count = process(group, cases, raw, selected, old, modes, tables, health)
        audit[group] = {"count": len(raw), "priorDifferences": diffs, "responses": count}
        print(group, audit[group], flush=True)
        complete(totals, batches, group, modes, plans, tables)
        del raw
    require(not selected and not health, "outside cohort")
    added = [r for r in tables["history"] if r["scope"].startswith("secure-rally-")]
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in added) == len(tables["opposite"]),
        "unexplained reversal",
    )
    out.mkdir()
    receipts = []
    for name, rows in sorted(tables.items()):
        require(rows and all(v.keys() == rows[0].keys() for v in rows), "partial table " + name)
        receipts.append(
            save(out, name, rows, compress=name not in ("weights", "levels", "tiers", "limits", "history"))
        )
    signed = {
        "schema": 1,
        "formal": False,
        "weightsChanged": False,
        "candidate": "distress",
        "sources": sha(PINS.read_bytes()),
        "series": audit,
        "maps": decision,
        "paired": len(response),
        "effective": size,
        "pilot": len(pilot),
        "paths": PATHS,
        "arm": TREATMENTS,
        "preparations": SUPPLIES,
        "comparisons": DIFFERENCES,
        "profiles": sum(len(cards) for group in ledger.values() for cards in group.values()),
        "reversalChecks": sum(r["n"] for r in added),
        "opposite": len(tables["opposite"]),
        "both": sum(x["both"] for x in tables["opposite"]),
        "files": receipts,
        "code": {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("rally_*.py"))},
    }
    (out / "audit.json").write_text(json.dumps(signed, indent=2, sort_keys=True) + "\n")
    print(signed["reversalChecks"], signed["opposite"], signed["both"], len(receipts))


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
