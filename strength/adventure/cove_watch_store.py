"""Build an audit archive. Identical records share storage only. A row can
be reconstructed without knowing whether or where another party was seen."""

import json

from . import cove_credit as credit
from . import cove_detection, cove_routes
from . import cove_focus as focus
from . import cove_hinge as contact
from . import cove_inspire as song
from . import cove_watch as west
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

EDITS = {"storm.mjs", "storm_cove.mjs", "storm_cove_policy.mjs", *west.NAMES}
PHASES = ("strip", "task", "song", "door", "credit")


def source():
    markers, perception = cove_detection.sources()
    require(perception == {"B1": 13, "B2": 15, "B4": 12, "B6": 16}, "new sentries")
    for k in ("src", "cn"):
        p = ROOT / f"5etools-{k}" / "data"

        def fetch(file, p=p):
            return json.loads((p / f"{file}.json").read_bytes())

        book = fetch("book/book-xdmg")["bookData"][0]["data"][1]["entries"][8][
            "entries"
        ][5]
        section = next(
            x
            for x in book["entries"]
            if type(x) is dict
            and any(
                isinstance(v, dict)
                and v.get("type") == "table"
                and v.get("rows")
                and len(v["rows"]) == 3
                for v in x.get("entries", [])
            )
        )
        actions = fetch("actions")["action"]
        creatures = fetch("bestiary/bestiary-xmm")["monster"]
        require(
            all(creatures[j]["speed"]["walk"] == 30 for j in (40, 283, 343)),
            "different walking speed",
        )
        spell = fetch("spells/spells-xphb")["spell"][200]
        if k == "src":
            require(
                "2d6 × 5" in str(section)
                and section["name"] == "Perception and Encounters"
                and [actions[i]["name"] for i in (6, 23, 37)]
                == ["Dash", "Hide", "Search"]
                and spell["name"] == "Invisibility"
                and spell["level"] == 2
                and spell["range"]["distance"]["type"] == "touch"
                and spell["duration"][0]["concentration"]
                and spell["duration"][0]["duration"] == {"type": "hour", "amount": 1},
                "changed character or rule",
            )
        markers[k].update(
            audible=digest(section),
            dash=digest(actions[6]),
            search=digest(actions[37]),
            condition=digest(fetch("conditionsdiseases")["condition"][15]),
            spell=digest(spell),
        )
    return {
        "rules": markers,
        "route": sha((cove_routes.PUBLIC / "summary.json").read_bytes()),
        "earlier": sha((cove_detection.PUBLIC / "summary.json").read_bytes()),
    }


def experiments():
    yield "strip", west.protocol(False), 56, west.schedule()
    yield "task", focus.plan(False), 64, focus.batches()

    yield "song", song.protocol(False), 64, song.batches(False)

    yield "door", contact.plan(False), 64, contact.batches(False)

    yield "credit", credit.plan(False), 68, credit.schedule(False)


def read(first, second, third, fourth, fifth):
    catalogue = {}
    series = {}
    for (name, plan, width, requests), path in zip(
        experiments(), (first, second, third, fourth, fifth), strict=True
    ):
        tag, groups = json.loads((path / "complete.json").read_bytes())
        require(
            (path / "plan.json").read_bytes() == encode(plan) and tag == digest(plan),
            "not a complete run",
        )
        catalogue[name] = []
        for (m, ref, base, native, queries), (mode, control, uid, pins) in zip(
            requests, groups, strict=True
        ):
            require((mode, control) == (m, ref), "wrong group")
            files = verify_bundle(path / uid, uid)
            verify_bundle(path / native, native)
            key = (name, m, ref)
            rows = []
            for j, pin in zip(range(0, len(queries), width), pins, strict=True):
                a, b, v = json.loads((path / f"{uid}-{j}.json").read_bytes())
                require(
                    [a, b] == pin
                    and b == digest(v)
                    and a == digest(queries[j : j + width])
                    and len(v) == len(queries[j : j + width]),
                    "changed task or results",
                )
                rows.extend(v)
            series[key] = rows
            catalogue[name].append([mode, control, base, uid, files, tag, pins])
    return {"runs": catalogue, "sources": source()}, series


