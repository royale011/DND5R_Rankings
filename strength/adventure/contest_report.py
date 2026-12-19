"""Reconstruct contact, action receipts, postbattle care and two independent score intervals."""

import argparse
import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from . import contest_audit as audit
from . import contest_edition as edition
from . import contest_recovery as after
from . import contest_reference as substitute
from . import contest_scores as scoring
from . import contest_trials as trials
from . import grid_policy
from . import reach_report as earlier
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .recovery_run import read
from .stone_days import lines
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/contest-20261214"
FILES = (
    *edition.PROGRAMS,
    "contest_sources.json",
    "contest_scores.py",
    "contest_trials.py",
    "contest_recovery.py",
    "contest_reference.py",
    "contest_edition.py",
    "contest_audit.py",
    "contest_report.py",
)
MODES = grid_policy.MODES
REF = trials.REF


def collect(series):
    # Content reuse only. Each ledger entry is plain JSON with its actual
    # dice, positions, action, holder or resource values. No lossy rounding.
    fields = {}

    def ident(x):
        return fields.setdefault(encode(x), len(fields))

    paths = []
    for g in sorted(series):
        for index, row in enumerate(series[g]):
            b = row["battle"]
            c = b["combat"]
            runs = (
                None
                if c is None
                else [
                    ident({k: v for k, v in c.items() if k != "tape"}),
                    [ident(v) for v in c["tape"]],
                ]
            )
            links = [
                ident(
                    {
                        k: v
                        for k, v in row.items()
                        if k
                        not in ("battle", "port", "checks", "reach", "slots", "paid")
                    }
                ),
                ident({k: v for k, v in b.items() if k != "combat"}),
                runs,
                *[ident(row[k]) for k in ("port", "checks", "reach", "slots", "paid")],
            ]
            paths.append([g, index, *links])
    return {
        "episodes.jsonl": lines(paths),
        "ledger.jsonl": b"".join(v + b"\n" for v in fields),
    }


def restore(folder):
    entries = read(folder / "ledger.jsonl")

    def lookup(i):
        require(type(i) is int and 0 <= i < len(entries), "invalid ledger key")
        # Reuse bytes on disk, never a mutable object across trials.
        return deepcopy(entries[i])

    rows = defaultdict(list)
    for g, n, core, base, runs, port, checks, reach, slots, paid in read(
        folder / "episodes.jsonl"
    ):
        require(len(rows[g]) == n, "missing or duplicated opening")
        body = (
            None
            if runs is None
            else dict(lookup(runs[0]), tape=list(map(lookup, runs[1])))
        )
        rows[g].append(
            dict(
                lookup(core),
                battle=dict(lookup(base), combat=body),
                port=lookup(port),
                checks=lookup(checks),
                reach=lookup(reach),
                slots=lookup(slots),
                paid=lookup(paid),
            )
        )
    return rows


def identify(q, watch):
    w = q["world"]
    x = w["situation"]
    return (
        w["subject"],
        w["partner"],
        "watch" if watch else q["label"],
        x["formation"],
        x["strategy"],
        str(x["form"]),
        q["policy"]["method"],
        x["focus"],
        x["casualties"],
        w["seed"],
    )


