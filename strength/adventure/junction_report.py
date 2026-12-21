"""1A: shared orders, bounded decisions and an opportunity set of witnessed paths."""

import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy as grid
from . import junction_audit as audit
from . import junction_matched as matched
from . import junction_pit as kit
from . import junction_recheck as corrected
from . import junction_snare as snare
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

stage = audit.stage
run = stage.run
parent = stage.report
PUBLIC = ROOT / "docs/work-notes/junction-20261221"
FIXED = ("deliver", "pursue", "camp", "regroup", "unled")
PROFILES = audit.PROFILES
RISKS = audit.RISKS
OPT = tuple(a + "-" + b for a, b in product(PROFILES, RISKS))
ARMS = (*FIXED, *OPT, "news", "signs")
CONTRASTS = (
    ("news", "regular-unknown"),
    ("deliver", "regular-unknown"),
    ("pursue", "regular-unknown"),
    ("camp", "regroup"),
    ("unled", "pursue"),
    *((a + "-unknown", a + "-immediate") for a in PROFILES),
    ("cautious-unknown", "regular-unknown"),
    ("regular-unknown", "urgent-unknown"),
)
FIELDS = (
    "cargo",
    "escort",
    "cargoUnknown",
    "open",
    "both",
    "dead",
    "safe",
    "seatSafe",
    "otherSafe",
    "unknown",
    "informed",
    "guide",
    "pit",
    "h6",
    "h8",
    "parley",
    "total",
    "uncertain",
)
CONDS = ("lost", "deliver", "direct", "pursue", "regroup", "camp", "unled")
EXTRAS = (
    "fast",
    "rescued8",
    "restAtClue",
    "dayAtClue",
    "knownDirect",
    "acted",
    "unhurt",
    "drained",
    "hurt",
    "newFit",
)


def basis():
    return {
        p.name: sha(p.read_bytes())
        for p in [
            parent.PUBLIC / "proof.json",
            *(
                stage.HERE / f
                for f in (
                    "junction.mjs",
                    "junction_clock.py",
                    "junction_recheck.py",
                    "junction_runs.py",
                    "junction_observe.js.inc",
                    "junction_probe.mjs",
                    "junction_sources.json",
                    "junction_matched.py",
                    "junction_audit.py",
                    "junction_report.py",
                    "junction_pit.py",
                    "junction_pit.js.inc",
                    "junction_snare.py",
                    "junction_snare.js.inc",
                )
            ),
        ]
    }


def inventory(root, day, loops, meta):
    codes = {}
    with tempfile.TemporaryDirectory(dir=day) as tmp:
        dest = Path(tmp)
        for arm in ("probe", "regroup", "direct", "care", "snare"):
            before, after, build = (
                (root / "survivors", loops, snare.build)
                if arm == "snare"
                else (day / "direct", day / "care", kit.build)
                if arm == "care"
                else (
                    root / "return3",
                    day / arm,
                    lambda folder, base, key=arm: stage.build(folder, base, key),
                )
            )
            prev = load(before, "links")
            expected = meta["survivors" if arm == "snare" else "exit"] if arm != "care" else codes["direct"]
            require(prev == expected, "unverified party")
            links = load(after, "links")
            require(links.keys() == prev.keys(), "missing bundle")
            for k, t in links.items():
                verify_bundle(after / "programs" / t, t)
                require(build(dest, before / "programs" / prev[k]).name == t, "remake failed")
            codes[arm] = links
    return codes


def check_parent(root, meta, arm, side):
    key = arm + "-" + side
    rows = load(root / "hauls", key)
    later = load(root / "return3", key)
    for name, g in [(key, rows), ("exit-" + key, later)]:
        require(meta["runs"][name] == [len(g), digest(g)], "different parent " + name)
    a = {run.TRIAL.addr(x): x for x in rows}
    a.update((run.TRIAL.addr(x), x) for x in later)
    return a


def raw(path, name, packet, key):
    rows = load(path, name)
    packet[key] = [len(rows), digest(rows)]
    return rows


