"""One non-scoring audit across the trail, station, cave and workshop."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import relief_cave_report as cave
from . import relief_dice_report as dice
from . import relief_results as census
from . import relief_road_report as road
from . import relief_scope as scope
from . import relief_shop_report as shop
from . import secure_history as earlier
from . import timely_report as previous
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "relief_sources.json"
OLD = earlier.DATA / "egress-20261219/order"
PLAIN = (
    "history",
    "road",
    "scope",
    "previous",
    "contacts",
    "shop",
    "changes",
    "cave",
    "caveContacts",
    "dice",
    "crossings",
    "early",
    "rescue",
)
RUNS = ("panels", "fight", "story", "ambush", "guard", "muster")


def verify():
    info = json.loads(PINS.read_bytes())
    for file, h in info["files"].items():
        require(sha((ROOT / file).read_bytes()) == h, "input changed " + file)
    for file, q, h in info["sources"]:
        require(digest(read(file, q)) == h, "source changed " + file + q)
    require(set(info["results"]) == set(RUNS), "changed panel")
    from .seagrow_rescue import rules

    rules()
    return info


def attacks(tables, events):
    traces = {(seed, n, m): arms for seed, batch in events for n, m, arms in batch}
    total = defaultdict(Counter)
    for a, b in zip(tables["attacks"][::2], tables["attacks"][1::2], strict=True):
        name = a["identity"]
        require(
            a["plan"] == "stay"
            and b["plan"] == "once"
            and all(a[t] == b[t] for t in ("seed", "identity", "mode", "helper", "patient", "turn")),
            "different patients",
        )
        x, y = traces.pop((a["seed"], name, a["mode"]))

        def picks(trail):
            return [e[4] for e in trail if e[2] == "attack" and e[3] == "marilith-a"]

        old, new = picks(x), picks(y)
        if name == "Ref" or "/" in name:
            continue
        d = total[a["sample"], a["mode"]]
        lost = a["owner"] != "marilith-a" and b["owner"] == "marilith-a"
        d.update(
            n=1,
            extra=int(lost),
            avoided=int(a["owner"] == "marilith-a" and b["owner"] != "marilith-a"),
            bothSeen=int(lost and a["helper"] in old and a["patient"] in new),
            targetBefore=int(a["patient"] in old),
            targetAfter=int(a["patient"] in new),
            helperBefore=int(a["helper"] in old),
            helperAfter=int(a["helper"] in new),
            rescuedByReturn=int(b["patientSafe"] and not a["patientSafe"] and b["home"]),
            rescuedAtStation=int(b["patientSafe"] and not a["patientSafe"] and b["joined"]),
        )
        if a["owner"] != b["owner"] or a["patientSafe"] != b["patientSafe"]:
            tables["focus"].append(
                {
                    "seed": a["seed"],
                    "identity": name,
                    "mode": a["mode"],
                    "helper": a["helper"],
                    "patient": a["patient"],
                    "before": "/".join(map(str, old)),
                    "after": "/".join(map(str, new)),
                    "firstDown": a["owner"],
                    "otherDown": b["owner"],
                    "safeBefore": a["patientSafe"],
                    "safeAfter": b["patientSafe"],
                }
            )
    require(not traces, "unlinked rescue")
    tables["changes"] = [{"sample": s, "mode": m, **v} for (s, m), v in sorted(total.items())]


def pending(tables, keys):
    data = previous.sample.archive()
    names = previous.sample.prior_day.FIELDS
    total = defaultdict(Counter)
    for (k, mode, b), raw in data.items():
        require(k in keys, "stale identity")
        d = total[mode, "subject" if k[0] != "Ref" else "reserve"]
        for j in range(0, len(raw), len(names)):
            v = dict(zip(names, raw[j : j + len(names)], strict=True))
            missing = 15 & ~(v["safe"] | v["dead"])
            d.update(n=1, station=v["dispatch"])
            if v["dispatch"]:
                continue
            d.update(
                safe=v["safe"].bit_count(),
                dead=v["dead"].bit_count(),
                unresolved=missing.bit_count(),
                stable=(missing & v["stable"]).bit_count(),
                dying=(missing & v["dying"]).bit_count(),
                inWindow=missing.bit_count() * int(bool(v["window"])),
                active=(missing & v["ready"]).bit_count(),
            )
    tables["early"] = [{"mode": m, "scope": k, **v} for (m, k), v in sorted(total.items())]


def shop_direction(tables):
    # Treat unresolved objectives as intervals. A lower bound alone cannot
    # tell whether a change in the gap reverses the change in the mean.
    keys = {(r["sample"], r["mode"], r["who"], r["plan"]): r for r in tables["shop"]}
    counts = Counter()
    for mode in ("square", "alternating"):
        for k in ("evade", "rear", "partner", "duo"):
            changes = []
            for sample in ("prior", "repeat"):

                def delta(w, s=sample, m=mode, p=k):
                    a, b = keys[s, m, w, "together"], keys[s, m, w, p]
                    return b["low"] - a["high"], b["high"] - a["low"]

                v, r = delta("Cleric"), delta("Ref")
                changes.append((v, r))
                tables["crossings"].append(
                    {
                        "sample": sample,
                        "plan": k,
                        "mode": mode,
                        "low": (v[0] - r[1]) / 128,
                        "high": (v[1] - r[0]) / 128,
                        "trend": classify(v, r),
                    }
                )
            shift = tuple(tuple(sum(x[i][j] for x in changes) for j in range(2)) for i in range(2))
            status = classify(*shift)
            if status.startswith("opposite"):
                tables["opposite"].append(
                    {
                        "study": "relief-workshop",
                        "identity": "Cleric",
                        "variant": "",
                        "mode": mode,
                        "prior": "together",
                        "plan": k,
                        "metric": "taskBounds",
                        "first": str(changes[0][0]),
                        "second": str(changes[1][0]),
                        "refFirst": str(changes[0][1]),
                        "refSecond": str(changes[1][1]),
                        "net": str((shift[0][0] - shift[1][1], shift[0][1] - shift[1][0])),
                        "label": status,
                        "both": int(all(classify(*c) == status for c in changes)),
                    }
                )
            counts[status] += 1
    tables["history"].append(
        {"scope": "relief-workshop", "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
    )


def report(work, control, paths, health, dest):
    require(not dest.exists() and not dest.resolve().is_relative_to(ROOT), "fresh scratch directory required")
    pins = verify()
    prior = previous.verify()

    def raw(root, name, expected):
        values = json.loads((root / name / "sums.json").read_bytes())
        require(digest(values) == expected[name], "changed replay " + name)
        return values

    controls = [raw(control, k, prior["runs"]) for k in ("replay", "fresh")]
    runs = {k: raw(work, k, pins["results"]) for k in RUNS}
    jobs, _, panels, _ = previous.sample.load(paths, health, "whole")
    _, baseline = previous.sample.base.trials.day.fields()
    require(set(panels) == {"square", "alternating"}, "incomplete comparison")
    keys = [k for k, _ in jobs]
    tables = defaultdict(list)
    with (OLD / "history.csv").open(encoding="utf-8-sig") as stream:
        tables["history"].extend(csv.DictReader(stream))
    start = len(tables["history"])
    tables["scope"] = list(scope.catalogue(pins["anchors"]))
    earlier.verify_files()
    tables["previous"] = list(scope.historical())
    pending(tables, keys)
    station = census.report(tables, runs["panels"], runs["fight"], runs["story"], controls, keys)
    attacks(tables, runs["story"])
    field = road.report(tables, runs["ambush"], runs["guard"], runs["fight"], runs["muster"])
    fungi = cave.report(work / "carry", tables)
    separate = dice.report(work / "carry", work / "rng", tables)
    forge = {
        s: shop.report(work / root, tables, sample=s)
        for root, s in (("foundry", "prior"), ("unseen", "repeat"))
    }
    require(
        fungi["readings"] == pins["cave"]
        and separate["steps"] == pins["dice"]
        and {k: r["inputs"] for k, r in forge.items()} == pins["workshop"],
        "changed measurement",
    )
    shop_direction(tables)
    entries = tables["history"][start:]
    opposite = tables["opposite"]
    require(sum(r["opposite-up"] + r["opposite-down"] for r in entries) == len(opposite), "missing reversal")
    rulers = [baseline, station["localGrid"], field["grid"], *(v["grid"] for v in forge.values())]
    primary = "alternating" if any(x["primary"] == "alternating" for x in rulers) else "square"
    require(not any("alternating" in r["quarantined"] for r in rulers), "invalid fallback")
    files = []
    dest.mkdir()
    for name, rows in sorted(tables.items()):
        require(rows and all(row.keys() == rows[0].keys() for row in rows), "columns changed " + name)
        files.append(save(dest, name, rows, compress=name not in PLAIN))
    info = {
        "rankEligible": False,
        "complete": False,
        "primary": primary,
        "source": sha(PINS.read_bytes()),
        "code": {
            p.name: sha(p.read_bytes())
            for p in sorted(HERE.glob("relief_*"))
            if p.suffix in {".py", ".inc", ".mjs"}
            and p.name not in ("relief_response.py", "relief_ledger.py")
        },
        "fields": census.run.FIELDS,
        "plans": census.station.PLANS,
        "station": station,
        "road": field,
        "cave": fungi,
        "keyed": separate,
        "workshop": forge,
        "grid": baseline,
        "reversalChecks": sum(r["n"] for r in entries),
        "opposite": len(opposite),
        "both": sum(r["both"] for r in opposite),
        "files": files,
    }
    (dest / "audit.json").write_text(json.dumps(info, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
    print(primary, info["reversalChecks"], len(opposite), info["both"], len(files))


if __name__ == "__main__":
    *paths, health, control, work, out = map(Path, sys.argv[1:])
    report(work, control, paths, health, out)
