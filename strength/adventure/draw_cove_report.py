"""Audit consecutive rolls, including opportunities whose second die was already spent elsewhere."""

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from . import contest_report as original
from . import draw_cove as study
from . import grid_policy, split_report
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/cove-draws-20261215"


def programs(base, control, continued):
    _, packet = study.address(base, control, continued)
    files = packet["manifest"]
    core = "contest_rounds.mjs"
    parts = {core: (HERE / core).read_bytes()}
    require(sha(parts[core]) == files[core], "changed attack rules")
    study.bind(parts)
    return digest({**files, **{k: sha(b) for k, b in parts.items()}})


def load(root):
    series = {}
    pins = json.loads((root / "receipts.json").read_bytes())
    for (label, base, control, extended, jobs), (name, version, token) in zip(
        study.variants(), pins, strict=True
    ):
        require(
            name == label and version == programs(base, control, extended),
            "different programme",
        )
        verify_bundle(root / version, version)
        rows = []
        for i in range(0, len(jobs), 32):
            v, signature, current = json.loads((root / f"{name}-{i}.json").read_bytes())
            require(
                v == version and signature == digest(jobs[i : i + 32]),
                "different orders",
            )
            rows.extend(current)
        require(digest(rows) == token, "changed execution receipts")
        series[name] = rows
    return series


def face(seed, tag, index):
    for i in range(32):
        raw = encode(["2D/contest-v1", seed, tag, index, 20, i])
        word = int.from_bytes(sha256(raw).digest()[:4], "big")
        if word < 2**32 - 2**32 % 20:
            return 1 + word % 20
    raise ValueError("stream exhausted")


def scan(series, paired):
    offsets = defaultdict(set)
    entries = defaultdict(set)
    attempts = Counter()
    details = []
    for name, rows in sorted(series.items()):
        for row in rows:
            mode, seed = row["mode"], row["seed"]
            attempts["episodes"] += 1
            fight = row["battle"]["combat"]
            if not fight:
                continue
            attempts["combat"] += 1
            ordinal = Counter()
            used = Counter()
            for n, owner, kind, *args in fight["tape"]:
                if kind != "attack":
                    continue
                caster, target, move, rolls, bias, _total, _ac, hit = args
                pos = (n, owner, caster, move)
                ordinal[pos] += 1
                i = ordinal[pos]
                category = caster + "/" + move + "/attack"
                if paired and i > 1:
                    category = encode(
                        ["repeat-v1", caster, move, i, target, category]
                    ).decode()
                tag = f"{n}/{owner}/{category}"
                first = used[tag] + 1
                expected = [
                    face(seed, tag, first + j) for j in range(1 + int(bias != 0))
                ]
                require(rolls == expected, "draw offset does not match")
                used[tag] += len(rolls)
                if i > 1:
                    attempts["repeated"] += 1
                    key = mode, seed, *pos, i, target
                    offsets[key].add(first)
                    entries[key].add(
                        (row["battle"]["strategy"], first, rolls[0], int(hit))
                    )
    for key, seen in sorted(offsets.items()):
        if len(seen) > 1:
            attempts["conflicts"] += 1
            details.extend([*key, *event] for event in sorted(entries[key]))
    if paired:
        require(not details, "another roll displaced a later attack")
    return dict(attempts), details


def check_geometry(mode, k, case):
    _, row = case
    original.audit.check_trip(row, mode)
    original.audit.check_fight(row, mode)


def playback(series):
    batches = {m: {} for m in grid_policy.MODES}
    require(set(series) == {v[0] for v in study.variants()}, "missing group")
    for name, base, control, extended, requests in study.variants():
        mode = base["mode"]
        for q, r in zip(requests, series[name], strict=True):
            key = original.identify(q, extended)
            require(
                key not in batches[mode]
                and r["mode"] == mode
                and r["seed"] == key[-1]
                and r["label"] == "replication"
                and r["rankEligible"] is False,
                "different scene",
            )
            original.audit.check_start(r, q)
            original.audit.check_payment(r)
            original.audit.check_items(r)
            original.guard_prefix(batches[mode], key, q, r)
            batches[mode][key] = (q, r)
    return batches, grid_policy.choose(batches, check_geometry)


