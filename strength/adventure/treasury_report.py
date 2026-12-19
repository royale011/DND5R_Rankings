"""Pair the same unfiltered openings and report pressure separately from task credit."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cove_watch_store as store
from . import grid_policy as grid
from . import treasury_audit as audit
from . import treasury_basin as basin
from . import treasury_edition as edition
from . import treasury_lane as lane
from . import treasury_trials as trials
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = trials.previous.PUBLIC.parent / "treasury-20261215"
REFERENCE = PUBLIC.with_name("treasury-reference-20261215")


def sources():
    records = {}
    for lang in ("src", "cn"):
        path = ROOT / ("5etools-" + lang) / "data"

        def read(name, path=path):
            return json.loads((path / (name + ".json")).read_bytes())

        dm = read("book/book-xdmg")["bookData"][0]["data"][3]["entries"][6]["entries"][
            9
        ]["entries"][5]
        ph = read("book/book-xphb")["bookData"][0]["data"][1]["entries"][16]["entries"][
            3
        ]["entries"][9]
        monster = read("bestiary/bestiary-xmm")["monster"]
        book = read("adventure/adventure-drde-bts")["adventureData"][0]["data"][1][
            "entries"
        ][7]["entries"]
        require(
            dm["id"] == "262"
            and ph["id"] == "082"
            and book[6]["entries"][6]["id"] == "2d3",
            "review movement references",
        )
        guards = [monster[i] for i in (343, 283, 40)]
        require(
            all(g["speed"]["walk"] == 30 and g["size"] == ["S", "M"] for g in guards)
            and [g["passive"] for g in guards] == [11, 14, 16],
            "changed guards",
        )
        if lang == "src":
            require(
                "Investigate" in str(dm)
                and "leader" in str(dm)
                and "ally" in str(ph)
                and "barrels" in str(book[6]["entries"][6]),
                "changed encounter",
            )
        records[lang] = [
            digest(x) for x in (dm, ph, book[4], book[6]["entries"][6], *guards)
        ]
    return {"rules": records, "reference": store.source(), "credit": False}


def read(work, corrected=False):
    spec = basin.plan() if corrected else trials.plan()
    tag, headers = json.loads((work / "complete.json").read_bytes())
    require(
        tag == digest(spec) and (work / "plan.json").read_bytes() == encode(spec),
        "changed schedule",
    )
    versions = {}
    series = {}
    for _, _, _, native, _ in trials.schedule():
        verify_bundle(work / native, native)
    for name, m, ref, uid, pins in headers:
        versions[uid] = verify_bundle(work / uid, uid)
        values = []
        for j, pair in enumerate(pins):
            a, b, rows = json.loads((work / f"{name}-{uid}-{64*j}.json").read_bytes())
            require(pair == [a, b] and digest(rows) == b, "broken data")
            values.extend(rows)
        series[name, m, ref] = values
    return {
        "run": tag,
        "rules": sources(),
        "lower": corrected,
        "headers": headers,
        "builds": versions,
    }, series


def prior():
    """The program address changes. Earlier actions and material facts must not."""
    previous = store.restore(trials.previous.PUBLIC)
    return {
        (m, ref): [r for j, r in enumerate(rows) if j % 8 >= 4]
        for (phase, m, ref), rows in previous.items()
        if phase == "door"
    }


def bind(index, series):
    corrected = index["lower"]
    spec = basin.plan() if corrected else trials.plan()
    require(
        index["run"] == digest(spec) and index["rules"] == sources(), "different model"
    )
    schedules = list(trials.schedule())
    require(
        set(series)
        == {(phase, m, ref) for m, ref, *_ in schedules for phase in ("base", "move")},
        "incomplete controls",
    )
    headers = iter(index["headers"])
    previous = {
        q[3]: q[4]
        for q in json.loads((trials.previous.PUBLIC / "inputs.json").read_bytes())[
            "runs"
        ]["door"]
    }
    seen = {}
    batches = {m: {} for m in grid.MODES}
    controls = {}
    legacy = {} if corrected else prior()

    def check(phase, m, ref, parent, queries):
        part, mode, role, code, pins = next(headers)
        require(
            (part, mode, role) == (phase, m, ref)
            and seen.setdefault((m, ref), code) == code,
            "wrong pairing",
        )
        files = index["builds"][code]
        before = previous[parent]
        require(
            digest(files) == code
            and set(files)
            == set(before) | set(edition.FILES) | set(basin.FILES if corrected else ())
            and {n for n, v in files.items() if before.get(n) != v}
            == set(
                edition.EDITS
                + edition.FILES
                + (basin.EDITS + basin.FILES if corrected else ())
            )
            and all(
                files[n] == sha((HERE / n).read_bytes())
                for n in edition.FILES + (basin.FILES if corrected else ())
            ),
            "different simulation",
        )
        answers = series[phase, m, ref]
        require(len(answers) == len(queries), "lost replay")
        for start, stamp in zip(range(0, len(queries), 64), pins, strict=True):
            require(
                stamp
                == [
                    digest(queries[start : start + 64]),
                    digest(answers[start : start + 64]),
                ],
                "different action or input",
            )
        return answers

    for m, ref, uid, _, jobs in schedules:
        controls[m, ref] = check(
            "base", m, ref, uid, [trials.declare(q, "stay") for q in jobs]
        )
        for i, (q, r) in enumerate(zip(jobs, controls[m, ref], strict=True)):
            seed, veil, gift = trials.key(q)
            key = (ref, seed, veil, gift, "stay")
            if not corrected and seed < trials.NEW:
                old = legacy[m, ref][i]
                body = {
                    **old,
                    "initial": {**old["initial"], "prior": r["initial"]["prior"]},
                    "visit": r["visit"],
                }
                require(r == body, "prior day materially different")
            batches[m][key] = trials.declare(q, "stay"), r, r
    for m, ref, uid, _, cases in trials.conditions(schedules, controls):
        rows = check("move", m, ref, uid, [q for _, q in cases])
        for (case, q), row in zip(cases, rows, strict=True):
            k = (ref, *trials.key(q), case)
            require(k not in batches[m], "double counted")
            batches[m][k] = q, row, batches[m][(*k[:-1], "stay")][1]
    require(
        not list(headers) and set(index["builds"]) == set(seen.values()),
        "unexpected engine",
    )
    return batches


def describe(r, control):
    v = r["visit"]
    cue = v["cue"]
    skip = not v["assignments"]
    turns = [u for u in v["turns"] if u["to"] == audit.p(audit.DOOR)]
    arrival = next((u for u in turns if u["cells"][-1] == audit.p(audit.DOOR)), None)
    completed = r["stop"] == "returned"
    was = control["stop"] == "returned"
    delay = r["end"] - control["end"] if completed and was else 0
    return {
        "n": 1,
        "cued": int(bool(cue)),
        "responded": int(not skip),
        "sameListener": int(bool(cue and cue["eligible"][0] == cue["now"][0])),
        "moved": sum(u["feet"] for u in turns),
        "dashes": sum(u["action"] == "dash" for u in turns),
        "arrived": int(bool(arrival)),
        "byCrossing": int(bool(arrival and arrival["at"] <= cue["when"] + 6)),
        "searched": sum(u["action"] == "search" for u in turns),
        "identified": int(v["alarm"] is not None),
        "changedFootsteps": int(
            bool(cue and r["log"]["alarm"] and r["log"]["alarm"]["at"] > cue["when"])
        ),
        "held": int(any(d["next"] is None for d in v["decisions"])),
        "rerouted": int(any(d["next"] is not None for d in v["decisions"])),
        "occupied": int(r["stop"] == "occupied"),
        "post": int(r["stop"] == "exit-posted"),
        "gained": int(completed and not was),
        "lost": int(was and not completed),
        "delayed": int(delay > 0),
        "extraSeconds": delay,
        "returned": int(completed),
        "before": int(was),
    }


def group(mode, entries):
    results = []
    summary = defaultdict(Counter)
    paired = defaultdict(Counter)
    jobs = []
    for (ref, seed, veil, gift, action), (_, base, _) in entries.items():
        if action != "stay":
            continue
        cohort = "previous" if seed < trials.NEW else "independent"
        for case in trials.OPTIONS:
            k = ref, seed, veil, gift, case
            r = entries.get(k, (None, base, None))[1]
            require(k in entries or not base["visit"]["cue"], "unevaluated response")
            values = describe(r, base)
            values["executed"] = int(k in entries)
            role = "substitute" if ref else "wizard"
            name = (
                "both"
                if veil and gift
                else "veil" if veil else "reserve" if gift else "guide"
            )
            summary[cohort, role, name, case].update(values)
            if not ref:
                other = entries.get(
                    (True, *k[1:]), entries[True, seed, veil, gift, "stay"]
                )[1]
                a, b = int(r["stop"] == "returned"), int(other["stop"] == "returned")
                paired[cohort, name, case].update(
                    n=1,
                    wizard=a,
                    substitute=b,
                    delta=a - b,
                    gained=int(a > b),
                    lost=int(a < b),
                    differentStop=int(r["stop"] != other["stop"]),
                )
            if k not in entries or not r["visit"]["cue"]:
                continue
            v = r["visit"]
            c = v["cue"]
            arrive = next(
                (w for w in v["turns"] if w["cells"][-1] == audit.p(audit.DOOR)), None
            )
            results.append(
                dict(
                    grid=mode,
                    cohort=cohort,
                    role=role,
                    support=name,
                    case=case,
                    seed=seed,
                    firstSound=c["prior"],
                    swing=c["when"],
                    listener=c["eligible"][0],
                    firstAtSecond=c["now"][0],
                    arrival=None if not arrive else arrive["at"] - c["when"],
                    stop=r["stop"],
                    cause=(r["log"]["alarm"] or {}).get("method"),
                    **values,
                    control=digest(base),
                    trace=digest(r),
                )
            )
            for u in v["turns"]:
                jobs.append(
                    {
                        "grid": mode,
                        "cohort": cohort,
                        "role": role,
                        "support": name,
                        "case": case,
                        "seed": seed,
                        "observer": u["id"],
                        "elapsed": u["at"] - c["when"],
                        "phase": u["phase"],
                        "action": u["action"],
                        "feet": u["feet"],
                        "startX": u["from"][0],
                        "startY": u["from"][1],
                        "lastX": u["cells"][-1][0],
                        "lastY": u["cells"][-1][1],
                        "guideX": u["hero"][0],
                        "guideY": u["hero"][1],
                        "heard": u.get("check", {}).get("hears"),
                        "seen": u.get("check", {}).get("sees"),
                        "found": u.get("check", {}).get("found"),
                    }
                )
    return {
        "events": results,
        "turns": jobs,
        "summary": [
            dict(grid=mode, cohort=h, role=w, support=b, case=c, **z)
            for (h, w, b, c), z in sorted(summary.items())
        ],
        "teams": [
            dict(grid=mode, cohort=h, support=b, case=c, **z)
            for (h, b, c), z in sorted(paired.items())
        ],
    }


def render(index, series):
    paired = bind(index, series)

    def verify_one(m, k, args):
        audit.suffix(m, k[0], k[-1], *args, corrected=index["lower"])

    valid = grid.choose(paired, verify_one)
    tables = defaultdict(list)
    for m, rows in paired.items():
        if m not in valid["quarantined"]:
            for name, data in group(m, rows).items():
                tables[name].extend(data)
    out = {
        "inputs.json": encode(index),
        **store.pack(series),
        **{n + ".csv": csv(rows) for n, rows in tables.items()},
    }
    out["summary.json"] = encode(
        {
            "grid": valid if index["lower"] else lane.old_gate(),
            "conditionalRangeCheck": valid,
            "lower": index["lower"],
            "outerSources": lane.rules(),
            "rankEligible": False,
            "scope": "investigation-after-lock",
            "episodes": sum(map(len, series.values())),
            "seeds": len({r["seed"] for t in series.values() for r in t}),
            "programs": {
                k: sha((HERE / k).read_bytes())
                for k in (
                    "treasury_audit.py",
                    "treasury_report.py",
                    "treasury_lane.py",
                    "cove_watch_store.py",
                    "cove_watch_audit.py",
                    "grid_policy.py",
                    "grid_audit.py",
                    "cove_warnings.py",
                )
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    result = render(
        json.loads((path / "inputs.json").read_bytes()), store.restore(path)
    )
    require(
        set(result) == {f.name for f in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in result.items()),
        "changed audit",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    p.add_argument("--reference", action="store_true")
    args = p.parse_args()
    if args.generate:
        work, out = args.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external output required",
        )
        result = render(*read(work, not args.reference))
        for k, v in result.items():
            write(out / k, v)
        summary = json.loads(result["summary.json"])
    else:
        summary = verify(REFERENCE if args.reference else PUBLIC)
    print(summary["grid"], summary["episodes"], summary["seeds"])
