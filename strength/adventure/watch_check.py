"""Follow-up on previously unseen openings. The two strategies share a 26-trio prefix."""

import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as tab
from . import watch_cycle as study
from . import watch_report as report
from .chain_catalog import require
from .live_pilot import sha
from .validation import digest

HASH = "88e0a82fbed0123fa02d97281405f7970c164ca3c4e7ed712fa6b241b434c7ff"
TAGS = ("cycle", "repeat")
SUBJECTS = study.teams.OPTIONS
METRICS = ("trail", "continued", "court", "roof", "opened", "patrolLoss")
ORDER_NAMES = ("alone", "screen", "assist")


def read(opening):
    path, choices = opening
    road = dict(zip(study.EVENTS, path, strict=True))
    require(
        road["trail"] == sum(road[k] for k in ("continued", "split", "noWalker", "noWalk"))
        and bool(choices) == bool(road["continued"]),
        "unmatched traveller",
    )
    v = {}
    for i, name in enumerate(ORDER_NAMES):
        result = Counter(road)
        result["n"] = 1
        if choices:
            require(len(choices) == 3, "missing relay")
            station = dict(zip(study.COUNTS, choices[i], strict=True))
            require(
                1 >= station["court"] >= station["roof"] >= station["opened"] >= 0
                and 0 <= station["patrolLoss"] <= station["sent"] <= 3
                and 0 <= station["dead"] <= 4,
                "invalid encounter",
            )
            result["roadDeaths"] = result.pop("dead")
            result.update(station)
            result["onlyHere"] += station["opened"] > choices[0][study.COUNTS.index("opened")]
            result["onlyAlone"] += station["opened"] < choices[0][study.COUNTS.index("opened")]
        else:
            result["roadDeaths"] = result.pop("dead")
        v[name] = result
    return v


def summarize(records, modes):
    plans = {p[0]: p[1:] for b in study.BATCHES for p in study.schedule(b)}
    matrix = defaultdict(Counter)
    differences = defaultdict(Counter)
    for seed, order, a, b, raw in records:
        require(
            seed in plans
            and (tuple(order), tuple(a), tuple(b)) == plans.pop(seed)
            and set(raw) == {m + "/" + k for m, k in product(modes, TAGS)},
            "unregistered comparison",
        )
        for mode in modes:
            if a == b:
                require(raw[mode + "/cycle"] == raw[mode + "/repeat"], "opening diverged")
            sims = {}
            for tag in TAGS:
                sims[tag] = {k: read(r) for k, r in zip(SUBJECTS, raw[mode + "/" + tag], strict=True)}
                for k, v in sims[tag].items():
                    for role, entry in v.items():
                        matrix[mode, tag, role, seed // 10000, k].update(entry)
            for role, h in product(ORDER_NAMES, METRICS):
                effects = []
                for who in SUBJECTS:
                    diff = sims["repeat"][who][role][h] - sims["cycle"][who][role][h]
                    effects.append(diff)
                for n, who in enumerate((*SUBJECTS[1:], "average"), 1):
                    totals = differences[mode, role, h, who]
                    shift = effects[n] if who != "average" else sum(effects[1:]) / 13
                    delta = shift - effects[0]
                    totals.update(n=1, change=shift, ref=effects[0], net=delta, squared=delta * delta)
    require(not plans, "missing block")
    counted = []
    for (mode, tag, role, b, who), r in sorted(matrix.items()):
        require(r["n"] == 286, "unequal budget")
        ref = matrix[mode, tag, role, b, "Ref"]
        counted.append(
            {
                "mode": mode,
                "sample": tag,
                "response": role,
                "batch": b,
                "subject": who,
                **{
                    k: r[k]
                    for k in (
                        "n",
                        "trail",
                        "continued",
                        "split",
                        "noWalker",
                        "noWalk",
                        "roadDeaths",
                        "trailWindow",
                        "court",
                        "roof",
                        "opened",
                        "sent",
                        "patrolLoss",
                        "dead",
                        "window",
                        "late",
                        "onlyHere",
                        "onlyAlone",
                    )
                },
                **{h + "Net": r[h] - ref[h] for h in METRICS},
            }
        )
    contrast = []
    for (mode, role, h, who), v in sorted(differences.items()):
        mixed = v["change"]
        control = v["ref"]
        contrast.append(
            {
                "mode": mode,
                "response": role,
                "metric": h,
                "subject": who,
                "n": v["n"],
                "change": round(mixed, 6),
                "reference": control,
                "effectPer100": report.pp(v["net"], v["n"]),
                "pairedSE": report.err(v["net"], v["squared"], v["n"]),
                "direction": report.label(mixed, control),
            }
        )
    summary = []
    for mode, tag, role in product(modes, TAGS, ORDER_NAMES):
        main = Counter()
        ref = Counter()
        for (m, t, r, b, k), v in matrix.items():
            if (m, t, r) == (mode, tag, role):
                (ref if k == "Ref" else main).update(v)
        summary.append(
            {
                "mode": mode,
                "sample": tag,
                "response": role,
                **{
                    k: main[k]
                    for k in (
                        "n",
                        "trail",
                        "continued",
                        "court",
                        "roof",
                        "opened",
                        "sent",
                        "patrolLoss",
                        "dead",
                        "window",
                        "late",
                        "onlyHere",
                        "onlyAlone",
                    )
                },
                "ref": ref["opened"],
                "refN": ref["n"],
                "netPP": report.pp(main["opened"] - 13 * ref["opened"], main["n"]),
            }
        )
    return {
        "check-counts": counted,
        "check-pairs": contrast,
        "confirmation": summary,
        "rotation": [
            {
                "batch": b,
                "order": j + 1,
                "teammates": "/".join(crew),
                "repeated": "/".join(fixed),
                "seats": "".join(map(str, seats)),
            }
            for b in study.BATCHES
            for j, (_, seats, crew, fixed) in enumerate(study.schedule(b))
        ],
    }


def build(source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external directory")
    report.verify()
    data = json.loads((source / "sums.json").read_bytes())
    require(digest(data) == HASH, "changed confirmation")
    maps, pick = study.day.fields()
    rows = summarize(data, maps)
    out.mkdir()
    files = [tab.save(out, k, v, compress=k.startswith("check-")) for k, v in rows.items()]
    result = {
        "rankEligible": False,
        "batches": study.BATCHES,
        "selection": pick,
        "files": files,
        "verified": HASH,
        "program": {
            f: sha((report.HERE / f).read_bytes())
            for f in ("watch_cycle.py", "watch_check.py", "watch_report.py")
        },
    }
    (out / "check.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return [row[:2] for row in files]


if __name__ == "__main__":
    print(build(*map(Path, sys.argv[1:])))
