"""Matched R3 conclusions and survival; credit only real item uses, not control of the floor."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import bell_check as check
from . import bell_controls as alt
from . import bell_trials as sim
from . import chime_audit
from . import ritual_results as earlier
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .sortie_results import rows
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/bell-20261220"
COSTS = [
    "won",
    "original",
    "death",
    "dead",
    "wonNoDeaths",
    "took",
    "release",
    "recaptured",
    "kept",
    "relayed",
    "early",
    "switch",
    "firstRod",
    "firstBell",
    "blades",
    "stow",
    "useAction",
    "opening",
    "timeout",
    "strict",
    "stricter",
]
SOURCES = (
    (
        "bestiary/bestiary-veor.json",
        "/monster/63",
        "4d3e55d2c92a0b1b464ef962e5af754c0c0b62105e1e714283537fb5f1ed71db",
    ),
    (
        "spells/spells-xphb.json",
        "/spell/217",
        "4fbd882a1a83e36c5ccfaa579f86841bf380603ee358a84d20bc2134bf313c24",
    ),
)
LINKS = (
    ("wait", "guard"),
    ("wait", "take"),
    ("take", "ready"),
    ("take", "release"),
    ("wait", "focus"),
    ("focus", "relay"),
    ("take", "switch"),
    ("switch", "relay"),
    ("switch", "secure"),
    ("switch", "cautious"),
    ("take", "take-near"),
    ("switch", "switch-near"),
    ("relay", "relay-near"),
)


def basis():
    code = {
        k: sha((HERE / k).read_bytes())
        for k in (
            "bell_policy.mjs",
            "bell_turn.js.inc",
            "bell_custody.js.inc",
            "bell_episode.py",
            "bell_trials.py",
            "bell_controls.py",
            "bell_check.py",
            "bell_results.py",
        )
    }
    return {"sources": SOURCES, "base": digest(earlier.public()), "code": code, "rankEligible": False}


def public(folder=PUBLIC):
    meta = json.loads((folder / "audit.json").read_bytes())
    require(encode(meta["basis"]) == encode(basis()), "outdated bell evidence")
    need = {"summary.csv", "paired.csv", "choices.csv", "history.csv", "timing.csv", "scenes.csv.gz"}
    for file, n, h in meta["files"]:
        require(
            file in need and n > 0 and sha((folder / file).read_bytes()) == h, "bad evidence file " + file
        )
        need.remove(file)
    require(not need, "missing evidence")
    return meta


def earlier_rows(work, arm, key):
    slug = arm + "-" + key
    data = sim.old.load(work, slug)
    patch = sim.old.load(work / "pickup", slug)
    require(earlier.public()["traces"][slug] == [digest(data), digest(patch)], "unverified primary")
    line = data["rows"]
    for i, r in zip(patch["rows"]["indices"], patch["rows"]["rows"], strict=True):
        line[i] = r
    return {(r["q"]["seed"], r["q"]["attention"], r["q"]["npcPolicy"]): r for r in line}


def observed(x):
    return digest(
        [
            x[k]
            for k in (
                "roster",
                "front",
                "won",
                "stop",
                "at",
                "ch",
                "pay",
                "ops",
                "rolls",
                "rx",
                "risk",
                "alive",
                "hits",
                "sleep",
                "remaining",
            )
        ]
    )


def same_case(a, b):
    return (
        a["q"]["seed"] == b["q"]["seed"]
        and a["roster"] == b["roster"]
        and a["front"] == b["front"]
        and a["risk"]["from"] == b["risk"]["from"]
    )


def describe(key, arm, x, control, old):
    q = x["q"]
    seed = q["seed"]
    require(same_case(old, x), "different approach")
    counts, first = check.audit(x, arm)
    if q["strategy"] == "wait" or q["attention"] == "observe":
        require(observed(x) == observed(old), "historical drift or unknown warning")
    if control:
        check.audit(control, arm, "strict")
        require(
            control["defense"] == x["defense"] and control["risk"] == x["risk"],
            "differences before activation",
        )
    dead = sum(a[1] for a in x["risk"]["end"])
    took = counts["take"] > 0
    released = counts["released"] > 0
    who = (x["ch"] or {}).get("id", "")
    return {
        "plan": key,
        "arm": arm,
        "enemy": q["npcPolicy"],
        "info": q["attention"],
        "mode": q["strategy"] + ("-near" if q["rescue"] == "near" else ""),
        "seed": seed,
        "part": next(k for k, v in sim.old.trial.SEEDS.items() if seed in v),
        "won": int(x["won"]),
        "original": int(old["won"]),
        "death": int(dead > 0),
        "dead": dead,
        "wonNoDeaths": int(not dead and x["won"]),
        "took": int(took),
        "release": int(released),
        "recaptured": int(took and x["won"]),
        "kept": int(counts["take"] > counts["released"]),
        "relayed": int(x["won"] and who != "Rogue"),
        "early": int(counts["prompt"] > 0),
        "switch": int(counts["shift"] > 0),
        "firstRod": int(first == "Paladin"),
        "firstBell": int(first == "Rogue"),
        "blades": counts["blades"],
        "stow": counts["stow"],
        "useAction": counts["utilize"],
        "opening": int(counts["opening"] > 0),
        "timeout": int(x["stop"] == "round-budget"),
        "strict": int(control is not None),
        "stricter": int(bool(control and control["won"])),
        "end": x["stop"] or "ended",
        "by": who,
        "trace": x["witness"],
        "proof": digest(x["defense"]),
    }


def windows(group, earlier_group):
    expected = [x for x in earlier_group if alt.eligible(x)]
    lines = []
    for x, old in zip(group, expected, strict=True):
        require(old["q"] == x["q"] and same_case(x, old), "different opportunity")
        (start,) = [z for z in x["window"] if z["kind"] == "hand-window"]
        at = start["at"]
        next_turn = next((e["at"] for e in x["window"] if e["kind"] == "hand-next"), None)
        sleep = (x["sleep"] or {}).get("at")
        require(
            abs(start["x"] - start["ground"]) <= 30
            and start["before"] in ("empty", "dagger")
            and old["defense"][: sum(e["at"] < at for e in old["defense"])]
            == [e for e in x["defense"] if e["at"] < at]
            and not any(e["at"] == at and e["kind"] in ("rotten-fate", "afterthought") for e in x["defense"]),
            "unpaid initial action",
        )
        lines.append(
            {
                "seed": x["q"]["seed"],
                "start": at,
                "x": start["x"],
                "ground": start["ground"],
                "stow": int(start["stow"]),
                "knockout": sleep,
                "nextAction": next_turn,
                "beforeNext": int(sleep is not None and at < sleep < at + 6 and not next_turn),
                "trace": x["witness"],
            }
        )
    return lines


def panels(data):
    by = {}
    for r in data:
        k = r["plan"], r["info"], r["enemy"], r["arm"], r["mode"]
        col = by.setdefault(k, {})
        require(r["seed"] not in col, "duplicate")
        col[r["seed"]] = r
    pairs = []
    effects = []
    for (plan, info, enemy, arm, mode), right in by.items():
        if arm == "full":
            continue
        left = by[plan, info, enemy, "full", mode]
        for part in ("all", "a", "b"):
            pool = set().union(*[set(s) for p, s in sim.old.trial.SEEDS.items() if part in ("all", p)])
            common = sorted(left.keys() & right.keys() & pool)
            require(common, "no common openings")
            labels = {"plan": plan, "info": info, "enemy": enemy, "arm": arm, "part": part}
            line = {
                **labels,
                "mode": mode,
                "start": len(pool),
                "original": len(left.keys() & pool),
                "other": len(right.keys() & pool),
                "both": len(common),
                "fromStart": sum(left[k]["won"] for k in left.keys() & pool),
                "fromRef": sum(right[k]["won"] for k in right.keys() & pool),
            }
            for field in (
                "won",
                "death",
                "dead",
                "took",
                "release",
                "relayed",
                "timeout",
                "strict",
                "stricter",
            ):
                a, b = [sum(s[k][field] for k in common) for s in (left, right)]
                line[field + "Full"] = a
                line[field + "Ref"] = b
                line[field + "Net"] = a - b
            line["gained"] = sum(left[k]["won"] > right[k]["won"] for k in common)
            line["lost"] = sum(left[k]["won"] < right[k]["won"] for k in common)
            pairs.append(line)
            for u, v in LINKS:
                ref = by.get((plan, info, enemy, arm, v))
                if u != mode or not ref:
                    continue
                main = by[plan, info, enemy, "full", v]
                require(left.keys() == main.keys() and right.keys() == ref.keys(), "changed eligibility")
                weights = []
                effect = {**labels, "old": u, "new": v, "both": len(common)}
                for tag, pre, post in (("Full", left, main), ("Ref", right, ref)):
                    up = sum(pre[k]["won"] < post[k]["won"] for k in common)
                    down = sum(pre[k]["won"] > post[k]["won"] for k in common)
                    effect["gain" + tag] = up
                    effect["loss" + tag] = down
                    weights.append(up - down)
                a, b = weights
                effects.append(
                    {**effect, "own": a, "ref": b, "net": a - b, "label": classify((a, a), (b, b))}
                )
    idx = {
        (x["plan"], x["info"], x["enemy"], x["arm"], x["old"], x["new"], x["part"]): x["label"]
        for x in effects
    }
    for x in effects:
        x["repeat"] = int(
            all(
                idx[x["plan"], x["info"], x["enemy"], x["arm"], x["old"], x["new"], k] == x["label"]
                for k in ("all", "a", "b")
            )
        )
    history = rows(earlier.PUBLIC / "history.csv")
    counts = Counter(x["label"] for x in effects if x["part"] == "all")
    history.append(
        {"scope": "4E-bell-decisions", "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
    )
    return pairs, effects, history


def build(old, work, out):
    require(not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (old, work, out)), "external only")
    for file, pointer, checksum in SOURCES:
        require(digest(read(file, pointer)) == checksum, "different rules")
    meta = {"basis": basis(), "runs": {}}
    data = []
    time = []
    for key in sim.CROSS:
        for arm in sim.old.ARMS:
            slug = arm + "-" + key
            base = earlier_rows(old, arm, key)
            payload = sim.old.load(work, slug)
            extra = sim.old.load(work / "contrast", slug)
            addresses = [*payload["programs"], extra["program"]]
            if "handProgram" in extra:
                addresses.append(extra["handProgram"])
            for name in addresses:
                verify_bundle(work / "assembled" / name, name)
            meta["runs"][slug] = [addresses, digest(payload), digest(extra)]
            cases = sim.inputs(key, {s[0] for s in base})
            originals = payload["rows"]
            require(
                [x["q"] for x in originals] == cases
                and [x["q"] for x in extra["rows"]] == alt.queries(originals),
                "different policy matrix",
            )
            proofs = {p["i"]: p for p in payload["proof"]}
            require(len(proofs) == len(payload["proof"]), "duplicate boundary")
            stricts = iter(payload["controls"])
            for i, x in enumerate(originals + extra["rows"]):
                q = x["q"]
                ctrl = None
                if sim.strict(q):
                    ctrl = next(stricts)
                    chime_audit.partner(ctrl, x, proofs.pop(i, None))
                data.append(describe(key, arm, x, ctrl, base[q["seed"], q["attention"], q["npcPolicy"]]))
            require(next(stricts, None) is None and not proofs, "unused control")
            if "windows" in extra:
                time = windows(extra["windows"], originals)
            print(slug, len(data), flush=True)
    summary = earlier.total(data, ["plan", "arm", "info", "enemy", "mode"], COSTS)
    paired, effects, history = panels(data)
    out.mkdir()
    meta.update(rows=len(data), strict=sum(x["strict"] for x in data))
    meta["files"] = [
        save(out, "scenes", data, compress=True),
        save(out, "summary", summary),
        save(out, "paired", paired),
        save(out, "choices", effects),
        save(out, "history", history),
        save(out, "timing", time),
    ]
    (out / "audit.json").write_bytes(encode(meta) + b"\n")
    public(out)
    print(meta["rows"], meta["strict"], len(time), digest(meta))


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