def render(series):
    current, decision = playback(series)
    prior = original.restore(original.PUBLIC)
    old, old_grid = original.admit(
        json.loads((original.PUBLIC / "inputs.json").read_bytes()), prior
    )
    prior_counts, conflicts = scan(prior, False)
    split_counts, split_conflicts = scan(original.restore(split_report.PUBLIC), False)
    latest, after = scan(series, True)
    require(not after, "unresolved drift")
    summary = {
        "rankEligible": False,
        "current": latest,
        "prior": prior_counts,
        "split": split_counts,
        "decision": decision,
        "originalDecision": old_grid,
        "programs": {
            label: programs(base, c, w) for label, base, c, w, _ in study.variants()
        },
        "scripts": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "draw_strike.mjs",
                "draw_cove.py",
                "draw_cove_report.py",
                "contest_rounds.mjs",
                "contest_audit.py",
                "grid_policy.py",
            )
        },
    }
    totals = defaultdict(Counter)
    cases = [
        [
            "rule",
            "subject",
            "continuation",
            "plan",
            "seed",
            "prior",
            "now",
            "vaneBefore",
            "vaneAfter",
            "piratesBefore",
            "piratesAfter",
            "fightChanged",
        ]
    ]
    for mode, results in current.items():
        if mode in decision["quarantined"] or mode in old_grid["quarantined"]:
            continue
        for key, (_, r) in results.items():
            previous = old[mode][key][1]
            require(
                all(
                    previous[k] == r[k]
                    for k in (
                        "seed",
                        "label",
                        "mode",
                        "checks",
                        "opening",
                        "approach",
                        "roster",
                        "victims",
                        "fire",
                        "touch",
                    )
                ),
                "unrelated action changed before contact",
            )
            oldfight = previous["battle"]["combat"]
            newfight = r["battle"]["combat"]
            require(
                bool(oldfight) == bool(newfight)
                and (
                    not oldfight
                    or (oldfight["initial"], oldfight["order"])
                    == (newfight["initial"], newfight["order"])
                ),
                "different arrival",
            )

            def final(row):
                return row["vane"], original.scoring.measure(row)["pirates"]["score"]

            a, p = final(previous)
            b, v = final(r)
            group = (
                mode,
                "Ref" if key[0] == study.trial.REF else "Wizard",
                key[2],
                key[4],
            )
            cases.append(
                [
                    *group,
                    key[-1],
                    original.outcome(previous),
                    original.outcome(r),
                    a,
                    b,
                    p,
                    v,
                    int(oldfight != newfight),
                ]
            )
            totals[group].update(
                runs=1,
                battle=int(bool(newfight)),
                changed=int(oldfight != newfight),
                pairedVane=int(None not in (a, b)),
                gainVane=int(a is False and b is True),
                lostVane=int(a is True and b is False),
                vanePendingChange=int((a is None) != (b is None)),
                pairedPirates=int(None not in (p, v)),
                gainPirates=int(p == 0 and v == 100),
                lostPirates=int(p == 100 and v == 0),
                piratesPendingChange=int((p is None) != (v is None)),
            )
    keys = list(next(iter(totals.values())))
    pieces = {
        **original.collect(series),
        "episodes.csv": table(cases),
        "comparisons.csv": table(
            [
                ["mode", "subject", "continuation", "strategy", *keys],
                *[[*k, *[row[j] for j in keys]] for k, row in sorted(totals.items())],
            ]
        ),
        "drift.csv": table(
            [
                [
                    "source",
                    "mode",
                    "seed",
                    "round",
                    "turn",
                    "actor",
                    "move",
                    "attempt",
                    "target",
                    "plan",
                    "firstIndex",
                    "face",
                    "hit",
                ],
                *[["contest", *x] for x in conflicts],
                *[["split", *x] for x in split_conflicts],
            ]
        ),
    }
    summary["outputs"] = {k: sha(v) for k, v in pieces.items()}
    pieces["summary.json"] = encode(summary)
    return pieces


def verify(where=PUBLIC):
    data = render(original.restore(where))
    require(
        set(data) == {p.name for p in where.iterdir()}
        and all((where / k).read_bytes() == v for k, v in data.items()),
        "changed 2D report",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    o = p.parse_args()
    if o.generate:
        work, where = o.generate
        require(
            not where.exists() and not where.resolve().is_relative_to(ROOT),
            "fresh external report required",
        )
        data = render(load(work))
        for k, v in data.items():
            write(where / k, v)
        meta = json.loads(data["summary.json"])
    else:
        meta = verify(o.verify)
    print(meta["current"], meta["decision"])
