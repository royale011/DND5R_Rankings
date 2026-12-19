"""Test a brief gesture on the passenger's own turn. Report silent casualties separately."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import backup_audit as audit
from . import backup_consent as study
from . import backup_handoff as extra_seat
from . import backup_report as parent
from . import backup_signal_report as signal
from . import contest_report as store
from . import draw_cove_report as rolls
from . import grid_policy as grid
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = parent.PUBLIC.parent / "backup-consent-20261215"


def reading(path, plan):
    stamp, records = json.loads((path / "complete.json").read_bytes())
    require(
        stamp == digest(plan) and json.loads((path / "plan.json").read_bytes()) == plan,
        "different test",
    )
    runs = []
    series = {}
    for (m, base, native, jobs), (mode, program, pins) in zip(
        study.groups(), records, strict=True
    ):
        require(m == mode, "mixed grid")
        for uid in (native, program):
            verify_bundle(path / uid, uid)
        data = []
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            req, seal, rows = json.loads((path / f"{program}-{i}.json").read_bytes())
            require(
                req == digest(jobs[i : i + 64])
                and pin == seal == digest(rows)
                and len(rows) == 64,
                "changed rolls",
            )
            data.extend(rows)
        series[m] = data
        runs.append(
            [
                program,
                json.loads((path / program / "manifest.json").read_bytes()),
                digest(data),
            ]
        )
    return {"plan": plan, "runs": runs}, series


def read(first, second):
    x, series = reading(first, study.plan())
    y, extra = reading(second, extra_seat.label())
    return {**x, "secondary": y}, {
        **series,
        **{m + "-both": v for m, v in extra.items()},
    }


def free_seats(mode, q, row, previous):
    audit.inspect(mode, False, q, row, gesture=True, multiple=True)
    consent = row["gestures"]
    require(
        len(consent) <= 2 and len({v[0] for v in consent}) == len(consent),
        "multiple gestures by one volunteer",
    )
    if len(consent) < 2:
        require(row == previous, "changed result without another volunteer")
        return
    before = previous["battle"]["combat"]["tape"]
    after = row["battle"]["combat"]["tape"]
    first, second = [i for i, v in enumerate(after) if v[2] == "volunteer"]
    require(
        previous["gestures"] == consent[:1]
        and first < second
        and after[:second] == before[:second],
        "changed actions before second volunteer",
    )
    m = row["relief"]["mission"]
    if len(m.get("passengers", [])) == 2 and m["passengers"][1] == consent[1][0]:
        fallen = consent[0][0]
        earliest = next(i for i, v in enumerate(after) if v[2:4] == ["split", "cove"])
        require(
            any(
                v[2:4] == ["down", fallen]
                or v[2] == "left"
                and fallen in v[3]
                or v[2] == "attach"
                and v[4] == fallen
                for v in after[first:earliest]
            ),
            "first volunteer displaced without a cause",
        )


def silent(row):
    """At actual solo exits only, count an adjacent living but unresponsive
    party member. This is not permission, visibility, payload or a rescue."""
    state = {}
    gone = set()
    riders = {"warlock", "rogue"}
    pos = {}
    dead = set()
    attached = {}
    combat = row["battle"]["combat"]
    for e in combat["tape"]:
        _n, owner, event, *args = e
        if event == "round":
            for name, hp, _, lost, absent, _, p in args[1]:
                state[name] = hp
                pos[name] = p
                if lost:
                    dead.add(name)
                if absent:
                    gone.add(name)
        elif event == "left":
            gone.update(args[0])
        elif event == "rejoined":
            gone.remove(args[0])
            pos[args[0]] = args[1]
        elif event == "hit":
            target, _, amount, hp, rest, *_ = args
            state[target] = rest
            if target in riders and amount - hp >= {"warlock": 73, "rogue": 64}[target]:
                dead.add(target)
        elif event == "heal":
            state[args[0]] = args[-1]
        elif event == "injury" and args[-1]:
            dead.add(args[0])
        elif event == "death":
            state[args[0]] = args[2]
            if args[5]:
                dead.add(args[0])
        elif event == "air" and args[1] >= 6:
            dead.add(args[0])
        elif event == "attach":
            attached[args[0]] = args[1]
        elif event == "detach" and args[-1]:
            attached.pop(args[1], None)
        elif event == "down":
            attached.pop(args[0], None)
        elif event == "split" and args == ["cove", ["wizard"], False]:
            require(
                owner == "wizard" and owner not in gone and state[owner] > 0,
                "no departure",
            )
            return sorted(
                n
                for n in riders - dead - gone - set(attached.values())
                if state[n] == 0
                and audit.distance(pos[n], pos[owner], row["mode"]) <= 5
            )
    return []


def witness(mode, q, r, old):
    audit.inspect(mode, False, q, r, gesture=True)
    consent = r["gestures"]
    before = old["battle"]["combat"]["tape"]
    after = r["battle"]["combat"]["tape"]
    changed = 0
    if not consent:
        require(r == {**old, "gestures": []}, "changed path without gesture")
    else:
        require(len(consent) == 1, "repeated assent")
        who, t, _, _, hp, _ = consent[0]
        i = next(i for i, e in enumerate(after) if e[2] == "volunteer")
        require(
            before[:i] == after[:i]
            and after[i][1] == who
            and hp > 0
            and t == r["battle"]["started"]["at"] + 6 * (after[i][0] - 1),
            "changed a prior action",
        )
        changed = int(
            any(
                v[0] == after[i][0]
                and v[1] == who
                and v[2] == "action"
                and v[4] != "Healing Word"
                for v in after[i + 1 :]
            )
        )
    return changed


def render(index, data):
    require(
        index["plan"] == study.plan()
        and index["secondary"]["plan"] == extra_seat.label()
        and set(data) == set(grid.MODES) | {m + "-both" for m in grid.MODES},
        "partial experiment",
    )
    earlier = store.restore(parent.PUBLIC)
    extra = store.restore(signal.PUBLIC)
    control = {}
    batches = {m: {} for m in grid.MODES}
    native = json.loads((parent.PUBLIC / "inputs.json").read_bytes())["groups"]
    for (
        (m, base, _, jobs),
        (program, files, stamp),
        (child, childFiles, childStamp),
    ) in zip(study.groups(), index["runs"], index["secondary"]["runs"], strict=True):
        prior = native[grid.MODES.index(m)][1]
        require(
            set(files) == set(prior)
            and digest(files) == program
            and digest(data[m]) == stamp
            and {k for k, v in prior.items() if v != files[k]}
            == {"storm.mjs", "split_return.mjs", "contest_observer.mjs"},
            "different controller",
        )
        require(
            digest(childFiles) == child
            and set(childFiles) == set(files)
            and {k for k in files if files[k] != childFiles[k]} == {"split_return.mjs"}
            and digest(data[m + "-both"]) == childStamp,
            "unrelated change to second policy",
        )
        source = earlier[parent.label(m, False)] + extra[parent.label(m, False)]
        control[m] = {
            (r["label"], r["seed"]): r
            for r in source
            if r["backup"]["order"] == "standard"
        }
        for q, r, both in zip(jobs, data[m], data[m + "-both"], strict=True):
            key = q["label"], q["world"]["seed"]
            require(key not in batches[m], "duplicate intervention")
            batches[m][key] = q, r, control[m][key], both
        require(
            batches[m].keys() == control[m].keys() and len(control[m]) == 320,
            "missing comparison",
        )
    seen, errors = rolls.scan(
        {**data, **{"prior-" + m: list(c.values()) for m, c in control.items()}}, True
    )
    require(not errors, "displaced roll")
    actions = {}

    def inspect(m, k, v):
        actions[m, k] = witness(m, *v[:3])
        free_seats(m, v[0], v[3], v[1])

    decision = grid.choose(batches, inspect)
    details = []
    groups = defaultdict(Counter)
    for m, batch in batches.items():
        if m in decision["quarantined"]:
            continue
        for k, (_, v, r, both) in batch.items():
            panel, seed = k
            fields = {
                "n": 1,
                "gestures": int(bool(v["gestures"])),
                "extraMain": actions[m, k],
                "changedTravel": int(
                    v["travel"] != r["travel"]
                    or v["relief"]["mission"] != r["relief"]["mission"]
                ),
                "twoVolunteers": int(len(both["gestures"]) == 2),
                "secondOnBoard": int(
                    len(both["gestures"]) == 2
                    and both["gestures"][1][0]
                    in both["relief"]["mission"].get("passengers", [])
                ),
                "restored": int(
                    r["vane"] is True and v["vane"] is not True and both["vane"] is True
                ),
                "changedParticipants": int(v["slots"] != r["slots"]),
            }
            for prefix, row in (("action", r), ("gesture", v), ("open", both)):
                mission = row["relief"]["mission"] or {}
                fields.update(
                    {
                        prefix + name: count
                        for name, count in (
                            ("Confirmed", int(row["vane"] is True)),
                            ("Open", int(row["vane"] is None)),
                            ("Dead", sum(t[3] for t in row["slots"])),
                            ("WizardDied", int(row["slots"][0][3])),
                            ("Rides", int(len(mission.get("passengers", [])) == 2)),
                            ("Solo", int(len(mission.get("passengers", [])) == 1)),
                            ("DownNearExit", int(bool(silent(row)))),
                            (
                                "Slots",
                                sum(t[3] > 0 for t in row["paid"])
                                + len(row["battle"]["shields"]),
                            ),
                        )
                    }
                )
            details.append(
                dict(
                    grid=m,
                    block=panel,
                    seed=seed,
                    **fields,
                    near="|".join(silent(both)),
                    secondTrace=digest(both),
                    trace=digest(v),
                )
            )
            groups[m, "new-signal" if panel == "new-signal" else "earlier"].update(
                fields
            )
    files = {
        **store.collect(data),
        "inputs.json": encode(index),
        "cases.csv": csv(details),
        "comparison.csv": csv(
            [
                dict(grid=m, block=block, **counts)
                for (m, block), counts in sorted(groups.items())
            ]
        ),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "draws": seen,
            "grid": decision,
            "records": len(details),
            "checks": sha((HERE / "backup_consent_report.py").read_bytes()),
            "parents": {
                p.name: sha((p / "summary.json").read_bytes())
                for p in (parent.PUBLIC, signal.PUBLIC)
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    result = render(
        json.loads((path / "inputs.json").read_bytes()), store.restore(path)
    )
    require(
        set(result) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in result.items()),
        "changed permissions",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=3)
    a = p.parse_args()
    if a.generate:
        work, next_seat, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "use an external folder",
        )
        answer = render(*read(work, next_seat))
        for n, v in answer.items():
            write(out / n, v)
        meta = json.loads(answer["summary.json"])
    else:
        meta = verify()
    print(meta["records"], meta["grid"])
