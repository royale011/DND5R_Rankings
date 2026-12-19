"""Seal external runs and rebuild every request from the two-party evacuation rule."""

import json
from copy import deepcopy

from . import grid_policy as grid
from . import shuttle_order as order
from . import shuttle_policy as decision
from . import shuttle_reaction as cue
from . import shuttle_repeat as check
from . import shuttle_trials as day
from .field_profiles import require
from .live_pilot import ROOT
from .validation import digest, encode, verify_bundle


def sources():
    pins = {}
    for language in ("src", "cn"):
        for key, suffixes in {
            "actions": ["action/35"],
            "spells/spells-xphb": ["spell/99", "spell/304"],
            "book/book-xphb": [
                "bookData/0/data/1/entries/16/entries/2/entries/3/entries/2",
                "bookData/0/data/1/entries/17/entries/9/entries/5",
                "bookData/0/data/7/entries/3/entries/4/entries/1",
            ],
            "book/book-xmm": ["bookData/0/data/0/entries/6/entries/25"],
            "book/book-xdmg": ["bookData/0/data/1/entries/9/entries/2"],
        }.items():
            file = key + ".json"
            data = json.loads(
                (ROOT / ("5etools-" + language) / "data" / file).read_bytes()
            )
            for where in suffixes:
                v = data
                for k in where.split("/"):
                    v = v[int(k) if k.isdigit() else k]
                pins[f"{language}/{file}#/{where}"] = digest(v)
    return pins


def plans():
    return {
        "main": day.plan(),
        "cue": cue.label(False),
        "check": check.label(),
        "order": order.plan(),
        "policy": decision.plan(),
    }


def read(first, second, later, extra, policy):
    runs = {}
    data = {}
    programs = {}
    labels = plans()
    for phase, path in zip(labels, (first, second, later, extra, policy), strict=True):
        h, headers = json.loads((path / "complete.json").read_bytes())
        require(
            h == digest(labels[phase])
            and (path / "plan.json").read_bytes() == encode(labels[phase]),
            "wrong run protocol",
        )
        runs[phase] = headers
        for name, uid, pins in headers:
            key = f"{phase}-{name}"
            if phase != "check":
                programs[uid] = verify_bundle(path / uid, uid)
            rows = []
            for n, stamp in enumerate(pins):
                suffix = (
                    stamp[0]
                    if phase == "main"
                    else n * ({"cue": 32, "policy": 48}.get(phase, 64))
                )
                source = name if phase == "check" else uid
                x, y, result = json.loads(
                    (path / f"{source}-{suffix}.json").read_bytes()
                )
                require(
                    digest(result) == y
                    and (stamp == y if phase == "cue" else stamp[-2:] == [x, y]),
                    "unverified chunk",
                )
                rows.extend(result)
            require(key not in data, "duplicate arm")
            data[key] = rows
    for m, _, native, _ in day.groups():
        for root in (first, second, extra, policy):
            verify_bundle(root / native, native)
    return (
        {
            "protocol": {k: digest(v) for k, v in labels.items()},
            "programs": programs,
            "runs": runs,
            "rules": sources(),
        },
        data,
    )


def blocks(phase, requests):
    if phase == "main":
        return requests
    step = {"cue": 32, "policy": 48}.get(phase, 64)
    return [(i, requests[i : i + step]) for i in range(0, len(requests), step)]


def openings(m, jobs, base):
    controls = [day.request(q, "hold") for q in jobs]
    a = [(str(i), controls[i : i + 64]) for i in range(0, len(controls), 64)]
    a.extend(zip(day.OPTIONS, day.selection(base, jobs), strict=True))
    b = []
    for name in cue.PLANS:
        for q in a[-1][1]:
            j = deepcopy(q)
            j["world"]["situation"]["cue"] = name
            b.append(j)
    return a, b


