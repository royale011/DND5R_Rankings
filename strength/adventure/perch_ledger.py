"""Reconstitute the exact first part of each paid run before examining combat."""

import json

from . import perch_common as control
from . import perch_signal as signal
from . import perch_trials as main
from . import perch_watch as backup
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

PHASES = ("base", "assisted", "down", "directions")
PUBLIC = main.edge.PUBLIC.with_name("perch-20261216")
EXTRA = ("backup_order.mjs", "shore_aid.mjs", "shuttle_dock.mjs")
DELTA = (
    "contest_day.mjs",
    "contest_observer.mjs",
    "contest_rounds.mjs",
    "cove_eye.mjs",
    "harbor_check.mjs",
    "perch_day.mjs",
    "perch_shore.mjs",
    "split_rally.mjs",
    "split_return.mjs",
    "storm.mjs",
    "storm_cove.mjs",
    "storm_cove_policy.mjs",
)


def schedules(index):
    groups = list(main.schedules())
    yield PHASES[0], main.protocol(groups), [(m, None, u, j) for m, u, j in groups]
    prev = index["base"]
    groups = list(backup.batches(prev))
    yield PHASES[1], backup.protocol(groups), [(m, None, u, j) for m, u, j in groups]
    groups = list(signal.plans(prev, index["assisted"]))
    yield PHASES[2], signal.protocol(groups), [(m, None, u, j) for m, u, j in groups]
    groups = list(control.batches())
    yield PHASES[3], control.protocol(groups), [
        (m, r, u, [(k, "chart", q, b) for k, q, b in jobs])
        for m, r, u, n, jobs in groups
    ]


def restore(job, mode, piece):
    arm, strategy, _q, old = job
    m, k, t, seed, tag, after, *survey = piece
    require(
        (m, k, t, seed) == (mode, arm, strategy, old["seed"])
        and len(survey) == 2 * int(t == "chart"),
        "wrong case",
    )
    prior = backup.begin(old, tag, "standard" if t == "down" else t)
    if t == "chart":
        prior.update(next=survey[0], last=survey[1])
    return {"prior": prior, "after": after}


def read(work):
    codes = {}
    heads = {}
    series = {k: [] for k in PHASES}
    for phase, spec, groups in schedules(heads):
        folder = work / phase
        pin, headers = json.loads((folder / "complete.json").read_bytes())
        require(
            (folder / "plan.json").read_bytes() == encode(spec) and pin == digest(spec),
            "incompatible job",
        )
        heads[phase] = headers
        for (m, side, uid, jobs), header in zip(groups, headers, strict=True):
            engine, pins = header[-2:]
            for name in (header[3:7] if side is not None else [engine]):
                codes[name] = verify_bundle(folder / name, name)
            for i, pair in zip(range(0, len(jobs), 48), pins, strict=True):
                batch = jobs[i : i + 48]
                x, y, records = json.loads((folder / f"{engine}-{i}.json").read_bytes())
                require(
                    [x, y] == pair
                    and x == digest([q for _, _, q, _ in batch])
                    and y == digest(records),
                    "corrupt raw record",
                )
                for assignment, data in zip(batch, records, strict=True):
                    label, strategy, _, prior = assignment
                    new = data["prior"]
                    row = [
                        m,
                        label,
                        strategy,
                        prior["seed"],
                        new["initial"]["prior"],
                        data["after"],
                    ]
                    if side is not None:
                        row.extend([new["next"], new["last"]])
                    require(restore(assignment, m, row) == data, "unproven new prefix")
                    series[phase].append(row)
    return {"headers": heads, "programs": codes}, series


def compare(programs, base, uid, added, modified):
    files = programs[uid]
    require(
        added
        and all(files[n] == sha((HERE / n).read_bytes()) for n in added)
        or not added,
        "unrelated helper",
    )
    require(
        digest(files) == uid
        and set(files) == set(base) | set(added)
        and {k for k, v in files.items() if v != base.get(k)}
        == set(modified) | set(added),
        "wrong edition",
    )
    return files