def proof_snares(root, folder, info, counts):
    rows = []
    for side in run.SIDES:
        for time in snare.previous.street.TIMES:
            key = time + "-" + side
            source = load(root / "survivors", key)
            require(info["runs"]["survivors-" + key] == [len(source), digest(source)], "different survivors")
            base = [x for x in source if len(x["haul"]["street"]["survivors"]) == 1]
            for arm in snare.ARMS:
                trial = key + "-" + arm
                group = raw(folder, trial, counts, "rope/" + trial)
                require(
                    [x["q"] for x in group] == [dict(x["q"], snare=arm) for x in base], "preselected snare"
                )
                for x, old in zip(group, base, strict=True):
                    audit.solo(x, old, side)
                    mode = x["q"]["grid"]
                    audit.audit.geometry(mode, None, x)
                    c = x["checkpoint"]
                    rows.append(
                        {
                            "side": side,
                            "scene": time,
                            "level": x["q"]["level"],
                            "grid": mode,
                            "seed": x["q"]["seed"],
                            "arm": arm,
                            "outcome": c["snare"]["outcome"],
                            "held": x["haul"]["street"]["survivors"][0],
                            "attempts": len(c.get("cuts", [])),
                            "damage": c.get("drop", {}).get("amount", 0),
                            "entered": int(c["openH6"]),
                            "delivered": int(x["delivered"]),
                            "result": x["reason"],
                            "proof": digest(x),
                        }
                    )
    return rows


def brief(x):
    return {
        **{f: int(x[f]) for f in FIELDS},
        "arm": x["arm"],
        "release": int(x["release"]) if x["release"] else None,
        "won": int(x["won"]),
        "result": x["reason"],
        "execution": x["execution"],
    }


def previous():
    table = {}
    for x in parent.prior.data(parent.PUBLIC / "entries.csv.gz"):
        if x["arm"] in (*FIXED, "news", "signs"):
            table[(x["side"], x["arm"], int(x["level"]), int(x["seed"]), x["grid"])] = brief(x)
    return table


def scene_row(x, y, side):
    t = y["haul"]["pitCare"]
    return {
        "side": side,
        "level": y["q"]["level"],
        "seed": y["q"]["seed"],
        "grid": y["q"]["grid"],
        "timing": "late" if y["q"].get("separate") else "same",
        "hp": t["hp"],
        "at": t["at"],
        "descended": t.get("below"),
        "treated": t.get("applied"),
        "kit": int("applied" in t),
        "deathSaves": "/".join(str(e[5]) for e in y["addressed"] if e[6] == "pit" and e[9] == "post-death"),
        "awake": t.get("awake"),
        "restAt": t.get("from"),
        "entered": y["checkpoint"]["entered"],
        "clericDead": int(y["remaining"][1][2]),
        "before": x["reason"],
        "result": y["reason"],
        "delivery": int(y["delivered"]),
        "proof": digest(y),
    }