def pair(index, series):
    labels = plans()
    require(
        index["protocol"] == {k: digest(v) for k, v in labels.items()}
        and index["rules"] == sources()
        and set(index["runs"]) == set(labels),
        "program or rule mismatch",
    )
    archive = day.archive.restore(day.parent.PUBLIC)
    previous = {
        uid: files
        for uid, files, _ in json.loads(
            (day.parent.PUBLIC / "inputs.json").read_bytes()
        )["versions"]
    }
    batches = {m: {} for m in grid.MODES}
    programs = index["programs"]
    active = set()
    consumed = set()
    views = {}
    calls = {p: iter(rows) for p, rows in index["runs"].items()}
    changes = {
        "main": {
            "contest_day",
            "contest_observer",
            "harbor_check",
            "shuttle_dock",
            "split_rally",
            "split_return",
            "storm_cove_policy",
        },
        "cue": {
            "contest_day",
            "contest_observer",
            "contest_rounds",
            "shuttle_cue",
            "shuttle_dock",
            "split_return",
            "turn_authority",
        },
        "order": {"shuttle_dock"},
        "policy": {"shuttle_dock", "shuttle_decision"},
    }

    # Respect phase headers and retain a separate key per grid, role and die test.
    def use(m, phase, name, requests, parent, control):
        key = f"{phase}-{name}"
        k, uid, pins = next(calls[phase])
        require(name == k and key not in consumed, "different arm")
        consumed.add(key)
        if phase == "check":
            require(uid == parent, "holdout changed program")
        else:
            after = programs[uid]
            before = previous[parent] if phase == "main" else programs[parent]
            require(
                uid == digest(after)
                and set(before) <= set(after)
                and {n for n in after if before.get(n) != after[n]}
                == {n + ".mjs" for n in changes[phase]},
                "unrelated program changes",
            )
            active.add(uid)
        rows = series[key]
        i = 0
        for (tag, queries), seal in zip(blocks(phase, requests), pins, strict=True):
            v = rows[i : i + len(queries)]
            y = digest(v)
            x = digest(queries)
            require(
                seal == ({"main": [tag, x, y], "cue": y}.get(phase, [x, y])),
                "different episode manifest",
            )
            i += len(queries)
            for q, r in zip(queries, v, strict=True):
                seed = q["world"]["seed"]
                s = q["world"]["situation"]
                die = s.get("guardTest")
                plan = s.get("cue", s["shuttle"])
                if phase == "policy":
                    plan = (
                        "open-" + plan if s["tracker"] == "published" else "unconfirmed"
                    )

                require(
                    r["seed"] == seed
                    and r["mode"] == m
                    and r["label"] == q["label"]
                    and r["rankEligible"] is False
                    and not r["stopEvidence"]["faults"]
                    and r["shuttle"]["plan"] == s["shuttle"]
                    and (
                        phase == "policy"
                        or r.get("cue", {}).get("plan") == s.get("cue")
                    ),
                    "different scene or decision",
                )
                require((die is not None) == (phase == "order"), "unexpected guard die")
                k = (seed, plan, die)
                require(k not in batches[m], "duplicate opening")
                if plan == "hold":
                    require(
                        not r["shuttle"]["terms"] and seed not in control,
                        "double control",
                    )
                    control[seed] = r
                else:
                    require(day.terms(control[seed]), "no joint request")
                batches[m][k] = q, r, control[seed]
        require(i == len(rows), "trailing replay")
        return uid

    parents = {}
    for (m, base, native, jobs), (alt, _, n, extra) in zip(
        day.groups(), check.groups(), strict=True
    ):
        require((m, native) == (alt, n), "incompatible tests")
        first = series["main-" + m][:512]
        late = series["check-" + m + "-hold"]
        require(len(first) == len(late) == 512, "incomplete control cases")
        for r, old in zip(first[:384], archive[m + "-1"], strict=True):
            require({**old, "shuttle": r["shuttle"]} == r, "prior day changed")
        control = {}
        initial, signals = openings(m, jobs, first)
        a = use(m, "main", m, initial, base, control)
        b = use(m, "cue", m, signals, a, control)
        use(
            m, "check", m + "-hold", [day.request(q, "hold") for q in extra], a, control
        )
        for arm in check.ARMS:
            use(
                m,
                "check",
                m + "-" + arm,
                check.selection(extra, late, arm),
                a if arm == "secure" else b,
                control,
            )
        require(len(control) == 1024, "overlap across confirmations")
        parents[m] = (control, b)
        views[m] = first + late
    for m, native, requests in order.inputs(views):
        control, b = parents[m]
        use(m, "order", m, requests, b, control)
    for m, _, requests in decision.inputs(views):
        control, b = parents[m]
        use(m, "policy", m, requests, b, control)
    require(
        consumed == set(series)
        and active == set(programs)
        and not any(list(t) for t in calls.values()),
        "unreviewed output",
    )
    return batches
