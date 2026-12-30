"""Build and verify the public comparison. Does not write scores or mutate the bank."""

import json
import subprocess
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import priority_audit as a
from . import priority_balance as balance
from . import priority_stops as stops
from . import seagrow_exposure as fungi
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load
from .validation import digest, verify_bundle

PUBLIC = ROOT / "docs/work-notes/priorities-20261221"
HERE = Path(__file__).parent
read = a.j.parent.prior.data


def basis():
    sources = [
        HERE / ("priority_" + n)
        for n in ("audit.py", "balance.py", "stops.py", "runs.py", "report.py", "delivery.mjs")
    ]
    sources.extend(
        [
            a.j.PUBLIC / "sentry.json",
            a.j.PUBLIC / "evidence.json",
            HERE / "current_bank.py",
            HERE / "choice_balance.py",
            HERE / "seagrow_exposure.py",
            HERE / "plague.mjs",
            HERE / "plague_edition.py",
            HERE / "grid_policy.py",
        ]
    )
    return {p.name: sha(p.read_bytes()) for p in sources}


def mushroom():
    result = []
    for original, folder in enumerate((fungi.DATA, fungi.DATA / "repeat")):
        ref = json.loads((folder / "report.json").read_bytes())
        packet = fungi.load(folder / "trials.json.gz")
        require(
            not ref["rankEligible"]
            and not packet["rankEligible"]
            and packet["repeat"] == bool(original)
            and digest(packet) == ref["observations"],
            "unknown rescue comparison",
        )
        matches = fungi.compare(packet["rows"])
        for x in matches:
            if x["batch"] == 0:
                result.append(
                    {
                        "source": "repeat" if original else "archive",
                        **{
                            k: x[k]
                            for k in ("role", "mode", "n", "ref_n", "gift", "ref_gift", "confirmedGap")
                        },
                    }
                )
    return result


def logistics(bundle):
    verify_bundle(bundle, bundle.name)
    raw = subprocess.check_output(
        ["node", "--v8-pool-size=1", str(HERE / "priority_delivery.mjs"), str(bundle)], text=True
    )
    verify_bundle(bundle, bundle.name)
    rows = [json.loads(s) for s in raw.splitlines()]
    keys = list(
        product(
            ("near-line", "split-line"),
            ("reserve", "patients"),
            ("normal", "fast"),
            ("clinic", "granary", "split"),
        )
    )
    require(
        [tuple(r[k] for k in ("layout", "demand", "pace", "order")) for r in rows] == keys,
        "unequal logistics",
    )
    for r in rows:
        require(
            r["grade"] is False
            and r["start"] == 45000
            and (r["medAt"] is not None and r["medAt"] < 48600) == r["clinic"]
            and (r["grainAt"] < 55800) == r["grain"]
            and r["supply"] == max(r["clinic"], r["grain"]),
            "late receipt",
        )
    return rows


def switches(source, rows):
    # Outcome audit of disagreement. Membership is downstream of the seat
    # replacement. These subsets must never receive their own rank or weight.
    study = balance.index(rows, source)
    groups = {}
    for (lv, mode, _), b in study.items():
        px, py = (b[a.AUTONOMY, s]["plan"] for s in a.SIDES)
        for m in balance.STYLES:
            x, y = [b[m, s] for s in a.SIDES]
            key = (source, lv, mode, px, py, m)
            fields = ("cargo", "escort", "cargoUnknown", "open", "rescued8", "dead", "safe", "total")
            r = {"n": 1, "gap": x["total"] - y["total"]}
            for name, v in (("full", x), ("ref", y)):
                r.update({name + "_" + f: v[f] for f in fields})
            groups.setdefault(key, Counter()).update(r)
    labels = ("source", "level", "grid", "fullAction", "refAction", "model")
    return [{**dict(zip(labels, k, strict=True)), **groups[k]} for k in sorted(groups)]


def historical(points):
    base = {(r["grid"], r["level"], r["part"], r["model"]): r for r in read(a.j.PUBLIC / "paired.csv")}
    for x in points:
        if x["model"] == "equal":
            continue
        key = (x["grid"], str(x["level"]), {"all": "all", "first": "c", "second": "d"}[x["part"]], x["model"])
        old = base[key]
        require(
            int(old["n"]) == x["n"]
            and all(
                x[k] * x["n"] == 25 * int(old[name])
                for k, name in (("net", "totalNet"), ("low", "low"), ("high", "high"))
            ),
            "changed prior results",
        )


