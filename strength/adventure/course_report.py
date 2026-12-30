"""Check actual decisions and item delivery, then pair by one subject, condition and seed."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import aid_checks as aid
from . import aid_report as old
from . import course_edition as edition
from . import course_evidence as validate
from . import course_party as guest
from . import course_roster as panel
from . import course_trials as pilot
from . import response_value as value
from . import stone_days as driver
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/course-20261214"
CONTROL = guest.old.REFERENCE
FILES = (
    "course_notes.mjs",
    "course_check.mjs",
    "course_team.mjs",
    "course_edition.py",
    "course_trials.py",
    "course_evidence.py",
    "course_party.py",
    "course_roster.py",
    "course_report.py",
    "return_clock.mjs",
    "return_clock.py",
    "return_readings.py",
    "response_value.py",
    "card_contracts.mjs",
    "horizon_map.mjs",
    "aid_checks.py",
    "aid_report.py",
)
HEAD = (
    "branch",
    "seed",
    "label",
    "prior",
    "original",
    "fire",
    "flow",
    "handover",
    "witness",
    "crew",
    "path",
    "observations",
    "clock",
)
META = ("seed", "label", "prior", "original")


def pack(series):
    seen = {}

    def addr(v):
        return seen.setdefault(encode(v), len(seen))

    records = [HEAD]
    for k in sorted(series):
        for r in series[k]:
            w, route = r["witness"], r["route"]
            fixed = {
                key: v
                for key, v in r.items()
                if key not in (*META, "route", "witness", "flow", "handover", "clock")
            }
            budget = {key: v for key, v in w.items() if key != "crew"}
            details = {key: v for key, v in route.items() if key != "log"}
            records.append(
                [
                    k,
                    *[r[n] for n in META],
                    *[
                        addr(z)
                        for z in (
                            fixed,
                            r["flow"],
                            r["handover"],
                            budget,
                            w["crew"],
                            route["log"],
                            details,
                            r.get("clock"),
                        )
                    ],
                ]
            )
    return driver.lines(records), b"".join(row + b"\n" for row in seen)


def open_series(folder):
    bank = old.read(folder / "facts.jsonl")
    head, *rows = old.read(folder / "episodes.jsonl")
    require(tuple(head) == HEAD, "unrecognized receipts")
    result = defaultdict(list)
    for branch, seed, label, prior, original, *links in rows:
        require(
            all(type(i) is int and 0 <= i < len(bank) for i in links), "missing receipt"
        )
        fire, flow, handover, budget, crew, path, obs, stop = (bank[i] for i in links)
        r = dict(
            **fire,
            seed=seed,
            label=label,
            prior=prior,
            original=original,
            flow=flow,
            handover=handover,
            witness=dict(**budget, crew=crew),
            route=dict(**obs, log=path),
        )
        if stop is not None:
            r["clock"] = stop
        result[branch].append(r)
    return result


def control(series, index):
    plans = pilot.requests()
    require(
        index["plan"] == digest(plans)
        and index["parents"] == edition.PARENTS
        and index["rankEligible"] is False
        and set(index["arms"]) == set(pilot.ARMS),
        "different parent or plan",
    )
    groups = defaultdict(list)
    by_arm = {}
    for arm in pilot.ARMS:
        rows = series[arm]
        require(index["arms"][arm]["records"] == digest(rows), "different fixed day")
        by_arm[arm] = {(r["seed"], r["label"]): r for r in rows}
        require(len(by_arm[arm]) == len(rows) == len(plans), "sample drift")
        for seed in pilot.SEEDS:

            def path(name, seed=seed, arm=arm):
                return by_arm[arm][seed, name]["route"]

            baseline = path("active")
            for name, n in (
                ("obstructed", 1),
                ("unknown", 2),
                ("observed-risk", 2),
                ("occupied", 3),
                ("changed", 3),
            ):
                require(
                    path(name)["frontiers"][: n + 1] == baseline["frontiers"][: n + 1],
                    "early knowledge " + name,
                )
            for name, base in (("changed", "active"), ("changed-both", "keep-door")):
                require(
                    path(name)["throughPayment"] == path(base)["throughPayment"],
                    "pre-payment clairvoyance",
                )
            for name in ("no-report", "lost-1", "lost-13", "lost-33", "private"):
                require(
                    path(name)["picture"] == baseline["picture"]
                    and path(name)["message"] is None,
                    "retroactive report",
                )
    for q, a, b in zip(plans, series["Warlock"], series["Ref"], strict=True):
        checks = tuple(
            validate.validate(r, q, arm)
            for r, arm in zip((a, b), pilot.ARMS, strict=True)
        )
        groups[q["label"]].append((q, a, b, checks))
    out = {}
    for name, pairs in groups.items():
        summary = old.compare("course", name, pairs)
        # The old report names batches after its own seeds. Keep separate
        # groups for these openings, which were not part of those trials.
        summary.pop("batches")
        summary["verification"] = [
            {
                "arm": arm,
                "block": start,
                "delivered": sum(
                    by_arm[arm][start + i, name]["vane"] is True for i in range(16)
                ),
            }
            for start in pilot.BATCHES
            for arm in pilot.ARMS
        ]
        for role in pilot.ARMS:
            cells = [by_arm[role][n, name] for n in pilot.SEEDS]
            summary[role].update(
                pictures=sum(r["route"]["picture"] is not None for r in cells),
                reports=sum(bool(r["route"]["message"]) for r in cells),
                damagePerPassenger=sum(
                    sum(t["damage"]) for r in cells for t in r["route"]["transits"]
                ),
            )
        out[name] = summary
    return out


def identify(cards, registry):
    # The entire level is accounted for. An absent binding isn't scored zero.
    rows, remaining = guest.selection(cards)
    require(
        digest(remaining) == registry["unbound"]
        and set(rows) == set(registry["choices"]),
        "changed enrollment",
    )
    speech = {}
    for k, row in rows.items():
        p = row["profile"]
        speech[k] = [
            10 if p["cls"] == "Rogue" and "Persuasion" in p["trained"] else 1,
            p["skills"][8],
        ]
        data = registry["choices"][k]
        require(
            data["id"] == row["key"]
            and data["digest"] == row["digest"]
            and data["weight"] == row["weight"]
            and data["slots"] == p["slots"]
            and data["hp"] == p["hp"],
            "mixed preparation",
        )
    counts = Counter(x[0] for x in remaining)
    paths = {x[:2] for x in remaining}
    require(
        len(paths) == 542 and len(counts) == 541 and len(remaining) == 3275,
        "different coverage",
    )
    return {
        "speech": speech,
        "pending": sorted(counts.items()),
        "pendingRoutes": len(paths),
        "source": guest.CARDS,
    }


def sources(manifest, meta):
    require(
        manifest["rankEligible"] is False
        and manifest["source"] == guest.PACK
        and meta["source"] == guest.CARDS,
        "incorrect cards",
    )
    data = manifest["choices"]
    require(
        len(data) == 149
        and len({r["id"] for r in data.values()}) == 29
        and set(data) == set(meta["speech"]),
        "missing actor",
    )
    original = {k: dict(c, speech=meta["speech"][k]) for k, c in data.items()}
    original[CONTROL] = {
        "id": "Ref",
        "source": "adventure-source-input-v1:b5e1d3421a030e35d88bd5cc2fc318cb61907cb4eb67cd993b5c1381df14eb76#/profiles/0/alternatives/0",
        "slots": [],
        "hp": 62,
        "active": [],
        "speech": [1, 2],
    }
    return original


def roster(series, manifest, meta):
    actors = sources(manifest, meta)
    paired = {}
    for pack in manifest["packs"]:
        picks = pack["candidates"]
        tasks = panel.schedule(picks)
        results = series[pack["edition"]]
        require(
            pack["plan"] == digest(tasks) and pack["records"] == digest(results),
            "unexpected guest records",
        )
        for q, r in zip(tasks, results, strict=True):
            key = q["world"]["subject"]
            require(
                key == r["route"]["assignment"]["subject"], "mismatched participant"
            )
            values, passed = validate.validate(r, q, source=actors[key])
            location = (key, q["label"], r["seed"])
            require(location not in paired, "duplicate reading")
            paired[location] = (r, values, passed)
    require(
        len(paired) == len(actors) * len(panel.POLICIES) * len(panel.SEEDS),
        "missing trial",
    )
    fields = [
        "key",
        "family",
        "weight",
        "plan",
        "paired",
        "twoGems",
        "controlTwo",
        "oneGem",
        "guestEye",
        "guestDoor",
        "guestDoorSlots",
        "wizardFourth",
        "clericThird",
        "netLow",
        "netHigh",
    ]
    lines = [fields]
    totals = defaultdict(Counter)
    identities = defaultdict(list)
    for key, actor in sorted(actors.items()):
        if key == CONTROL:
            continue
        for label in panel.POLICIES:
            actor_readings = []
            baseline = []
            measures = Counter()
            for n in panel.SEEDS:
                r, parts, _ = paired[key, label, n]
                ref, control, _ = paired[CONTROL, label, n]
                peers = lambda v: [
                    a[:3] for a in v["witness"]["crew"] if a[0] != validate.SEAT
                ]
                require(peers(r) == peers(ref), "different allies")
                condition = digest([label, key, peers(r)])
                actor_readings.append(value.reading("2D", 10, n, condition, parts))
                baseline.append(value.reading("2D", 10, n, condition, control))
                rec = r["witness"]
                measures["paired"] += 1
                measures["twoGems"] += int(r["vane"])
                measures["controlTwo"] += int(ref["vane"])
                measures["oneGem"] += int(r["installed"].count(None) == 1)
                spells = rec["spells"]
                measures["guestEye"] += int(
                    any(w == validate.SEAT and s == aid.EYE for w, s, _, _ in spells)
                )
                used = sum(
                    w == validate.SEAT and s == aid.DOOR for w, s, _, _ in spells
                )
                measures["guestDoor"] += int(bool(used))
                measures["guestDoorSlots"] += used
                measures["wizardFourth"] += sum(
                    w == "wizard" and rank == 4 for w, s, rank, _ in spells
                )
                measures["clericThird"] += sum(
                    w == "cleric" and rank == 3 for w, s, rank, _ in spells
                )
            compare = value.paired(baseline, actor_readings)
            bound = compare["bounds"]
            require(
                bound["open"] == 0
                and measures["paired"] == measures["twoGems"] + measures["oneGem"],
                "unresolved job",
            )
            lines.append(
                [
                    actor["id"],
                    key.split(":")[-2],
                    actor["weight"],
                    label,
                    *[measures[x] for x in fields[4:-2]],
                    bound["low"],
                    bound["high"],
                ]
            )
            totals[label][f"bothGems{measures['twoGems']}"] += 1
            identities[actor["id"], label].append(
                (
                    F(str(actor["weight"])),
                    F(bound["low"]),
                    F(bound["high"]),
                    measures["twoGems"],
                )
            )
    merged = [["key", "plan", "variants", "bothGems", "low", "high"]]
    for key, choices in sorted(identities.items()):
        mass = sum(t[0] for t in choices)
        require(abs(mass - 1) < F(1, 10**8), "wrong family mass")
        agg = (
            lambda i, choices=choices, mass=mass: sum(t[0] * t[i] for t in choices)
            / mass
        )
        merged.append([*key, len(choices), agg(3) / len(panel.SEEDS), agg(1), agg(2)])
        totals[key[1]]["fullSubjects"] += int(
            all(x[3] == len(panel.SEEDS) for x in choices)
        )
        totals[key[1]]["partialSubjects"] += int(0 < agg(3) < len(panel.SEEDS))
    return (
        table(lines),
        table(merged),
        {
            "records": len(paired),
            "subjects": 29,
            "selections": 149,
            "plans": dict(totals),
            "pending": len(meta["pending"]),
            "pendingRoutes": meta["pendingRoutes"],
            "pendingSelections": sum(n for _, n in meta["pending"]),
        },
    )


def summarize(index, series):
    from .return_readings import comparison

    fixed = control(series, index["fixed"])
    details, actors, stats = roster(series, index["registry"], index["coverage"])
    deadlines = comparison(series, index["deadlines"])
    require(
        set(series)
        == {
            *pilot.ARMS,
            *["deadline-" + arm for arm in pilot.ARMS],
            *[p["edition"] for p in index["registry"]["packs"]],
        },
        "unexpected bundle",
    )
    report = {
        "implementation": {k: sha((HERE / k).read_bytes()) for k in FILES},
        "inputs": digest(index),
        "measurements": {k: digest(v) for k, v in series.items()},
        "rankEligible": False,
        "chapter": aid.chapter(),
        "pilot": fixed,
        "panel": stats,
        "clock": deadlines,
        "records": sum(len(v) for v in series.values()),
    }
    return {
        "summary.json": (
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode(),
        "options.csv": details,
        "subjects.csv": actors,
    }


def generate(day, work, cards, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "fresh external folder",
    )
    fixed = json.loads((day / "runs.json").read_bytes())
    registry = json.loads((work / "roster.json").read_bytes())
    late = json.loads((day / "deadlines.json").read_bytes())
    index = {
        "fixed": fixed,
        "registry": registry,
        "deadlines": late,
        "coverage": identify(cards, registry),
    }
    series = {}
    for name, origin in [("", fixed), ("deadline-", late)]:
        for role in pilot.ARMS:
            h = origin["arms"][role]
            key = h.get("edition", h.get("folder"))
            verify_bundle(day / key, key)
            series[name + role] = old.read(day / (name + role + ".jsonl"))
    for p in registry["packs"]:
        for k in ("native", "edition"):
            verify_bundle(work / p[k], p[k])
        h = p["edition"]
        series[h] = old.read(work / (h + ".jsonl"))
    files = summarize(index, series)
    records, bank = pack(series)
    for path, data in {
        **files,
        "inputs.json": encode(index),
        "episodes.jsonl": records,
        "facts.jsonl": bank,
    }.items():
        write(out / path, data)
    require(open_series(out) == series, "lossy archive")
    return json.loads(files["summary.json"])


def verify(folder=PUBLIC):
    series = open_series(folder)
    index = json.loads((folder / "inputs.json").read_bytes())
    data = summarize(index, series)
    require(
        all(v == (folder / f).read_bytes() for f, v in data.items()), "report changed"
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--generate", nargs=4, type=Path, metavar=("DAY", "GUEST", "CARDS", "OUT")
    )
    p.add_argument("--case")
    p.add_argument("--seed", type=int, default=pilot.SEEDS[0])
    args = p.parse_args()
    report = generate(*args.generate) if args.generate else verify()
    print(report["records"], report["panel"]["plans"])
    if args.case:
        data = open_series(PUBLIC)
        for arm in pilot.ARMS:
            (r,) = [
                r
                for r in data[arm]
                if r["seed"] == args.seed and r["label"] == args.case
            ]
            print(json.dumps(r, ensure_ascii=False))