def pairs(index, series):
    require(
        source() == index["sources"] and set(index["runs"]) == set(PHASES),
        "incomplete or changed source",
    )
    parents = {
        v[0]: v[1] for v in json.loads((west.source.PUBLIC / "casts.json").read_bytes())
    }
    require(
        set(series)
        == {
            (phase, mode, team)
            for phase in PHASES
            for mode in ("square", "alternating")
            for team in (True, False)
        },
        "missing arm",
    )
    first = {}
    fog = {}
    later = {}
    result = {m: {} for m in ("square", "alternating")}
    for phase, spec, width, requests in experiments():
        for (m, ref, base, _, queries), (
            mode,
            control,
            old,
            uid,
            files,
            tag,
            pins,
        ) in zip(requests, index["runs"][phase], strict=True):
            require(
                (m, ref, base) == (mode, control, old)
                and tag == digest(spec)
                and digest(files) == uid,
                "changed program",
            )
            if phase == "strip":
                before = parents[base]
                first[m, ref] = files
                changed = EDITS
                require(
                    all(files[n] == sha((HERE / n).read_bytes()) for n in west.NAMES),
                    "changed simulation",
                )
            elif phase == "credit":
                before = fog[m, ref]
                changed = {"storm.mjs", "cove_inspire.mjs"}
            elif phase == "door":
                before = fog[m, ref]
                changed = {"cove_attention.mjs", "cove_west.mjs", "cove_hinge.mjs"}
                require(
                    files["cove_hinge.mjs"]
                    == sha((HERE / "cove_hinge.mjs").read_bytes()),
                    "different sounds",
                )
            elif phase == "song":
                fog[m, ref] = files
                before = later[m, ref]
                changed = {
                    "storm.mjs",
                    "cove_west_run.mjs",
                    "cove_inspire.mjs",
                    "cove_haze.mjs",
                    "cove_attention.mjs",
                }
                edits = {"cove_west_run.mjs": (HERE / "cove_west_run.mjs").read_bytes()}
                require(
                    files["cove_inspire.mjs"]
                    == sha((HERE / "cove_inspire.mjs").read_bytes())
                    and before["cove_west_run.mjs"] == sha(edits["cove_west_run.mjs"])
                    and files["cove_haze.mjs"]
                    == sha((HERE / "cove_haze.mjs").read_bytes()),
                    "changed grant",
                )
            else:
                later[m, ref] = files
                before = first[m, ref]
                changed = {"cove_attention.mjs", "cove_focus.mjs"}
                hold = {k: (HERE / k).read_bytes() for k in ["cove_attention.mjs"]}
                focus.add(hold)
                require(
                    all(files[k] == sha(v) for k, v in hold.items()), "different focus"
                )
            require(
                before.keys() <= files.keys()
                and {k for k in files if before.get(k) != files[k]} == changed,
                "unrelated simulation change",
            )
            rows = series[phase, m, ref]
            for i, pin in zip(range(0, len(queries), width), pins, strict=True):
                require(
                    pin
                    == [digest(queries[i : i + width]), digest(rows[i : i + width])],
                    "changed batch",
                )
            for q, r in zip(queries, rows, strict=True):
                s = q["world"]["situation"]["west"]
                p = q["policy"]
                ident = (
                    phase,
                    ref,
                    q["world"]["seed"],
                    q["label"],
                    p["veil"],
                    p["dash"],
                    p["pause"],
                    s["screen"],
                    s.get("gift"),
                    s.get("door"),
                    s.get("donation"),
                )
                require(ident not in result[m], "duplicate opening")
                result[m][ident] = (q, r)
    return result


def pack(series):
    parts = {}
    answers = []

    def id0(value):
        return parts.setdefault(encode(value), len(parts))

    for key in sorted(series):
        for i, r in enumerate(series[key]):
            log = r["log"]
            body = {k: v for k, v in r.items() if k not in ("log", "receipts", "stats")}
            info = {k: v for k, v in log.items() if k not in ("mapLog", "contacts")}
            seen = [
                [id0({k: v for k, v in z.items() if k != "senses"}), id0(z["senses"])]
                for z in log["contacts"]
            ]
            answers.append(
                encode(
                    [
                        *key,
                        i,
                        id0(body),
                        id0(info),
                        *[
                            list(map(id0, t))
                            for t in (r["receipts"], r["stats"], log["mapLog"])
                        ],
                        seen,
                    ]
                )
            )
    return {
        "ledger.jsonl": b"\n".join(parts) + b"\n",
        "runs.jsonl": b"\n".join(answers) + b"\n",
    }


def restore(path):
    parts = list(map(json.loads, (path / "ledger.jsonl").read_bytes().splitlines()))

    def load(k):
        require(type(k) is int and 0 <= k < len(parts), "unknown record")
        return parts[k]

    series = {}
    for phase, m, ref, i, base, info, acts, turns, positions, senses in map(
        json.loads, (path / "runs.jsonl").read_bytes().splitlines()
    ):
        rows = series.setdefault((phase, m, ref), [])
        require(len(rows) == i and type(ref) is bool, "invalid sequence")
        log = dict(
            load(info),
            mapLog=list(map(load, positions)),
            contacts=[dict(load(k), senses=load(v)) for k, v in senses],
        )
        rows.append(
            dict(
                load(base),
                log=log,
                receipts=list(map(load, acts)),
                stats=list(map(load, turns)),
            )
        )
    return series