def data(root, day, ropes):
    meta = parent.public()
    evidence = inventory(root, day, ropes, meta)
    old = previous()
    packet = {}
    masks = {}
    observations = {}
    interventions = []
    for side in run.SIDES:
        probes = raw(day / "probe", side, packet, "probe/" + side)
        require([x["q"] for x in probes] == stage.cases(side, "probe"), "incomplete observation")
        a, b = (check_parent(root, meta, name, side) for name in ("deliver", "pursue"))
        for o in probes:
            k = run.TRIAL.addr(o)
            decision = audit.witness(o, a[k], b[k])
            for name, entries in [("deliver", a), ("pursue", b)]:
                require(
                    digest(entries[k]) == old[side, name, *k]["execution"], "different sealed continuation"
                )
            observations[side, *k] = (o, decision)
        del a, b
        for name in ("regroup", "direct"):
            seq = raw(day / name, side, packet, name + "/" + side)
            require([x["q"] for x in seq] == stage.cases(side, name, probes), "wrong eligibility")
            if name == "regroup":
                extra = raw(day / name, "extra-" + side, packet, "matched/" + side)
                require([x["q"] for x in extra] == matched.remaining(day, side), "unpaired rest")
                seq.extend(extra)
                require(len(seq) == sum(o["won"] for o in probes), "missing rest")
            else:
                treated = raw(day / "care", side, packet, "care/" + side)
                late = raw(day / "care", "late-" + side, packet, "late/" + side)
                require(
                    [r["q"] for r in treated] == [x["q"] for x in seq if kit.affected(x)],
                    "missing medical follow-up",
                )
                require(
                    [r["q"] for r in late]
                    == [dict(r["q"], separate=True) for r in treated if not r["checkpoint"]["fall"]["after"]],
                    "unmatched late control",
                )
                by = {run.TRIAL.addr(x): x for x in treated}
                prior = {run.TRIAL.addr(x): x for x in seq}
                for y in late:
                    x = prior[run.TRIAL.addr(y)]
                    audit.after_fall(y, x, side)
                    audit.audit.geometry(y["q"]["grid"], None, y)
                    interventions.append(scene_row(x, y, side))
            batches = {m: {} for m in grid.MODES}
            for x in seq:
                k = run.TRIAL.addr(x)
                o, _ = observations[side, *k]
                require(
                    x["haul"]["pre"] == o["pre"]
                    and all(o[j] == x["checkpoint"].get(j) for j in ("location", "escort", "tracks")),
                    "future state",
                )
                if name == "regroup":
                    require(
                        x["haul"]["rested"] == o["rested"]
                        and x["haul"]["rests"][0]["before"]
                        == [
                            [m["hp"], False, m["hd"], m["slots"], False, 0, 0] for m in o["rested"]["members"]
                        ],
                        "unpaid recovery",
                    )
                    detail = audit.audit.inspect(x, side, camp=True)
                else:
                    if k in by:
                        y = by[k]
                        detail = audit.after_fall(y, x, side)
                        interventions.append(scene_row(x, y, side))
                        x = y
                    else:
                        detail = audit.audit.inspect(x, side)
                row = parent.project(x, side, name, detail)
                old[side, name, *k] = brief(row)
                batches[k[2]][k[:2]] = x
            # Unselected pressure rows are not missing observations. Verify both
            # rulers on the full roster, and never fill a missing triggered case.
            for o in probes:
                l, s, m = run.TRIAL.addr(o)
                if (l, s) not in batches[m]:
                    require(
                        not o["won"] or name == "direct" and all(z["route"] != "direct" for z in o["rules"]),
                        "missing pressure",
                    )
                    batches[m][l, s] = None
            masks[side + "-" + name] = grid.choose(batches, audit.audit.geometry)
            print(side, name, len(seq), flush=True)
            del batches, seq
    rope = proof_snares(root, ropes, meta, packet)
    return (
        observations,
        old,
        interventions,
        rope,
        {
            "basis": basis(),
            "rankEligible": False,
            "programs": evidence,
            "runs": packet,
            "executed": sum(n for n, h in packet.values()),
            "geometry": masks,
            "primary": parent.prior.primary(meta, masks),
        },
    )


def plan(name, o, rules):
    if not o["won"]:
        return "lost"
    if name in FIXED:
        return name
    if name in ("news", "signs"):
        return parent.route(name, location=o["pre"]["location"] is not None, tracks=o["pre"]["dragged"])
    return rules[tuple(name.split("-"))]


def make_rows(obs, bank):
    rows = []
    decisions = []
    for (side, level, seed, m), (o, rules) in obs.items():
        pre = o.get("pre")
        positive = bool(pre and pre["location"])

        def summarize(t):
            members = t["members"]
            return {
                "critical": sum(p["hp"] == 1 for p in members),
                "bloodied": sum(2 * p["hp"] <= p["max"] for p in members),
                "hp": sum(p["hp"] for p in members),
                "kit": sum(p["kit"] for p in members),
                "slots": sum(sum(p["slots"]) for p in members),
                "fast": int(any(p["word"] for p in members)),
            }

        before = summarize(pre) if pre else {}
        after = summarize(o["rested"]) if pre else {}
        common = {"side": side, "level": level, "grid": m, "seed": seed}
        # Damage reports never appear in the published roadside testimony.
        decisions.append(
            {
                **common,
                "known": int(positive),
                "situation": "unknown",
                "source": digest(o),
                "talked": pre["at"] if pre else "",
                "ready": o["rested"]["at"] if pre else "",
                **{
                    signal + f: data.get(f)
                    for signal, data in (("before", before), ("after", after))
                    for f in ("critical", "bloodied", "hp", "kit", "slots", "fast")
                },
                **{a: plan(a, o, rules) for a in OPT},
            }
        )
        for name in ARMS:
            k = plan(name, o, rules)
            applied = "deliver" if k == "lost" else k
            source = bank[side, applied, level, seed, m]
            if name in ("news", "signs"):
                require(
                    source["execution"] == bank[side, name, level, seed, m]["execution"],
                    "changed historical comparison",
                )
            early = source["release"] is not None and source["release"] <= 8 * 3600
            rows.append(
                {
                    **common,
                    "model": name,
                    "plan": k,
                    **{f: source[f] for f in FIELDS},
                    "execution": source["execution"],
                    "fast": before.get("fast", 0),
                    "rescued8": int(early),
                    "restAtClue": int(positive and k in ("deliver", "camp", "regroup")),
                    "dayAtClue": int(positive and k in ("direct", "pursue", "unled")),
                    "knownDirect": int(positive and k == "direct"),
                    "acted": int(k != "lost"),
                    "unhurt": int(o["won"] and not before["bloodied"]),
                    "drained": int(o["won"] and not before["fast"]),
                    "hurt": int(o["won"] and before["bloodied"] > 0),
                    "newFit": int(
                        k in ("pursue", "regroup") and before["bloodied"] > 0 and not after["bloodied"]
                    ),
                }
            )
    return rows, decisions