def admit(index, series):
    require(
        all(v["rankEligible"] is False for v in index.values())
        and index["base"]["sources"] == edition.evidence(),
        "unsupported publication",
    )
    batches = {m: {} for m in MODES}
    ancestry = {}
    ids = set()

    def group(g, parent, mode, watch, tasks):
        edition_id = g["edition"]
        batch_id = edition_id + "-" + g["plan"]
        rows = series[batch_id]
        require(
            batch_id not in ids
            and digest(g["manifest"]) == edition_id
            and digest(tasks) == g["plan"]
            and digest(rows) == g["records"]
            and g["parent"] == parent,
            "stale run",
        )
        ids.add(batch_id)
        programs = {k: (HERE / k).read_bytes() for k in edition.PROGRAMS}
        if watch:
            after.install_rule(programs)
        require(
            all(g["manifest"][k] == sha(v) for k, v in programs.items()),
            "executable changed",
        )
        require(
            g["manifest"]["contest_sources.json"]
            == sha((HERE / "contest_sources.json").read_bytes()),
            "source binding",
        )
        g0 = next(
            t
            for t in edition.parents()
            if t["edition"] == parent or t["edition"] == ancestry.get(parent)
        )
        for name in (
            "grid_geometry.mjs",
            "grid_rule.mjs",
            "horizon_map.mjs",
            "session.mjs",
            "harbor.mjs",
        ):
            require(
                g0["files"][name] == g["manifest"][name], "changed common authority"
            )
        require(g0["mode"] == mode, "inconsistent map")
        for q, row in zip(tasks, rows, strict=True):
            key = identify(q, watch)
            require(
                key not in batches[mode]
                and (row["mode"], row["label"], row["seed"], row["rankEligible"])
                == (mode, q["label"], q["world"]["seed"], False),
                "different opening",
            )
            audit.check_start(row, q)
            audit.check_payment(row)
            audit.check_items(row)
            batches[mode][key] = (q, row)

    for spec, (base, plan) in zip(
        index["base"]["groups"], trials.batches(), strict=True
    ):
        require(spec["native"] == base["native"], "wrong actor pack")
        ancestry[spec["edition"]] = base["edition"]
        group(spec, base["edition"], base["mode"], False, plan)
    for spec, mode in zip(index["late"]["groups"], MODES, strict=True):
        parent = next(
            e
            for e in index["base"]["groups"]
            if e["parent"] == edition.get(trials.WIZARD, mode)["edition"]
        )
        require(spec["mode"] == mode, "wrong continuation")
        group(spec, parent["edition"], mode, True, after.plan())
    for spec, (mode, watch) in zip(
        index["substitute"]["groups"],
        [(m, w) for m in MODES for w in (False, True)],
        strict=True,
    ):
        require((spec["mode"], spec["watch"]) == (mode, watch), "wrong peer")
        group(
            spec, edition.get(REF, mode)["edition"], mode, watch, substitute.plan(watch)
        )
    require(ids == set(series), "orphan results")

    def inspect(mode, key, case):
        _, row = case
        audit.check_trip(row, mode)
        audit.check_fight(row, mode)

    return batches, grid_policy.choose(batches, inspect)


def outcome(r):
    b = r["battle"]
    if b["combat"] and b["combat"]["victory"]:
        if b["replacement"]:
            return "victory-survivors"
        if r["vane"]:
            return "victory-assisted" if b["aid"] else "victory-delivered"
        return "victory-pending"
    if b["status"] == "lost":
        return "dead"
    if r["vane"] is True:
        return "delivered"
    if r["vane"] is False:
        return "withdrawn" if r["travel"] else "no-access"
    if b["combat"]:
        return {
            "last participant down, no confirmed extraction": "down",
            "round limit": "limit",
            "nobody standing, remaining occupants stable or dead": "stable",
        }.get(b["ending"]["reason"], "pending")
    return "earlier" if not r["travel"] else "first-contact"


def guard_prefix(rows, key, q, r):
    b = r["battle"]
    c = b["combat"]
    if key[2] == "watch":
        old = rows[(*key[:2], "replication", *key[3:])][-1]
        original = old["battle"]["combat"]
        if not c:
            require(not original and old["port"] == r["port"], "invented continuation")
            return
        prefix = original["tape"]
        require(
            c["tape"][: len(prefix)] == prefix
            and c["initial"] == original["initial"]
            and c["order"] == original["order"],
            "different pre-collapse fight",
        )
        if old["vane"] is not None:
            require(r == old, "advanced a completed day")
    if key[2] == "salvage":
        old = rows[(*key[:2], "exploration", *key[3:8], "together", key[9])][-1]
        require(
            r["battle"]["combat"] == old["battle"]["combat"]
            and r["battle"]["aid"] == old["battle"]["aid"],
            "different fight or death history",
        )
    if key[2] == "opponent":
        old = rows[(*key[:2], "replication", *key[3:7], "nearest", *key[8:])][-1]
        require(r["opening"] == old["opening"], "party foresaw enemy choice")


