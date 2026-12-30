"""A sensitivity study for what happens to civilians after reaching the South marker."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import care_request_report as parent
from . import long_road_trials as trial
from . import slot_evidence, slot_excavation
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/long-road-20261223"
HERE = Path(__file__).parent


def pins():
    return {
        file.relative_to(ROOT).as_posix(): sha(file.read_bytes())
        for file in (
            HERE / "long_road_trials.py",
            Path(__file__),
            parent.PUBLIC / "evidence.json",
        )
    }


def check(q, arm, row):
    slot_evidence.verify_cost(q, "spend", row)
    slot_excavation.verify(q["mode"], row)
    slot_evidence.town.archive.verify_words(q, "separate", row["words"])
    states, results = slot_evidence.outcome(q, row)
    events = row["spells"]["events"]
    require(arm == "south" or not events, "different control")
    subjects = []
    for id, time, place, hp, stable, burning, status in slot_evidence.town.census(row):
        logs = [e for e in row["exitLog"] if e["id"] == id]
        arrived = [e for e in logs if e["action"] == "civilian-arrived"]
        require(
            [e["at"] for e in arrived] == ([] if time is None else [time]),
            "lost arrival",
        )
        alive = bool(arrived and arrived[0]["alive"])
        harmed = [
            v
            for v in logs
            if time is not None
            and v["at"] > time
            and v["action"] == "damage"
            and v["amount"]
        ]
        chosen = [v for v in events if v["id"] == id and v["action"] == "go-on"]
        steps = [v for v in events if v["id"] == id and v["action"] == "retreat-step"]
        require(len(chosen) <= 1 and bool(steps) == bool(chosen), "extra flight")
        if chosen:
            t = chosen[0]
            require(
                time is not None
                and t["at"] > time
                and t["seen"]
                and all(feet <= 120 for _, feet in t["seen"])
                and t["goal"] == [t["start"][0], t["start"][1] - 120],
                "unearned departure",
            )
            for w in steps:
                require(
                    w["at"] >= t["at"]
                    and w["goal"] == t["goal"]
                    and w["before"][1] > t["goal"][1]
                    and w["budget"] <= (30 if w["close"] else 60),
                    "different move",
                )
                paid = [
                    m
                    for r in row["turnLedger"][-1]["turns"]
                    if r["rd"] == w["rd"] and r["seat"] == w["seat"]
                    for m in r["actions"]
                ]
                require(
                    [id, "Disengage" if w["close"] else "Dash"] in paid, "free escape"
                )
        subjects.append(
            {
                "who": id,
                "at": time if time is not None else "",
                "alive": int(alive),
                "hp": hp,
                "stable": stable,
                "burning": burning,
                "status": status,
                "afterDeath": int(alive and status == "D"),
                "afterDamage": int(bool(harmed)),
                "hitAt": harmed[0]["at"] if harmed else "",
                "cause": harmed[0]["cause"] if harmed else "",
                "moved": int(bool(steps)),
                "escaped": int(
                    bool(chosen and steps[-1]["after"][1] <= chosen[0]["goal"][1])
                ),
                "route": json.dumps(
                    chosen + steps, sort_keys=True, separators=(",", ":")
                ),
            }
        )
    return subjects, results | slot_evidence.life(states, 1)


def group(records):
    data = defaultdict(Counter)
    names = (
        "arrived",
        "alive",
        "afterDeath",
        "afterDamage",
        "moved",
        "escapedSouth",
        "residentAlive",
        "residentDeaths",
        "kept",
        "escaped",
        "safe",
        "dead",
        "unknown",
        "gap",
    )
    for v in records:
        for p in ("all", v["part"]):
            b = data[v["grid"], p, v["side"], v["trial"]]
            b["n"] += 1
            b.update({k: int(v[k]) for k in names})
    require(
        len(data) == 24
        and all(x["n"] == (48 if k[1] == "all" else 24) for k, x in data.items()),
        "incomplete evacuation",
    )
    return [
        {
            "grid": g,
            "part": p,
            "side": s,
            "trial": a,
            "n": v["n"],
            **{k: v[k] for k in names},
        }
        for (g, p, s, a), v in sorted(data.items())
    ]


def verify(root=PUBLIC):
    h = json.loads((root / "evidence.json").read_bytes())
    base = parent.verified()
    require(
        h["files"] == pins()
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["primary"]
        == (
            "alternating"
            if "alternating" in (base["primary"], h["geometry"]["primary"])
            else "square"
        )
        and not set(h["geometry"]["quarantined"]) - {"square"},
        "different reference",
    )
    require(
        len(h["tables"]) == 3
        and {k: n for k, n, _ in h["tables"]}
        == {"town.csv": 384, "residents.csv.gz": 3072, "totals.csv": 24},
        "different count",
    )
    for f, n, signature in h["tables"]:
        require(
            sha((root / f).read_bytes()) == signature
            and len(parent.captive_report.data(root / f)) == n,
            "changed movements",
        )
    return h


def emit(source, prior, work, out, partial=False):
    require(
        all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (source, prior, work, out)
        ),
        "external only",
    )
    original = parent.rows("streetCases")
    marks = {
        (v["grid"], v["seed"], v["side"]): v["before"]
        for v in original
        if v["trial"] == "same"
    }
    records = []
    people = []
    geo = []
    for q, folder, old, f in trial.cases(source, prior, work):
        if partial and not f.exists():
            continue
        side = "ref" if q["control"] else "party"
        packet = json.loads(gzip.decompress(f.read_bytes()))
        require(
            not packet["rankEligible"]
            and packet["input"] == q
            and set(packet["choices"]) == {"south", "same"},
            "changed party",
        )
        plans = packet["choices"]
        require(
            marks[q["mode"], str(q["seed"]), side] == digest(old)
            and all(old[k] == plans["same"][k] for k in old)
            and plans["same"]["prefix"] == plans["south"]["prefix"],
            "early divergence",
        )
        for a, x in plans.items():
            actors, facts = check(q, a, x)
            common = {
                "seed": q["seed"],
                "grid": q["mode"],
                "part": q["block"],
                "side": side,
                "trial": a,
            }
            people.extend(common | v for v in actors)
            counts = {
                k: sum(t[k] for t in actors)
                for k in ("alive", "afterDeath", "afterDamage", "moved")
            }
            counts["escapedSouth"] = sum(t["escaped"] for t in actors)
            records.append(
                common
                | counts
                | facts
                | {"program": folder.name, "prefix": x["prefix"], "stamp": digest(x)}
            )
            geo.append({"input": q, "arm": a, "observation": x})
    if partial:
        print(len(records))
        return
    decision = slot_evidence.grid(geo)
    out.mkdir(parents=True)
    base = parent.verified()
    h = {
        "files": pins(),
        "scoresWritten": False,
        "rankEligible": False,
        "geometry": decision,
        "primary": "alternating"
        if "alternating" in (base["primary"], decision["primary"])
        else "square",
        "tables": [
            save(out, "town", records),
            save(out, "residents", people, compress=True),
            save(out, "totals", group(records)),
        ],
    }
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verify(out)
    print(h["primary"], len(records))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:5]), partial="partial" in sys.argv)