def tables(new, ends, primary):
    result = {}
    for tag, rows in (("archive", list(a.archived())), ("repeat", new)):
        analysis = balance.panels(tag, rows)
        if tag == "archive":
            historical(analysis["points"])
        analysis["decisions"] = switches(tag, rows)
        analysis["exposure"] = stops.partition(tag, rows, ends)
        for k, values in analysis.items():
            result.setdefault(k, []).extend(values)
    history = read(a.j.PUBLIC / "history.csv")
    # Previously compared deliver/pursue with regular in the first sample.
    # Count only the new comparisons, never sum the per-block tables again.
    for key in ("direction", "withOpen"):
        t = Counter(
            r[key]
            for r in result["changes"]
            if r["part"] == "all"
            and r["grid"] == primary
            and (r["source"] == "repeat" or r["after"] == "pursue")
        )
        history.append({"scope": "priority-" + key, "n": sum(t.values()), **{k: t[k] for k in LABELS}})
    result["history"] = history
    result["allocation"] = balance.allocation()
    require(result["allocation"] == balance.allocation("censer"), "unrelated slot moved")
    result["rescue"] = mushroom()
    return result


def report(checked, bundle, out):
    require(
        all(not d.resolve().is_relative_to(ROOT.resolve()) for d in (checked, bundle, out)), "external only"
    )
    prior = a.runs.gate.public()
    rows = []
    masks = {}
    raw = {}
    for side in a.SIDES:
        x = load(checked, side)
        require(x["parent"] == digest(prior) and x["side"] == side, "wrong cohort")
        rows.extend(x["rows"])
        masks.update(x["grids"])
        raw.update(x["raw"])
    primary = a.j.parent.prior.primary(prior, masks)
    stops_by_hash = load(checked, "stops")
    outputs = tables(rows, stops_by_hash, primary)
    outputs["supply"] = logistics(bundle)
    outputs["repeat"] = rows
    outputs["stops"] = [{"execution": k, **v} for k, v in sorted(stops_by_hash.items())]
    out.mkdir(parents=True, exist_ok=True)
    files = [save(out, k, v, compress=k in ("repeat", "stops")) for k, v in outputs.items()]
    doc = {
        "rankEligible": False,
        "scoresWritten": False,
        "basis": basis(),
        "geometry": masks,
        "primary": primary,
        "raw": raw,
        "supplyProgram": bundle.name,
        "files": files,
        "orders": list(a.runs.ORDERS),
        "blocks": a.runs.BLOCKS,
        "size": a.runs.SIZE,
    }
    (out / "evidence.json").write_text(json.dumps(doc, sort_keys=True, indent=2) + "\n")
    public(out)
    print(primary, [(f, n) for f, n, _ in files], flush=True)


def public(out=PUBLIC):
    prior = a.runs.gate.public()
    meta = json.loads((out / "evidence.json").read_bytes())
    masks = meta["geometry"]
    require(
        meta["rankEligible"] is False
        and meta["scoresWritten"] is False
        and meta["basis"] == basis()
        and meta["orders"] == list(a.runs.ORDERS)
        and meta["size"] == a.runs.SIZE
        and meta["blocks"] == {k: list(v) for k, v in a.runs.BLOCKS.items()}
        and set(masks) == {k + "-" + s for k in (*a.runs.ORDERS, "regroup") for s in a.SIDES}
        and set(meta["raw"]) == set(masks) | {"probe-" + s for s in a.SIDES}
        and all(meta["raw"][k + "-" + s][0] == 1024 for k in (*a.runs.ORDERS, "probe") for s in a.SIDES)
        and meta["primary"] == a.j.parent.prior.primary(prior, masks),
        "invalid comparison",
    )
    expected = {
        "teams.csv": 144,
        "points.csv": 96,
        "changes.csv": 72,
        "sensitivity.csv": 24,
        "allocation.csv": 53,
        "history.csv": len(read(a.j.PUBLIC / "history.csv")) + 2,
        "supply.csv": 24,
        "rescue.csv": 16,
        "repeat.csv.gz": 6144 + sum(meta["raw"]["regroup-" + s][0] for s in a.SIDES),
        "decisions.csv": None,
        "exposure.csv": None,
        "stops.csv.gz": None,
    }
    require(
        len(meta["files"]) == len(expected) and {f for f, _, _ in meta["files"]} == set(expected),
        "missing proof",
    )
    for f, n, h in meta["files"]:
        require(
            n > 0
            and expected[f] in (None, n)
            and sha((out / f).read_bytes()) == h
            and len(read(out / f)) == n,
            "invalid evidence: " + f,
        )
    return meta


if __name__ == "__main__":
    report(*(Path(k) for k in sys.argv[1:]))