def previous(batches, unavailable):
    """All earlier exposed, preselected lower-room approaches in common."""
    source = json.loads((earlier.PUBLIC / "inputs.json").read_bytes())
    old = earlier.storage.restore(earlier.PUBLIC, {})
    compared = 0
    for g, (name, place, selected, mode, plan) in zip(
        source["groups"], earlier.trials.batches(), strict=True
    ):
        if not selected or place != "original" or mode in unavailable:
            continue
        rows = old[g["edition"]]
        require(digest(rows) == g["records"], "changed previous experiment")
        for q, r in zip(plan, rows, strict=True):
            if (
                q["label"] != "paired"
                or q["policy"]["method"] != "consider"
                or q["world"].get("b13Cover") != "three-quarters"
            ):
                continue
            key = (
                name,
                q["world"]["partner"],
                "matched",
                "pair",
                "observe",
                "True",
                "consider",
                "nearest",
                "together",
                r["seed"],
            )
            _, trial = batches[mode][key]
            require(
                trial["vane"] == r["vane"]
                and trial["port"] == r["port"]
                and trial["checks"] == r["team"]["rolls"]
                and trial["opening"]
                == (r["reach"]["throughCast"] or r["reach"]["before"]),
                "replaced a retreat",
            )
            compared += 1
    require(compared == 54 * (len(MODES) - len(unavailable)), "missing prior controls")
    return compared


def check_down(rows, key, current):
    original = rows[(*key[:2], "replication", *key[3:])][-1]
    if outcome(original) != "down":
        return None
    old = original["battle"]["combat"]
    new = current["battle"]["combat"]
    tail = new["tape"][len(old["tape"]) :]
    revived = [
        (entry[0], entry[3])
        for entry in tail
        if entry[2] == "death" and entry[4] == 20 and entry[5] == 1
    ]
    return [old["round"], new["round"], len(revived), outcome(current), current["vane"]]