def sequence(arms, side, other):
    # Both orders are real trajectories. When the road is lost there
    # was no alternative to offer. Keep the road loss in all denominators.
    orders = [arms[side]["plan"], arms[other]["plan"]]
    if "lost" in orders:
        return [arms[side]["total"]] * 2
    return [arms[side]["total"], arms[side, orders[1]]["total"]]


def split(table, chosen, seeds):
    sums = Counter()
    for seed in seeds:
        slots = {side: table[chosen, side][seed] for side in run.SIDES}
        for side in run.SIDES:
            for plan_id in FIXED:
                slots[side, plan_id] = table[plan_id, side][seed]
        own, ref = slots["full"], slots["ref"]
        a, c = sequence(slots, "full", "ref")
        b, d = sequence(slots, "ref", "full")
        sums.update(
            {
                "observed": a - b,
                "fullOrder": a - d,
                "refOrder": c - b,
                "role2": (a - d) + (c - b),
                "choice2": (a - c) + (d - b),
                "unmatched": int("lost" not in (own["plan"], ref["plan"]) and own["plan"] != ref["plan"]),
                "fullEarly": int(own["plan"] == "pursue" and ref["plan"] in ("deliver", "regroup")),
                "refEarly": int(ref["plan"] == "pursue" and own["plan"] in ("deliver", "regroup")),
            }
        )
    require(2 * sums["observed"] == sums["role2"] + sums["choice2"], "incomplete decomposition")
    return dict(sums)


def frontier(group):
    # Early rescue, confirmed outcomes and survival. Never use this for
    # deciding what a party does. Open ends are separately reported.
    def dominates(a, b):
        relation = [a[k] - b[k] for k in ("cargo", "escort", "rescued8", "safe")] + [
            b[k] - a[k] for k in ("dead", "unknown", "uncertain")
        ]
        return min(relation) >= 0 and max(relation) > 0

    return {k for k, v in group.items() if not any(dominates(t, v) for t in group.values())}


def tally(rows):
    totals = []
    paired = []
    decomp = []
    moves = []
    table = {}
    for x in rows:
        z = table.setdefault((x["grid"], x["level"], x["model"], x["side"]), {})
        require(x["seed"] not in z, "duplicate seed")
        z[x["seed"]] = x
    for m, l, sub in product(grid.MODES, (1, 2), ("all", "c", "d")):
        seedlist = [
            s
            for s, v in stage.ed.ed.grid.panel.batches()
            if v == l and (sub == "all" or parent.prior.home.main.panel(s) == sub)
        ]
        n = len(seedlist)
        attr = {"grid": m, "level": l, "part": sub, "n": n}
        items = {}
        panels = {}
        for name in ARMS:
            for side in run.SIDES:
                g = table[m, l, name, side]
                require(len(g) == 256 and set(seedlist) <= g.keys(), "unpaired day")
                panels[name, side] = g
                total = {k: sum(g[i][k] for i in seedlist) for k in (*FIELDS, *EXTRAS)}
                count = Counter(g[i]["plan"] for i in seedlist)
                total.update({"took" + k: count[k] for k in CONDS})
                require(
                    sum(count[k] for k in CONDS) == n
                    and total["informed"] == total["restAtClue"] + total["dayAtClue"]
                    and total["total"] == 3 * total["cargo"] + total["escort"]
                    and total["safe"] + total["dead"] + total["unknown"] == 4 * n
                    and total["total"] + total["uncertain"] <= 4 * n,
                    "partition",
                )
                items[name, side] = {**attr, "model": name, "side": side, **total}
            a, b = [items[name, s] for s in run.SIDES]
            into = {**attr, "model": name}
            for f in ("cargo", "escort", "dead", "safe", "open", "cargoUnknown", "rescued8", "total"):
                into[f + "Net"] = a[f] - b[f]
            into.update(low=into["totalNet"] - b["uncertain"], high=into["totalNet"] + a["uncertain"])
            paired.append(into)
        for side in run.SIDES:
            each = {name: items[name, side] for name in FIXED}
            border = frontier(each)
            for name in ARMS:
                totals.append({**items[name, side], "front": int(name in border) if name in FIXED else ""})
        for name in ("regular-unknown", "cautious-unknown", "urgent-unknown", "news", "signs"):
            decomp.append({**attr, "model": name, **split(panels, name, seedlist)})
        for a, b in CONTRASTS:
            delta = []
            limits = []
            metric = {**attr, "before": a, "after": b}
            for side in run.SIDES:
                pairs = [(panels[a, side][i], panels[b, side][i]) for i in seedlist]
                change = sum(y["total"] - x["total"] for x, y in pairs)
                metric[side] = change
                metric[side + "Changes"] = sum(x["plan"] != y["plan"] for x, y in pairs)
                delta.append((change, change))
                limits.append(
                    (
                        change - sum(x["uncertain"] for x, y in pairs if x["execution"] != y["execution"]),
                        change + sum(y["uncertain"] for x, y in pairs if x["execution"] != y["execution"]),
                    )
                )
            metric.update(
                net=metric["full"] - metric["ref"], direction=classify(*delta), withOpen=classify(*limits)
            )
            moves.append(metric)
    return totals, paired, decomp, moves


