"""Compare an actual pre-cast at a stop before the affected mile with the
cove-day walk arm. The referee's hearing calculation grants no free delivery."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import cove_watch_audit as old
from . import cove_watch_store as store
from . import grid_policy as grid
from . import treasury_lane as lane
from . import treasury_report as report
from . import treasury_trail as trail
from . import treasury_trials as trials
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = report.PUBLIC.with_name("treasury-trail-20261215")


def source():
    pins = {}
    for text in ("src", "cn"):
        book = json.loads(
            (ROOT / ("5etools-" + text) / "data/book/book-xphb.json").read_bytes()
        )["bookData"][0]["data"][7]["entries"][3]["entries"][6]["entries"][2]
        require(book["id"] == "73a", "review component")
        if text == "src":
            require("normal speaking voice" in str(book), "different volume")
        pins[text] = digest(book)
    return pins


def read(work):
    tag, headers = json.loads((work / "complete.json").read_bytes())
    require(
        tag == digest(trail.plan(False))
        and (work / "plan.json").read_bytes() == encode(trail.plan(False)),
        "different schedule",
    )
    series = {}
    codes = {}
    for (m, ref, _, native, jobs), (g, owner, uid, pins) in zip(
        trail.schedule(), headers, strict=True
    ):
        require((m, ref) == (g, owner), "role")
        verify_bundle(work / native, native)
        codes[uid] = verify_bundle(work / uid, uid)
        answers = []
        for i, pair in zip(range(0, len(jobs), 64), pins, strict=True):
            x, y, items = json.loads((work / f"{uid}-{i}.json").read_bytes())
            require(
                pair == [x, y]
                and x == digest(jobs[i : i + 64])
                and y == digest(items)
                and len(items) == len(jobs[i : i + 64]),
                "changed time",
            )
            answers.extend(items)
        series["mile", m, ref] = answers
    return {
        "run": tag,
        "headers": headers,
        "codes": codes,
        "pins": source(),
        "parent": sha((report.PUBLIC / "summary.json").read_bytes()),
    }, series


def later(identifier):
    require(identifier.startswith("a") and identifier[1:].isdecimal(), "unknown charge")
    return "a" + str(int(identifier[1:]) + 4)


def shifted(obj):
    if isinstance(obj, list):
        return [shifted(v) for v in obj]
    if isinstance(obj, dict):
        return {
            k: (
                v + 6
                if k in ("when", "at", "due", "search", "prior", "held")
                and type(v) is int
                else shifted(v)
            )
            for k, v in obj.items()
        }
    return obj


def compare(mode, ref, q, r, b):
    """Verify the complete trip, then the same movement, dice, interruptions
    and inventory, allowing just a different supply point and elapsed time."""
    require(
        r["seed"] == b["seed"] == q["world"]["seed"]
        and not r["rankEligible"]
        and not r["faults"]
        and r["end"] == b["end"] + 6
        and all(
            b[k] == r[k]
            for k in ("after", "con", "stop", "guide", "gem", "label", "night")
        ),
        "different course",
    )
    start = b["initial"]["start"] - 2400
    require(
        r["initial"]
        == {**b["initial"], "start": start, "prior": r["initial"]["prior"]},
        "different fire or resources",
    )
    arrival = start + 2406
    given = int(bool(q["policy"]["gift"]))
    require(
        r["checkIn"]
        == {
            "at": arrival,
            "con": "Invisibility",
            "slots": r["after"],
            "uses": 5 - given,
        }
        and r["stats"][0][0] == arrival,
        "lost magic on trail",
    )
    old.validate_payment(q, {**r, "receipts": r["receipts"][given:]}, ref)
    require(
        r["paid"] == [[start, *b["paid"][0][1:]]]
        and r["debits"] == [[start, *x[1:]] for x in b["debits"]],
        "incorrect payments",
    )
    gift = deepcopy(b["gift"])
    if gift:
        gift.update(at=start, until=start + 3600)
        if gift["spent"]:
            event = gift["spent"]
            event.update(action=later(event["action"]), at=event["at"] + 6)
    require(r["gift"] == gift, "different recipient or late reroll")
    expected = []
    for t, who, token, *more in b["receipts"]:
        expected.append(
            [
                start if who == old.W else t + 6,
                who,
                token if who == old.W else later(token),
                *more,
            ]
        )
    require(
        r["receipts"] == expected
        and r["stats"] == [[t + 6, *rest] for t, *rest in b["stats"]],
        "changed turn or inventory",
    )
    prior = b["log"]
    scene = shifted(
        {k: v for k, v in prior.items() if k not in ("veil", "approach", "mapLog")}
    )
    scene["veil"] = {**prior["veil"], "at": start, "until": start + 3600}
    scene["mapLog"] = [
        [t + 6, i, k, later(token), ch] for t, i, k, token, ch in prior["mapLog"]
    ]
    scene["approach"] = {
        "channels": [[t + 6, *z] for t, *z in prior["approach"]["channels"]],
        "song": shifted(prior["approach"]["song"]),
    }
    require(
        r["log"] == scene and r["visit"] == shifted(b["visit"]),
        "different response or time",
    )
    travellers = ["wizard", "cleric", old.W, old.G]
    legs = r["road"]["legs"]
    plan = [
        (start - 9600, start - 6000, "rest-stop"),
        (start - 2400, start, "last-mile"),
        (start + 6, arrival, "cove"),
    ]
    if b["stop"] == "returned":
        plan.append((r["end"], r["end"] + 8400, "square"))
    require(
        [z[:4] for z in legs]
        == [
            [person, begin, end, goal]
            for begin, end, goal in plan
            for person in travellers
        ]
        and len({x[4] for x in legs}) == len(legs)
        and r["road"] == {**b["road"], "legs": legs, "at": b["road"]["at"] + 6},
        "wrong distance, rest or custody",
    )
    distance = lane.distance(mode, 0, "Raven")
    dice = [old.die(r["seed"], "voice/veil", i, 6) for i in (1, 2)]
    radius = 10 * sum(dice)
    return {
        "grid": mode,
        "team": "substitute" if ref else "wizard",
        "seed": r["seed"],
        "gift": given,
        "cast": start,
        "arrived": arrival,
        "stop": r["stop"],
        "remaining": start + 3600 - r["end"],
        "atMouthFeet": distance,
        "heardFeet": radius,
        "nearIfClear": int(radius >= distance),
        "openingRolls": sum(
            a + b >= distance / 10 for a in range(1, 7) for b in range(1, 7)
        ),
        "proof": digest(r),
        "original": digest(b),
    }


def render(index, series):
    require(
        index["run"] == digest(trail.plan(False))
        and index["pins"] == source()
        and index["parent"] == sha((report.PUBLIC / "summary.json").read_bytes()),
        "changed comparison",
    )
    reports = json.loads((report.PUBLIC / "inputs.json").read_bytes())
    previous = report.bind(reports, store.restore(report.PUBLIC))
    batches = {m: {} for m in grid.MODES}
    require(
        len(index["headers"]) == len(index["codes"]) == len(series) == 4,
        "wrong party count",
    )
    for (m, ref, _, _, jobs), (g, owner, uid, pins) in zip(
        trail.schedule(), index["headers"], strict=True
    ):
        require((m, ref) == (g, owner), "wrong role")
        base = next(z[3] for z in reports["headers"] if z[1:3] == [m, ref])
        files = index["codes"][uid]
        prior = reports["builds"][base]
        require(uid == digest(files) and before_same(files, prior), "unrelated change")
        rows = series["mile", m, ref]
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            require(
                pin == [digest(jobs[i : i + 64]), digest(rows[i : i + 64])],
                "unverified arm",
            )
        for q, r in zip(jobs, rows, strict=True):
            k = ref, *trials.key(q), "walk"
            require(k not in batches[m], "duplicate arm")
            batches[m][k] = q, r, previous[m][k][1]
    detail = {m: [] for m in grid.MODES}

    def inspect(m, k, case):
        detail[m].append(compare(m, k[0], *case))

    select = grid.choose(batches, inspect)
    rows = [
        v
        for m, items in detail.items()
        if m not in select["quarantined"]
        for v in items
    ]
    files = {
        "inputs.json": encode(index),
        **store.pack(series),
        "travel.csv": csv(rows),
    }
    files["summary.json"] = encode(
        {
            "grid": select,
            "scope": "before-final-mile",
            "rankEligible": False,
            "runs": len(rows),
            "code": sha((HERE / "treasury_voice.py").read_bytes()),
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def before_same(files, prior):
    return set(files) == set(prior) and {
        k for k in files if files[k] != prior[k]
    } == set(trail.EDITS)


def verify(path=PUBLIC):
    out = render(json.loads((path / "inputs.json").read_bytes()), store.restore(path))
    require(
        set(out) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in out.items()),
        "changed evidence",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    args = p.parse_args()
    if args.generate:
        work, path = args.generate
        require(
            not path.exists() and not path.resolve().is_relative_to(ROOT),
            "new external output",
        )
        out = render(*read(work))
        for k, v in out.items():
            write(path / k, v)
        meta = json.loads(out["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["runs"])