def render(index, runs):
    batches, decision = admit(index, runs)
    repeated = previous(batches, decision["quarantined"])
    down = [
        [
            "rule",
            "subject",
            "partner",
            "policy",
            "seed",
            "atRound",
            "throughRound",
            "revivals",
            "status",
            "restored",
        ]
    ]
    labels = [
        "subject",
        "partner",
        "cohort",
        "formation",
        "policy",
        "shape",
        "method",
        "enemy",
        "casualties",
    ]
    names = ["day", "pirates", "dayNet", "piratesNet"]
    statistics = [name + part for name in names for part in ("", "Low", "High")]
    days = [
        [
            "rule",
            *labels,
            "seed",
            "outcome",
            "entered",
            "rounds",
            "leaderDead",
            "cleared",
            "rescued",
            "restored",
            "deadPCs",
            "leftWithBoth",
            "installedAt",
            *statistics,
        ]
    ]
    wins = [
        [
            "rule",
            *labels,
            "seed",
            "rounds",
            "defeated",
            "medicine",
            "healing",
            "hours",
            "survivingCourier",
            "departure",
            "mount",
            "pirates",
        ]
    ]
    grouped = defaultdict(list)
    histories = defaultdict(set)
    counts = Counter()
    for mode, rows in batches.items():
        if mode in decision["quarantined"]:
            continue
        for key, (q, r) in sorted(rows.items()):
            guard_prefix(rows, key, q, r)
            if key[0] == REF:
                continue
            other = (REF, *key[1:])
            opponent, peer = rows[other]
            require(
                dict(q["world"], subject=REF) == opponent["world"]
                and q["policy"] == opponent["policy"],
                "different substitute context",
            )
            require(
                [x[1:] for x in r["checks"]] == [x[1:] for x in peer["checks"]],
                "mismatched guide checks",
            )
            if key[2] in ("matched", "replication") and key[4] in (
                "observe",
                "escape",
                "recover",
                "clear",
            ):
                fixed = (*key[:4], *key[5:])
                histories[mode, fixed].add(r["opening"])
            b = r["battle"]
            c = b["combat"]
            if key[2] == "watch":
                summary = check_down(rows, key, r)
                if summary:
                    down.append([mode, *key[:2], key[4], key[-1], *summary])
            primary = scoring.measure(r)
            delta = scoring.compare(primary, scoring.measure(peer))
            values = [
                primary["day"],
                primary["pirates"],
                delta["day"],
                delta["pirates"],
            ]
            n = outcome(r)
            counts[mode, n] += 1
            depart = (
                max((t["departure"] for t in r["port"]["items"]), default=None)
                if r["vane"] is True
                else None
            )
            home = (
                max(t["mounted"] for t in r["port"]["items"])
                if r["vane"] is True
                else None
            )
            deaths = sum(t[3] for t in r["slots"])
            days.append(
                [
                    mode,
                    *key,
                    n,
                    len(b["arrival"]) * 2,
                    c["round"] if c else None,
                    bool(c and c["slain"]),
                    bool(c and c["victory"]),
                    len(r["victims"]),
                    r["vane"],
                    deaths,
                    depart,
                    home,
                    *[s[k] for s in values for k in ("score", "low", "high")],
                ]
            )
            grouped[mode, *key[:-1]].append((r, values))
            if c and c["slain"]:
                treatment = Counter(t[1] for t in b["aid"])
                wins.append(
                    [
                        mode,
                        *key,
                        c["round"],
                        len(c["defeated"]),
                        treatment["medicine"],
                        treatment["heal"],
                        max((x[3] for x in b["aid"] if x[1] == "stable"), default=None),
                        b["replacement"],
                        depart,
                        home,
                        primary["pirates"]["score"],
                    ]
                )
    require(
        all(len(h) == 1 for h in histories.values()),
        "an undisclosed choice changed the approach",
    )
    aggregate = [
        [
            "rule",
            *labels,
            "days",
            "fights",
            "leaderDead",
            "cleared",
            "restored",
            "pending",
            "deadPCs",
            *statistics,
        ]
    ]
    for key, values in sorted(grouped.items()):
        rows = [r for r, _ in values]
        fights = [r["battle"]["combat"] for r in rows if r["battle"]["combat"]]
        stats = [
            scoring.average(list(t)) for t in zip(*(v for _, v in values), strict=True)
        ]
        aggregate.append(
            [
                *key,
                len(rows),
                len(fights),
                sum(c["slain"] for c in fights),
                sum(c["victory"] for c in fights),
                sum(r["vane"] is True for r in rows),
                sum(r["vane"] is None for r in rows),
                sum(p[3] for r in rows for p in r["slots"]),
                *[item for triple in stats for item in triple],
            ]
        )
    summary = {
        "rankEligible": False,
        "inputs": digest(index),
        "previous": repeated,
        "programs": {k: sha((HERE / k).read_bytes()) for k in FILES},
        "rules": decision,
        "runs": sum(len(v) for v in runs.values()),
        "paired": len(days) - 1,
        "outcomes": {
            m: {k: n for (a, k), n in counts.items() if a == m} for m in MODES
        },
    }
    return {
        **collect(runs),
        "inputs.json": encode(index),
        "summary.json": (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode(),
        "cases.csv": table(days),
        "cohorts.csv": table(aggregate),
        "victories.csv": table(wins),
        "recovery.csv": table(down),
    }


def verify(folder=PUBLIC):
    index = json.loads((folder / "inputs.json").read_bytes())
    result = render(index, restore(folder))
    require(
        {f.name for f in folder.iterdir()} == set(result)
        and all((folder / k).read_bytes() == data for k, data in result.items()),
        "changed outcome",
    )
    return json.loads(result["summary.json"])


def generate(main, late, control, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "fresh external output required",
    )
    runs = {}
    inputs = {}
    for name, root, fn in (
        ("base", main, "contest"),
        ("late", late, "recovery"),
        ("substitute", control, "reference"),
    ):
        inputs[name] = json.loads((root / (fn + ".json")).read_bytes())
        for g in inputs[name]["groups"]:
            require(g["edition"] == digest(g["manifest"]), "bad episode address")
            f = root / g["edition"]
            verify_bundle(f, g["edition"])
            runs[g["edition"] + "-" + g["plan"]] = read(f.with_suffix(".jsonl"))
    outputs = render(inputs, runs)
    for k, data in outputs.items():
        write(out / k, data)
    verify(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--generate", type=Path, nargs=4, metavar=("MAIN", "RECOVERY", "CONTROL", "OUT")
    )
    args = p.parse_args()
    if args.generate:
        generate(*args.generate)
    else:
        facts = verify()
        print(facts["runs"], facts["paired"], facts["rules"])
