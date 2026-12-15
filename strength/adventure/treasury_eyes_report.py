"""Evidence of an actual spell and arrival. No inferred delivery or score."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cove_eye_edition as rules
from . import cove_routes as routes
from . import cove_watch_store as store
from . import grid_policy as grid
from . import treasury_sight as sight
from . import treasury_survey as run
from . import treasury_voice as voice
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = voice.PUBLIC.with_name("treasury-eyes-20261215")


def inputs():
    sources = {}
    for lang in ("src", "cn"):
        root = ROOT / ("5etools-" + lang) / "data"
        a = json.loads((root / "adventure/adventure-drde-bts.json").read_bytes())[
            "adventureData"
        ][0]["data"][1]["entries"][7]["entries"][6]["entries"]
        spells = json.loads((root / "spells/spells-xphb.json").read_bytes())["spell"]
        monster = json.loads((root / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ][458]
        eye = spells[int(rules.PINS["Arcane Eye"][1].split("/")[-1])]
        require(
            [a[i]["id"] for i in (9, 12, 13)] == ["2dd", "2e4", "2e6"]
            and spells[99]["range"]["distance"]["amount"] == 500,
            "wrong edition",
        )
        if lang == "src":
            require(
                "invulnerable" in str(eye)
                and "ambush" in str(a[12])
                and "Blindsight 60" in str(monster)
                and "willing" in str(spells[99]),
                "revisit scouting",
            )
        sources[lang] = list(
            map(digest, (a[9], a[12], a[13], eye, monster, spells[99]))
        )
    return {
        "parent": sha((voice.PUBLIC / "summary.json").read_bytes()),
        "map": digest(routes.MAP),
        "rules": rules.sources(),
        "sources": sources,
    }


def read(work):
    tag, headers = json.loads((work / "complete.json").read_bytes())
    require(
        (work / "plan.json").read_bytes() == encode(run.plan(False))
        and tag == digest(run.plan(False)),
        "changed experiment",
    )
    codes = {}
    series = {}
    for (mode, ref, _, native, jobs), (m, side, uid, pins) in zip(
        run.batches(False), headers, strict=True
    ):
        require(mode == m and side == ref, "different scouting party")
        verify_bundle(work / native, native)
        codes[uid] = verify_bundle(work / uid, uid)
        out = []
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            a, b, rows = json.loads((work / f"{uid}-{i}.json").read_bytes())
            require(
                [a, b] == pin
                and a == digest(jobs[i : i + 64])
                and b == digest(rows)
                and len(rows) == 64,
                "missing continuation",
            )
            out.extend(rows)
        series["eye", mode, ref] = out
    return {"run": tag, "codes": codes, "headers": headers, "inputs": inputs()}, series


def option(q, ref):
    if ref:
        return "no-eye"
    p = q["policy"]
    if p["skip"] >= 0:
        return "missing"
    if not p["far"]:
        return "near"
    return {"blocked": "closed", "exposed": "far", "investigate": "unknown"}[
        q["world"]["corridor"]
    ]


def bind(index, series):
    require(
        index["run"] == digest(run.plan(False))
        and index["inputs"] == inputs()
        and len(series) == len(index["codes"]) == 4,
        "wrong schedule",
    )
    batches = {m: {} for m in grid.MODES}
    parent = json.loads((voice.PUBLIC / "inputs.json").read_bytes())
    earlier = store.restore(voice.PUBLIC)
    for (m, ref, _, _, jobs), (m1, r1, uid, pins) in zip(
        run.batches(False), index["headers"], strict=True
    ):
        base = next(t[2] for t in parent["headers"] if t[:2] == [m, ref])
        prev = parent["codes"][base]
        files = index["codes"][uid]
        require(
            (m, ref) == (m1, r1)
            and digest(files) == uid
            and set(files) == set(prev) | set(run.FILES)
            and {k for k, v in files.items() if v != prev.get(k)}
            == set(run.CHANGES + run.FILES)
            and all(files[k] == sha((HERE / k).read_bytes()) for k in run.FILES),
            "different engine",
        )
        rows = series["eye", m, ref]
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            require(
                pin == [digest(jobs[i : i + 64]), digest(rows[i : i + 64])],
                "altered result",
            )
        starts = {r["seed"]: r for r in earlier["mile", m, ref] if not r["gift"]}
        for q, r in zip(jobs, rows, strict=True):
            key = ref, q["world"]["seed"], option(q, ref)
            require(
                key not in batches[m] and not q["policy"]["gift"],
                "duplicate or different resources",
            )
            batches[m][key] = (q, r, starts[key[1]])
    return batches


def render(index, series):
    batches = bind(index, series)
    check = grid.choose(batches, lambda m, key, item: sight.inspect(m, *item))
    cases = []
    counts = defaultdict(Counter)
    for m, all_rows in batches.items():
        if m in check["quarantined"]:
            continue
        for (ref, seed, case), (q, r, _) in all_rows.items():
            n = r["next"]
            eye = n["eye"]
            sensor = eye["sensor"] or {}
            jump = (n["jumps"] or [{}])[0]
            departure = n.get("departure", {})
            cohort = "previous" if seed < run.lower.trials.NEW else "independent"
            t = {
                "openings": 1,
                "back": int(r["stop"] == "returned"),
                "eye": int(bool(sensor)),
                "heardFirst": int(n.get("voice", {}).get("heard", False)),
                "b12": int(any(k.get("observers") for k in eye["log"])),
                "seen": int(bool(eye["picture"])),
                "told": int(bool(n["relay"])),
                "arrived": int(n["stage"] == "arrived"),
                "heardDeparture": int(departure.get("heard", False)),
            }
            counts[m, cohort, case].update(t)
            cases.append(
                {
                    "grid": m,
                    "cohort": cohort,
                    "case": case,
                    "seed": seed,
                    **t,
                    "first": r["stop"],
                    "stage": n["stage"],
                    "sensor": sensor.get("status"),
                    "actions": len(eye["log"]),
                    "from": jump.get("from"),
                    "range": jump.get("feet"),
                    "distanceToB1": departure.get("distance"),
                    "elapsed": n["end"] - n["start"],
                    "remaining": r["log"]["veil"]["until"] - n["end"],
                    "timeToNight": r["night"] - n["end"],
                    "proof": digest(r),
                }
            )
    summary = [
        dict(grid=m, cohort=c, case=k, **a) for (m, c, k), a in sorted(counts.items())
    ]
    files = {
        "inputs.json": encode(index),
        **store.pack(series),
        "cases.csv": csv(cases),
        "summary.csv": csv(summary),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": check,
            "runs": len(cases),
            "scope": "conditional-arrival-only",
            "checks": {
                k: sha((HERE / k).read_bytes())
                for k in ("treasury_sight.py", "treasury_eyes_report.py")
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    files = render(json.loads((path / "inputs.json").read_bytes()), store.restore(path))
    require(
        set(files) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in files.items()),
        "changed journey",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    args = p.parse_args()
    if args.generate:
        work, out = args.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "new external destination",
        )
        files = render(*read(work))
        for k, v in files.items():
            write(out / k, v)
        info = json.loads(files["summary.json"])
    else:
        info = verify()
    print(info["grid"], info["runs"])
