"""Release matched 1A observations only, never an entry in an official score vector."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import convoy_balance as balance
from . import convoy_changes as change
from . import convoy_check as check
from . import convoy_control as control
from . import convoy_inputs as info
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load
from .validation import verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/convoy-20261221"
read = info.prior.read


def references():
    sources = [
        HERE / ("convoy_" + k + ".py")
        for k in (
            "audit",
            "balance",
            "changes",
            "check",
            "control",
            "edition",
            "follow",
            "inputs",
            "policy",
            "report",
        )
    ]
    sources.extend(
        HERE / k
        for k in (
            "convoy_runs.py",
            "convoy_proof.js.inc",
            "convoy_dispatch.js.inc",
            "wagon_sources.json",
            "junction_sources.json",
            "grid_policy.py",
            "priority_balance.py",
            "captive_audit.py",
            "well_audit.py",
        )
    )
    sources.extend([info.prior.PUBLIC / "evidence.json", info.prior.PUBLIC / "driver.json"])
    return {p.name: sha(p.read_bytes()) for p in sources}


def profiles(old):
    return [
        {"level": lv, "side": side, "member": k, **row}
        for lv, side in product((1, 2), info.SIDES)
        for k, row in info.sheet(old / "clock", lv, side).items()
    ]


def inputs(routes, verified):
    codes = load(routes, "links")
    for code in codes.values():
        verify_bundle(routes / "programs" / code, code)
    expected = check.inventory()
    masks = {}
    raw = {}
    observed = []
    for coords in check.cells():
        key = check.name(*coords)
        d = load(verified, key)
        require(
            d["verifiers"] == expected
            and d["programs"] == codes
            and d["archive"] == sha((routes / (key + ".gz")).read_bytes())
            and d["raw"][0] == len(d["rows"]) == 512,
            "unverified or outdated role",
        )
        masks[key] = d["grid"]
        raw[key] = d["raw"]
        observed.extend(d["rows"])
    return masks, raw, codes, observed


def bookends(book):
    # Coverage only. Classify the consequences of stopping without completing
    # a second goal. Do not turn a waking character into a rescue.
    groups = {}
    for (src, level, mode, seed, side), row in book.items():
        for style in ("regular", "window", "injury", "capacity", "cautious", *info.PEOPLE):
            x = row[style]
            if x["plan"] not in info.PEOPLE:
                continue
            k = (src, level, mode, side, style, x["reason"])
            tally = groups.setdefault(k, Counter())
            tally.update(
                {
                    "n": 1,
                    "home": x["escort"],
                    "pending": x["open"],
                    "safe": x["safe"] - 1,
                    "deaths": x["dead"],
                    "unlocated": x["unknown"],
                    "noActor": int(x["atStop"] == 0),
                    "laterPositive": int(x["atStop"] == 0 and x["remaining"] > 0),
                    "day2": x["day2"],
                    "atGate": x["h6"],
                    "deal": x["parley"],
                    "chamber": x["h8"],
                    "before8": x["rescued8"],
                    "allThreeGone": int(x["dead"] == 3),
                    "driveOnly": int(x["safe"] == 1),
                    "pitZero": x["pitZero"],
                }
            )
    labels = ("source", "level", "grid", "side", "model", "reason")
    return [{**dict(zip(labels, k, strict=True)), **groups[k]} for k in sorted(groups)]


def tables(observed, decisions, originals, primary):
    states = {balance.identity(v): v for v in originals}
    require(
        len(observed) == 16384 and len(decisions) == len(originals) == len(states) == 4096, "missing role"
    )
    book = balance.index(observed, decisions)
    out = balance.summarize(book, states)
    out.update(change.build(book, states))
    out["endpoints"] = bookends(book)
    out["portions"] = change.portions(book)
    history = read(info.prior.PUBLIC / "history.csv")
    for field in ("direction", "withOpen"):
        counts = Counter(r[field] for r in out["changes"] if r["part"] == "all" and r["grid"] == primary)
        history.append(
            {"scope": "convoy-" + field, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
        )
    out["history"] = history
    return out


def release(routes, verified, old, new, solo, people, out):
    require(
        all(
            not x.resolve().is_relative_to(ROOT.resolve())
            for x in (routes, verified, old, new, solo, people, out)
        ),
        "external evidence only",
    )
    prior = info.prior.public()
    decisions = info.build(old, new)
    unchanged = control.check(old / "clock", new / "hold", routes, solo, 1)
    original = [x for s in info.SIDES for x in load(people, s)]
    masks, raw, codes, observed = inputs(routes, verified)
    primary = info.j.parent.prior.primary(prior, masks)
    output = tables(observed, decisions, original, primary)
    output.update(profiles=profiles(old), observations=observed, decisions=decisions, original=original)
    out.mkdir(exist_ok=True, parents=True)
    meta = {
        "scoresWritten": False,
        "rankEligible": False,
        "primary": primary,
        "geometry": masks,
        "models": list(balance.STYLES),
        "programs": codes,
        "raw": raw,
        "jointControl": unchanged,
        "basis": references(),
        "files": [
            save(out, k, v, compress=k in ("observations", "decisions", "original", "windows"))
            for k, v in output.items()
        ],
    }
    (out / "evidence.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(out)
    print(primary, [(f, n) for f, n, h in meta["files"]])


def public(folder=PUBLIC):
    prior = info.prior.public()
    meta = json.loads((folder / "evidence.json").read_bytes())
    lengths = {
        "teams.csv": 48 * len(balance.STYLES),
        "paired.csv": 24 * len(balance.STYLES),
        "changes.csv": 24 * len(balance.PAIRS),
        "branches.csv": 288,
        "roles.csv": 24,
        "decisions.csv.gz": 4096,
        "original.csv.gz": 4096,
        "observations.csv.gz": 16384,
        "profiles.csv": 16,
        "assignments.csv": 64,
        "transitions.csv": None,
        "portions.csv": None,
        "endpoints.csv": None,
        "windows.csv.gz": None,
        "history.csv": len(read(info.prior.PUBLIC / "history.csv")) + 2,
    }
    expected = {check.name(*c) for c in check.cells()}
    require(
        len(meta["files"]) == len(lengths)
        and set(lengths) == {r[0] for r in meta["files"]}
        and meta["basis"] == references()
        and set(meta["geometry"]) == set(meta["raw"]) == expected
        and meta["models"] == list(balance.STYLES)
        and meta["rankEligible"] is False
        and meta["scoresWritten"] is False
        and meta["primary"] == info.j.parent.prior.primary(prior, meta["geometry"])
        and all(meta["jointControl"][k][0] == 64 for k in info.SIDES)
        and all(n == 512 for n, _ in meta["raw"].values()),
        "failed assignment verification",
    )
    for f, n, h in meta["files"]:
        require(
            n > 0
            and lengths[f] in (None, n)
            and sha((folder / f).read_bytes()) == h
            and len(read(folder / f)) == n,
            "changed evidence " + f,
        )
    return meta


if __name__ == "__main__":
    release(*(Path(k) for k in sys.argv[1:]))
