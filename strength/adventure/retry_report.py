"""A retry is a present decision. Compare both commitments, not the better ending."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from . import grid_policy as grid
from . import recognition_report as match
from . import recognition_sources as controls
from . import retry_archive as archive
from . import retry_audit as audit
from . import retry_relay as relief
from . import retry_review as review
from . import retry_trials as run
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import encode

PUBLIC = run.PUBLIC
TAGS = (*run.TAGS, *("short-" + t for t in run.TAGS), "relay")


def geometric(mod, threshold, seconds, cap=None):
    """Homogeneous paid attempts only. Stop at the first qualifying face."""
    require(
        type(mod) is int
        and type(threshold) is int
        and type(seconds) is int
        and seconds > 0
        and (cap is None or type(cap) is int and cap > 0),
        "uncertain attempt",
    )
    faces = [n + mod for n in range(1, 21) if n + mod >= threshold]
    if not faces:
        return {
            "status": "impossible",
            "success": "0",
            "attempts": "0",
            "time": "0",
            "totals": {},
        }
    p = Fraction(len(faces), 20)
    hit = 1 if cap is None else 1 - (1 - p) ** cap
    return {
        "status": "bounded" if cap else "first",
        "success": str(hit),
        "attempts": str(hit / p),
        "time": str(seconds * hit / p),
        "totals": {str(n): str(Fraction(hit, len(faces))) for n in faces},
    }


def render(fetch, reading):
    run.prior.inputs.cache_clear()
    data = {}
    count = Counter()
    errors = {m: {s: [] for s in run.source.seeds()} for m in grid.MODES}

    def cases(label):
        files = fetch(label)
        require(not data.keys() & files.keys(), "duplicate pages")
        data.update(files)
        for k, j, r in archive.restore(files, label):
            count[label] += 1
            yield k, j, r

    ordinary = {}
    short = {}
    changed = {}
    falls = {}
    recovered = {}
    for tag in run.TAGS:
        for k, j, r in cases(tag):
            require(k not in ordinary, "duplicate ordinary case")
            try:
                ordinary[k] = audit.audit(k, j, r)
            except grid.RangeConflict as error:
                errors[k[0]][k[4]].append(str(error))
                ordinary[k] = None
            if run.requested(r):
                changed[k] = audit.prefix(tag, r)
            if tag in ("air", "moon") and relief.rescue.branch(r):
                falls[k] = audit.shore.flight(r)
    require(
        len(ordinary) == 3328
        and encode(sorted(changed)) == run.TRIGGERS.read_bytes()
        and encode(sorted(falls)) == relief.STARTS.read_bytes(),
        "coverage mismatch",
    )
    for tag in run.TAGS:
        for k, j, r in cases("short-" + tag):
            require(
                k not in short and k in changed and audit.prefix(tag, r) == changed[k],
                "different start before confirmation",
            )
            try:
                row = audit.audit(k, j, r, True)
                require(
                    row["end"] in ("first-hide-window", "not-hidden", "declined")
                    and not row["installed"]
                    and not row["reached"],
                    "short stop was not observed",
                )
                short[k] = row
            except grid.RangeConflict as error:
                errors[k[0]][k[4]].append(str(error))
                short[k] = None
    require(short.keys() == changed.keys(), "unpaired retry")
    for k, j, r in cases("relay"):
        require(falls.pop(k) == audit.shore.flight(r), "changed alarm before handoff")
        try:
            audit.shore.volley(k[0], j, r)
            who = audit.shore.transfer(k[0], r)
            recovered[k] = (
                who,
                int(r["carrierTest"]["installed"]),
                r["carrierTest"]["at"],
            )
        except grid.RangeConflict as error:
            errors[k[0]][k[4]].append(str(error))
    require(not falls, "unverified recovery")

    def inspect(m, k, failures):
        grid.consistent(not failures, str(failures))

    choice = grid.choose(errors, inspect)
    rows = []
    groups = defaultdict(list)
    for k, base in sorted(ordinary.items()):
        if k[0] in choice["quarantined"]:
            continue
        tag = k[-1]
        for mode in ("usual", "short"):
            active = mode == "usual" or k not in changed
            y = base if active else short[k]
            label = match.describe(k[:5])
            who, delivered, t = (
                recovered.get(k, ("", 0, None)) if active else ("", 0, None)
            )
            require(not (y["installed"] and delivered), "duplicated stone")
            item = {
                **label,
                "kind": tag,
                "mode": mode,
                **y,
                "fork": int(k in changed),
                "reused": int(mode == "short" and active),
                "recoveredBy": who,
                "relay": delivered,
                "afterRelay": delivered + y["installed"],
                "lastObserved": t if t is not None else y["observedAt"],
            }
            rows.append(item)
            label.pop("seed")
            key = tuple(label.values()) + (tag, mode)
            groups[key].append(item)
    table = []
    index = {}
    for k, series in sorted(groups.items()):
        require(
            len(series) == len({item["seed"] for item in series}) == 64,
            "incomplete openings",
        )
        totals = match.total(
            series,
            (
                "first",
                "reached",
                "extraSeconds",
                "installed",
                "relay",
                "afterRelay",
                "fork",
                "reused",
            ),
        )
        row = {
            **dict(
                zip(
                    ("grid", "team", "seat", "plan", "batch", "kind", "mode"),
                    k,
                    strict=True,
                )
            ),
            **totals,
            "n": len(series),
            "guideRepeat": sum(x["lead"] > 1 for x in series),
            "secondRepeat": sum(x["depart"] > 1 for x in series),
            "lockActions": sum(x["locks"] for x in series),
            "shortfall": sum(
                x["end"] in ("first-hide-window", "not-hidden", "declined")
                for x in series
            ),
        }
        index[k] = row
        table.append(row)
    for k, x in index.items():
        m, team, seat, _, batch, tag, mode = k
        key = (m, team, "Ref")
        ref = (
            [index[(*key, "owl", batch, "bard", mode)]]
            if team == "fixed"
            else [
                index[(*key, who, batch, "foot", mode)] for who in ("rogue", "cleric")
            ]
        )
        x.update({"vsBard": "", "vsGuide": "", "vsGuard": ""})
        if seat != "Ref":
            for a, b in zip(
                (["vsBard"] if team == "fixed" else ["vsGuide", "vsGuard"]),
                ref,
                strict=True,
            ):
                x[a] = x["afterRelay"] - b["afterRelay"]
    data["openings.csv"] = csv(rows)
    data["groups.csv"] = csv(table)
    data["chances.json"] = encode(
        {
            str(mod): {
                str(cap or "open"): geometric(mod, 15, 6, cap) for cap in (1, 2, None)
            }
            for mod in (2, 5, 7, 15, 17)
        }
    )
    local, sizes = review.prepare(reading)
    require(not data.keys() & local.keys(), "overlap")
    data.update(local)
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": choice,
            "runs": count,
            "field": sizes,
            "prior": sha((run.prior.PUBLIC / "summary.json").read_bytes()),
            "rules": match.chapter(),
            "code": {
                p.name: sha(p.read_bytes())
                for p in sorted(HERE.glob("retry_*"))
                if p.is_file()
            },
            "files": {n: sha(v) for n, v in data.items()},
        }
    )
    run.prior.inputs.cache_clear()
    return data


def verify(root=PUBLIC):
    data = render(
        lambda k: controls.signed(root, k), lambda name: (root / name).read_bytes()
    )
    require(
        data.keys() == {p.name for p in root.iterdir()}
        and all((root / k).read_bytes() == v for k, v in data.items()),
        "changed retry result",
    )
    return json.loads(data["summary.json"])


def generate(src, dst, packed=False):
    require(
        not dst.exists() and not dst.is_relative_to(ROOT),
        "choose a fresh external folder",
    )

    def fetch(tag):
        return (
            archive.ledger.read(src / (tag + "-packed"), tag)
            if packed
            else archive.pack(src / tag, tag)
        )

    data = render(fetch, lambda name: (src / review.SECTIONS[name]).read_bytes())
    for k, v in data.items():
        write(dst / k, v)
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--packed", action="store_true")
    args = p.parse_args()
    result = (
        generate(*(q.resolve() for q in args.generate), packed=args.packed)
        if args.generate
        else verify()
    )
    print(result["runs"], result["field"])
