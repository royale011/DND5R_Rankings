"""Retain all starts, spell costs and unresolved endings when comparing the two seats."""

import csv
import gzip
import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import captive_audit as audit
from . import captive_runs as trial
from . import grid_policy as grid
from . import well_home as home
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

PUBLIC = ROOT / "docs/work-notes/captive-20261221"
HERE = Path(__file__).parent
NUMBERS = (
    *audit.MEASURES,
    "delivered",
    "open",
    "safe",
    "seatSafe",
    "otherSafe",
    "dead",
    "missing",
    "slots",
    "contact",
    "feather",
)
METRICS = (
    "roadWin",
    "ko",
    "custody",
    "informed",
    "agreed",
    "crossed",
    "bolted",
    "pit",
    "delivered",
    "open",
    "dead",
    "safe",
    "seatSafe",
    "otherSafe",
    "missing",
)
PAIRS = (
    ("blunt", "ordinary"),
    ("blunt", "adapt"),
    ("adapt", "ordinary"),
    ("ordinary", "close"),
    ("ordinary", "able"),
    ("clear", "ordinary"),
    ("unguided", "ordinary"),
    ("silent", "ordinary"),
)


def data(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def basis():
    return {
        p.name: sha(p.read_bytes())
        for p in (
            home.main.PUBLIC / "home.json",
            HERE / "captive_edition.py",
            HERE / "captive_runs.py",
            HERE / "captive_audit.py",
            HERE / "captive_rules.mjs",
            HERE / "captive_sources.json",
            Path(__file__),
            *(HERE / f"captive_{k}.js.inc" for k in ("attack", "choice", "talk", "trail", "receipt")),
        )
    }


def common(x, y, arm):
    # World state only up to the decision to change. In particular, the
    # first blow is observed before knowledge, a bribe or its saving throw.
    a, b = x["checkpoint"], y["checkpoint"]
    if arm in ("unguided", "clear", "silent"):
        require(
            all(a[k] == b[k] for k in ("capture", "flight", "clear", "bolted", "tracks", "guard") if k in a),
            "opening contamination",
        )
        if arm != "silent":
            require(
                all(a.get(k) == b.get(k) for k in ("location", "escort", "guidance", "help", "awake")),
                "future hazard affects request",
            )
    if arm in ("able", "blunt"):
        t = a["capture"]
        if arm == "able":
            require(b["capture"] == t, "future morale changes knockout")
        if arm == "blunt":
            require(
                not b["capture"]
                and [t[k] for k in ("at", "by", "weapon", "target", "hpBefore", "amount")] + [0]
                in b["finishes"],
                "weapon or attack order changed",
            )
    if arm == "unguided":
        require(a["ready"] == b["ready"] and a["blade"] == b["blade"], "different supplies")


def time_pair(unguided, silent):
    # Both groups search on foot. Asking for information can change elapsed
    # time. Match rolls only at the same location for the same intervention.
    a, b = unguided["checkpoint"], silent["checkpoint"]
    left, right = (home.geo.care_dice(x) for x in (unguided, silent))
    joint = left.keys() & right.keys()
    require(all(left[k] == right[k] for k in joint), "changed check after waiting")
    return {
        "bothAtH6": int(a["openH6"] and b["openH6"]),
        "elapsedChanged": int(a["entered"] != b["entered"]),
        "sameArrival": int(a.get("arrival", {}).get("body") == b.get("arrival", {}).get("body")),
        "sameCombat": int(unguided["combat"] == silent["combat"]),
        "jointChecks": len(joint),
        "differentFaces": sum(left[k] != right[k] for k in joint),
        "differentDeaths": int([r[2] for r in unguided["remaining"]] != [r[2] for r in silent["remaining"]]),
        "differentDelivery": int(unguided["delivered"] != silent["delivered"]),
    }


def reports(original, work):
    prior = home.public()
    codes = load(work, "links")
    require(
        load(original, "links") == prior["programs"] and codes.keys() == prior["programs"].keys(),
        "unknown program",
    )
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for k, p in prior["programs"].items():
            verify_bundle(work / "programs" / codes[k], codes[k])
            require(
                trial.ed.build(Path(tmp), original / "programs" / p).name == codes[k], "unsealed intervention"
            )
    result = []
    clocks = []
    draws = {}
    checks = {name: {k: {} for k in grid.MODES} for name in trial.BASIC}
    # Selective replay is by trigger, never by end score. Independently
    # recompute every action for an executed case and re-use its receipt only
    # when the branch is unreachable. Keep the selected source in the ledger.
    for side in trial.SIDES:
        parents = {}
        summaries = {}
        for arm in trial.BASIC:
            raw = load(work, arm + "-" + side)
            draws[arm + "-" + side] = [len(raw), digest(raw)]
            prev = trial.POLICIES[arm][0]
            baseline = parents.get(prev)
            rows = trial.combine(side, arm, baseline, raw)
            if arm in ("ordinary", "blunt"):
                parents[arm] = rows
            totals = {}
            for key, x in rows.items():
                level, seed, mode = key
                if x["q"]["captive"] == trial.expand(arm):
                    if prev:
                        common(baseline[key], x, arm)
                    row = audit.inspect(x, side, arm)
                    row.update(source=arm)
                    checks[arm][mode][(side, level, seed)] = x
                else:
                    require(prev and not trial.trigger(arm, x), "unproved reuse")
                    row = {**summaries[prev][key], "arm": arm}
                    checks[arm][mode][(side, level, seed)] = None
                totals[key] = row
                result.append(row)
            if arm == "unguided":
                on_foot = rows
            if arm == "silent":
                for level, mode in product((1, 2), grid.MODES):
                    total = Counter()
                    for key, x in rows.items():
                        if (key[0], key[2]) == (level, mode):
                            total.update(time_pair(on_foot[key], x))
                    clocks.append({"side": side, "level": level, "grid": mode, **total})
                del on_foot
            summaries[arm] = totals
            print(side, arm, len(raw), flush=True)

    def inspect(mode, key, x):
        if x is not None:
            audit.geometry(mode, key, x)

    decisions = {arm: grid.choose(group, inspect) for arm, group in checks.items()}
    return (
        result,
        clocks,
        {
            "programs": codes,
            "executed": sum(n for n, _ in draws.values()),
            "inputs": draws,
            "geometry": decisions,
            "primary": primary(prior, decisions),
        },
    )


def primary(prior, decisions):
    return (
        "alternating"
        if prior["primary"] == "alternating"
        or any(item["primary"] == "alternating" for item in decisions.values())
        else "square"
    )


def summarize(rows, arms=trial.BASIC, contrasts=PAIRS):
    table = {}
    for row in rows:
        key = row["grid"], row["level"], row["arm"], row["side"]
        group = table.setdefault(key, {})
        require(row["seed"] not in group, "duplicate seed")
        group[row["seed"]] = row
    totals, paired, effects = [], [], []
    for mode, level, part in product(grid.MODES, (1, 2), ("all", "c", "d")):
        seeds = {
            s for s, l in trial.ed.grid.panel.batches() if l == level and part in ("all", home.main.panel(s))
        }
        base = {"grid": mode, "level": level, "part": part, "n": len(seeds)}
        stats = {}

        def group(arm, side, mode=mode, level=level, seeds=seeds):
            return [table[mode, level, arm, side][i] for i in sorted(seeds)]

        for arm in arms:
            for side in trial.SIDES:
                block = group(arm, side)
                summary = {k: sum(v[k] for v in block) for k in NUMBERS}
                require(
                    summary["open"] + summary["delivered"] <= len(block)
                    and summary["safe"] + summary["dead"] + summary["missing"] == 4 * len(block)
                    and summary["ko"] == summary["rogueKO"] + summary["refKO"]
                    and summary["custody"] <= summary["ko"]
                    and summary["informed"] + summary["leadOnly"] == summary["agreed"] + summary["infoOnly"],
                    "lost outcome",
                )
                totals.append({**base, "arm": arm, "side": side, **summary})
                stats[arm, side] = summary
            a, b = (stats[arm, s] for s in trial.SIDES)
            row = {**base, "arm": arm}
            for k in METRICS:
                row[k + "Full"], row[k + "Ref"], row[k + "Net"] = a[k], b[k], a[k] - b[k]
            pairs = list(zip(group(arm, "full"), group(arm, "ref"), strict=True))
            row["gain"] = sum(x["delivered"] > y["delivered"] for x, y in pairs)
            row["loss"] = sum(x["delivered"] < y["delivered"] for x, y in pairs)
            require(row["gain"] - row["loss"] == row["deliveredNet"], "lost pairing")
            row.update(low=row["deliveredNet"] - b["open"], high=row["deliveredNet"] + a["open"])
            paired.append(row)
        for start, stop in contrasts:
            row = {**base, "before": start, "after": stop}
            bounds = []
            for side in trial.SIDES:
                a, b = stats[start, side], stats[stop, side]
                delta = b["delivered"] - a["delivered"]
                row[side] = delta
                match = list(zip(group(start, side), group(stop, side), strict=True))
                row[side + "Up"] = sum(x["delivered"] < y["delivered"] for x, y in match)
                row[side + "Down"] = sum(x["delivered"] > y["delivered"] for x, y in match)
                row[side + "Shared"] = sum(x["witness"] == y["witness"] for x, y in match)
                for k in METRICS:
                    row[side + k] = b[k] - a[k]
                # Shared actual endings in skipped cases cannot take opposite values.
                bounds.append(
                    (
                        delta - sum(x["open"] for x, y in match if x["witness"] != y["witness"]),
                        delta + sum(y["open"] for x, y in match if x["witness"] != y["witness"]),
                    )
                )
            row.update(
                net=row["full"] - row["ref"],
                direction=classify((row["full"],) * 2, (row["ref"],) * 2),
                withOpen=classify(*bounds),
            )
            effects.append(row)
    return totals, paired, effects


def full_report(original, work, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (original, work, out)),
        "external evidence",
    )
    rows, clocks, info = reports(original, work)
    out.mkdir(exist_ok=True)
    teams, pairs, effects = summarize(rows)
    hist = data(home.main.PUBLIC / "history-current.csv")
    for k in ("direction", "withOpen"):
        tally = Counter(v[k] for v in effects if v["part"] == "all" and v["grid"] == info["primary"])
        hist.append({"scope": "captive-" + k, "n": sum(tally.values()), **{t: tally[t] for t in LABELS}})
    info.update(
        rankEligible=False,
        basis=basis(),
        files=[
            save(out, "routes", rows, compress=True),
            save(out, "teams", teams),
            save(out, "timing", clocks),
            save(out, "paired", pairs),
            save(out, "effects", effects),
            save(out, "history", hist),
        ],
    )
    (out / "proof.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(out)


def public(out=PUBLIC):
    prior = home.public()
    info = json.loads((out / "proof.json").read_text())
    require(
        info["rankEligible"] is False
        and info["basis"] == basis()
        and info["primary"] == primary(prior, info["geometry"])
        and set(info["geometry"]) == set(trial.BASIC)
        and set(info["inputs"]) == {a + "-" + s for a in trial.BASIC for s in trial.SIDES}
        and info["executed"] == sum(n for n, _ in info["inputs"].values()),
        "unverified capture",
    )
    expected = {
        "timing.csv": 8,
        "teams.csv": 192,
        "paired.csv": 96,
        "effects.csv": 96,
        "routes.csv.gz": 16384,
        "history.csv": len(data(home.main.PUBLIC / "history-current.csv")) + 2,
    }
    require(
        len(info["files"]) == len(expected) and {k: n for k, n, _ in info["files"]} == expected,
        "missing evidence",
    )
    for k, n, h in info["files"]:
        f = out / k
        require(sha(f.read_bytes()) == h and len(data(f)) == n, "bad evidence " + k)
    return info


if __name__ == "__main__":
    full_report(*(Path(arg) for arg in sys.argv[1:]))