def report_all(src, day, rope, clock, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (src, day, rope, clock, out)),
        "external evidence",
    )
    obs, bank, interventions, snare_rows, state = data(src, day, rope)
    interventions, stamps, rests = corrected.replace(src, day, clock, sys.modules[__name__], obs, bank, state)
    rows, dec = make_rows(obs, bank)
    totals, pairs, split_rows, moves = tally(rows)
    history = parent.prior.data(parent.PUBLIC / "history.csv")
    for key in ("direction", "withOpen"):
        t = Counter(x[key] for x in moves if x["part"] == "all" and x["grid"] == state["primary"])
        history.append({"scope": "junction-" + key, "n": sum(t.values()), **{k: t[k] for k in LABELS}})
    out.mkdir(exist_ok=True)
    state.update(
        ropeRule=digest(read("conditionsdiseases.json", "/condition/25")),
        files=[
            save(out, "runs", rows, compress=True),
            save(out, "observations", dec, compress=True),
            save(out, "teams", totals),
            save(out, "clocks", stamps),
            save(out, "matched-rest", rests, compress=True),
            save(out, "paired", pairs),
            save(out, "partition", split_rows),
            save(out, "changes", moves),
            save(out, "history", history),
            save(out, "rescue", interventions),
            save(out, "snare", snare_rows),
        ],
    )
    (out / "evidence.json").write_text(json.dumps(state, sort_keys=True, indent=2) + "\n")
    public(out)


def public(out=PUBLIC):
    meta = parent.public()
    info = json.loads((out / "evidence.json").read_bytes())
    require(
        info["rankEligible"] is False
        and info["basis"] == basis()
        and info["primary"] == parent.prior.primary(meta, {**info["geometry"], **info["siteAudit"]})
        and info["ropeRule"] == digest(read("conditionsdiseases.json", "/condition/25"))
        and stage.sources() == json.loads((stage.HERE / "junction_sources.json").read_text())
        and set(info["geometry"]) == {s + "-" + n for s in run.SIDES for n in ("direct", "regroup")}
        and info["executed"] == sum(n for n, _ in info["runs"].values()),
        "not sealed",
    )
    expected = {
        "clocks.csv": 16,
        "matched-rest.csv.gz": 1975,
        "teams.csv": 24 * len(ARMS),
        "paired.csv": 12 * len(ARMS),
        "partition.csv": 60,
        "history.csv": len(parent.prior.data(parent.PUBLIC / "history.csv")) + 2,
        "changes.csv": 12 * len(CONTRASTS),
        "rescue.csv": 27,
        "snare.csv": 48,
        "runs.csv.gz": 2048 * len(ARMS),
        "observations.csv.gz": 2048,
    }
    require(
        len(info["files"]) == len(expected) and {k: n for k, n, _ in info["files"]} == expected,
        "missing evidence",
    )
    for f, n, code in info["files"]:
        require(
            sha((out / f).read_bytes()) == code and len(parent.prior.data(out / f)) == n, "unverified data"
        )
    return info


if __name__ == "__main__":
    report_all(*(Path(t) for t in sys.argv[1:]))