def unpack(index, series):
    heads = index["headers"]
    codes = index["programs"]
    require(set(heads) == set(series) == set(PHASES), "incomplete trial")
    base = json.loads((main.edge.study.PUBLIC / "inputs.json").read_bytes())["codes"]
    early = json.loads(
        (main.edge.study.run.report.PUBLIC / "inputs.json").read_bytes()
    )["codes"]
    used = set()
    for phase, spec, groups in schedules(heads):
        stream = iter(series[phase])
        for (m, side, uid, jobs), header in zip(groups, heads[phase], strict=True):
            engine, pins = header[-2:]
            require(
                (
                    header[:2] == [m, uid]
                    if side is None
                    else header[:3] == [m, side, uid]
                ),
                "unpaired party",
            )
            used.add(engine)
            if phase == "base":
                compare(codes, base[uid], engine, main.child.FILES, main.child.EDITS)
            elif phase == "assisted":
                compare(codes, codes[uid], engine, EXTRA, DELTA)
            elif phase == "down":
                compare(codes, codes[uid], engine, (), ("contest_day.mjs",))
            else:
                a, b, c = header[3:6]
                used.update((a, b, c))
                carry = compare(
                    codes, early[uid], a, (control.cargo.CODE,), control.cargo.CHANGES
                )
                run = compare(codes, carry, b, main.child.FILES, main.child.EDITS)
                watch = compare(codes, run, c, EXTRA, DELTA)
                compare(codes, watch, engine, (), control.EDITS)
            for i, pair in zip(range(0, len(jobs), 48), pins, strict=True):
                batch = jobs[i : i + 48]
                raw = [restore(j, m, next(stream)) for j in batch]
                require(
                    pair == [digest([q for k, t, q, p in batch]), digest(raw)],
                    "changed execution",
                )
                for (arm, policy, q, prev), row in zip(batch, raw, strict=True):
                    yield m, (arm, policy, side, prev["seed"]), q, row
        require(next(stream, None) is None, "surplus run")
    require(used == set(codes), "unrelated build")


def pickup_data(work):
    tag, heads = json.loads((work / "complete.json").read_bytes())
    require(
        tag == sha((HERE / "perch_pickup.py").read_bytes()),
        "incorrect movement version",
    )
    versions = {}
    items = []
    for phase, m, side, uid, engine, indices, x, y in heads:
        versions[engine] = verify_bundle(work / engine, engine)
        a, b, batch = json.loads((work / f"{phase}-{engine}.json").read_bytes())
        require([a, b] == [x, y] and digest(batch) == b, "wrong recovery")
        for i, v in zip(indices, batch, strict=True):
            items.append([i, v["prior"]["initial"]["prior"], v["after"]])
    return {"programs": versions, "headers": heads, "code": tag}, items


def replacement(index, rows, public):
    from . import perch_pickup as pickup

    raw, items = public
    require(
        raw["code"] == sha((HERE / "perch_pickup.py").read_bytes()),
        "unknown handling rule",
    )
    outputs = {}
    heads = iter(raw["headers"])
    versions = set()
    stream = iter(items)
    for phase, spec, groups in schedules(index["headers"]):
        if phase not in pickup.PHASES:
            continue
        prior = iter(rows[phase])
        for (m, side, _, jobs), parent in zip(
            groups, index["headers"][phase], strict=True
        ):
            considered = []
            for i, job in enumerate(jobs):
                v = next(prior)
                if pickup.eligible(v[5]):
                    considered.append((i, job, v))
            if not considered:
                continue
            source, g, r, uid, engine, selected, x, y = next(heads)
            require(
                (source, g, r, uid) == (phase, m, side, parent[-2])
                and selected == [i for i, _, _ in considered],
                "wrong fall set",
            )
            compare(
                raw["programs"],
                index["programs"][uid],
                engine,
                (),
                ("storm.mjs", "split_return.mjs"),
            )
            versions.add(engine)
            new = []
            for i, job, v in considered:
                j, stamp, outcome = next(stream)
                require(i == j, "out of order")
                arm, plan, _query, prereq = job
                original = restore(job, m, v)
                result = {
                    "prior": main.reproduce(original["prior"], stamp),
                    "after": outcome,
                }
                key = m, arm, plan, side, prereq["seed"]
                require(key not in outputs, "duplicate pickup")
                outputs[key] = result
                new.append(result)
            require(
                x == digest([job[2] for _, job, _ in considered]) and y == digest(new),
                "changed pickup",
            )
    require(
        next(heads, None) is next(stream, None) is None
        and versions == set(raw["programs"]),
        "extra continuations",
    )
    return outputs
