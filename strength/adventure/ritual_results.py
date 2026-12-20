"""One case per actual seed. Do not treat a missing replay as a defeat or a safe exit."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import ritual_pickup as pickup
from . import ritual_trials as runs
from . import ritual_verify as verify
from .chain_catalog import read, require
from .chapter_trials import save
from .chime_audit import partner
from .daystart_report import PUBLIC as OLDER
from .daystart_report import public as earlier
from .live_pilot import sha
from .margin_review import LABELS, classify
from .sortie_results import rows
from .validation import digest, encode, verify_bundle
from .veor_results import total

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/attention-20261220"
METRICS = (
    "entered won before hired received hands saved lost fire",
    "strict strictWon fallen death dead wiped timeout noAction",
    "aims ties redirect rodChoices bellChoices warnings impact fate blade early body",
)
FIELDS = " ".join(METRICS).split()
PRIOR = [
    (
        "/adventureData/0/data/1/entries/7/entries/3",
        "5e5fa01a7ee0b7cde11cbb2125dfc448dbf817d023d1e60adf4e5cc021c7bc10",
    ),
    (
        "/adventureData/0/data/11/entries/8/entries/1/entries/1",
        "56f9b5d877950af24a4fc60abdeb2075f62f6b185c40bc47e89c6ef0972b900c",
    ),
]


def origin():
    return {
        "prior": digest(runs.prior.public()),
        "rankEligible": False,
        "sources": PRIOR,
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "ritual_trials.py",
                "ritual_sides.py",
                "ritual_verify.py",
                "ritual_pickup.py",
                "ritual_results.py",
                "ritual_attack.js.inc",
                "ritual_pickup.js.inc",
                "ritual_attention.mjs",
                "target_draw.mjs",
                "ordinary_seat.mjs",
            )
        },
    }


def public(folder=PUBLIC):
    meta = json.loads((folder / "audit.json").read_bytes())
    require(encode(meta["basis"]) == encode(origin()), "different programs")
    files = {"scenes.csv.gz", "summary.csv", "paired.csv", "effects.csv", "approach.csv", "history.csv"}
    for name, n, h in meta["files"]:
        require(name in files and n > 0 and sha((folder / name).read_bytes()) == h, "changed result")
        files.remove(name)
    require(not files, "report incomplete")
    return meta


def actual(root, meta, arm, plan, openings, manifest):
    name = arm + "-" + plan
    raw = runs.load(root, name)
    changes = runs.load(root / "pickup", name)
    meta["traces"][name] = [digest(raw), digest(changes)]
    qs = runs.cases(plan, {seed for seed, x in openings.items() if x["entered"]})
    require(
        [x["q"] for x in raw["rows"]] == qs
        and [x["q"] for x in raw["controls"]] == [q for q in qs if q["attention"] == "observe"],
        "skipped or reordered case",
    )
    size = len(raw["controls"])
    updates = {}
    for rule, label in zip(runs.READINGS, ("rows", "controls"), strict=True):
        patch = changes[label]
        family = "count" if plan == "change" else "finish"
        base = manifest[f"{arm}/{family}/{rule}"]
        require(meta["children"].setdefault(base, patch["program"]) == patch["program"], "unmatched receiver")
        indices = [i for i, x in enumerate(raw[label]) if pickup.affected(x)]
        require(indices == patch["indices"], "missing eligible receiver")
        replacements = dict(zip(indices, patch["rows"], strict=True))
        meta["pickup"] += len(replacements)
        updates[label] = replacements
        for i, b in replacements.items():
            a = raw[label][i]
            require(
                a["q"] == b["q"]
                and a["entered"] == b["entered"]
                and a["front"] == b["front"]
                and a["roster"] == b["roster"]
                and a["risk"]["from"] == b["risk"]["from"],
                "changed start",
            )
            # No change of target or dice can be justified before an item drops.
            drop = next(e["at"] for e in b["custody"] if e["kind"] == "dropped-item")

            def earlier(x, bound=drop):
                return [e for e in x["attention"] if e["at"] < bound]

            require(earlier(a) == earlier(b), "change before a fall")
    proofs = []
    for data in (raw, changes):
        proofs.append({x["i"]: x for x in data["proof"]})
        require(len(proofs[-1]) == len(data["proof"]), "duplicate evidence")
    for i, old in enumerate(raw["rows"]):
        b = updates["rows"].get(i, old)
        q = b["q"]
        front = openings[q["seed"]]
        require(
            b["entered"]
            and b["risk"]["from"] == front["risk"]["from"]
            and [v for v in b["front"] if v["kind"] != "foresight-paid"]
            == [v for v in front["front"] if v["kind"] != "foresight-paid"],
            "different earlier route",
        )
        verify.payments(b, arm, "chapter")
        tallies = verify.decisions(b, arm)
        a = None
        if i < size:
            first = raw["controls"][i]
            partner(first, old, proofs[0].pop(i, None))
            a = updates["controls"].get(i, first)
            require((a is first) == (b is old), "unpaired retrieval")
            if b is not old:
                partner(a, b, proofs[1].pop(i, None))
            verify.payments(a, arm, "strict")
            require(
                a["attention"] == b["attention"]
                and a["risk"] == b["risk"]
                and a.get("custody") == b.get("custody"),
                "different actions before activation",
            )
        yield old, b, a, tallies
    require(not any(proofs), "extra proof")


def metrics(arm, plan, old, b, a, counts):
    q = b["q"]
    c = b["ch"]
    seed = q["seed"]
    dropped = {e["id"] for e in b["risk"]["events"] if e["kind"] == "dropped-to-zero"}
    deaths = sum(t[1] for t in b["risk"]["end"])
    caster = c["id"] if c else ""
    require(not b["won"] or c and c["automaticFailure"], "wrong ending")
    return {
        "arm": arm,
        "plan": plan,
        "mode": q["attention"],
        "enemy": q["npcPolicy"],
        "seed": seed,
        "part": next(k for k, s in runs.trial.SEEDS.items() if seed in s),
        "entered": 1,
        "won": int(b["won"]),
        "before": int(old["won"]),
        "received": int(bool(caster and caster != "Rogue")),
        "hands": int(b["won"] and caster != "Rogue"),
        "hired": int(b["won"] and caster == arm),
        "saved": int(b["won"] and not old["won"]),
        "lost": int(old["won"] and not b["won"]),
        "fire": int(bool(b["watched"])),
        "strict": int(a is not None),
        "strictWon": int(bool(a and a["won"])),
        "fallen": int(bool(dropped)),
        "death": int(deaths > 0),
        "dead": deaths,
        "wiped": int(deaths == 4),
        "timeout": int(b["stop"] == "round-budget"),
        "noAction": int(b["stop"] == "no-acting-party"),
        **{
            k: counts[k]
            for k in ("aims", "ties", "redirect", "rodChoices", "bellChoices", "warnings", "impact")
        },
        "fate": counts["rotten-fate"],
        "blade": counts["afterthought"],
        "early": int(bool(c and c["hp"] > 50)),
        "body": int(b["alive"] == 0),
        "payer": caster,
        "end": b["stop"] or "completed",
        "trace": b["witness"],
        "original": old["witness"],
        "proof": digest([b["attention"], b.get("custody", []), b["risk"]]),
    }


def contrasts(allrows):
    groups = {}
    for r in allrows:
        key = r["plan"], r["mode"], r["enemy"], r["arm"]
        by = groups.setdefault(key, {})
        require(r["seed"] not in by, "duplicate observation")
        by[r["seed"]] = r
    panel = []
    for (plan, mode, enemy, arm), right in groups.items():
        if arm == "full":
            continue
        left = groups[plan, mode, enemy, "full"]
        common = sorted(left.keys() & right.keys())
        for part in ("all", "a", "b"):
            eligible = set().union(
                *[set(v) for k, v in runs.trial.SEEDS.items() if k == part or part == "all"]
            )
            use = [s for s in common if s in eligible]
            pairs = [(left[s], right[s]) for s in use]
            require(pairs, "empty common support")
            row = {
                "plan": plan,
                "mode": mode,
                "enemy": enemy,
                "arm": arm,
                "part": part,
                "start": len(eligible),
                "left": len(eligible & left.keys()),
                "right": len(eligible & right.keys()),
                "both": len(use),
                "originalOnly": len((left.keys() - right.keys()) & eligible),
                "otherOnly": len((right.keys() - left.keys()) & eligible),
                "allOriginal": sum(left[s]["won"] for s in eligible & left.keys()),
                "allOther": sum(right[s]["won"] for s in eligible & right.keys()),
            }
            for field in ("won", "before", "death", "dead", "hands", "timeout"):
                x = sum(a[field] for a, b in pairs)
                y = sum(b[field] for a, b in pairs)
                row.update({field + "Full": x, field + "Ref": y, field + "Net": x - y})
            for field in ("won", "death"):
                row[field + "Added"] = sum(a[field] > b[field] for a, b in pairs)
                row[field + "Lost"] = sum(a[field] < b[field] for a, b in pairs)
            panel.append(row)
    return panel


def effects(panel):
    # Always compare like-for-like denominators. An average going up need
    # not imply greater marginal contribution.
    index = {(r["plan"], r["mode"], r["enemy"], r["arm"], r["part"]): r for r in panel}
    pairs = (
        ("order", "draw"),
        ("draw", "near"),
        ("near", "observe"),
        ("observe", "names"),
        ("observe", "rod"),
        ("observe", "chime"),
        ("observe", "both"),
        ("rod", "both"),
    )
    output = []
    for (plan, m, enemy, arm, part), a in index.items():
        for u, v in pairs:
            if u != m or v not in runs.PLANS[plan]:
                continue
            b = index[plan, v, enemy, arm, part]
            require(a["both"] == b["both"], "changed common support")
            d = b["wonFull"] - a["wonFull"]
            r = b["wonRef"] - a["wonRef"]
            output.append(
                {
                    "plan": plan,
                    "from": u,
                    "to": v,
                    "enemy": enemy,
                    "arm": arm,
                    "part": part,
                    "both": a["both"],
                    "originalChange": d,
                    "otherChange": r,
                    "netChange": d - r,
                    "opposite": int(d * (d - r) < 0),
                    "label": classify((d, d), (r, r)),
                    "reversal": int(a["wonNet"] * b["wonNet"] < 0),
                }
            )
    return output


def build(work, dest):
    require(not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (work, dest)), "external cache only")
    for ptr, h in PRIOR:
        require(digest(read("adventure/adventure-veor.json", ptr)) == h, "changed information source")
    runs.trial.chime_report.sources()
    programs = runs.load(work, "manifest")
    meta = {"basis": origin(), "programs": programs, "traces": {}, "children": {}, "pickup": 0}
    previous = {
        (x["plan"], x["enemy"], int(x["seed"])): x for x in rows(runs.prior.PUBLIC / "outcomes.csv.gz")
    }
    trials = []
    starts = []
    for arm in runs.ARMS:
        probe = runs.load(work, arm)
        meta["traces"][arm] = digest(probe)
        require(
            [x["q"] for x in probe]
            == [q for q in runs.cases("sight") if q["attention"] == "observe" and q["npcPolicy"] == "dagger"],
            "missing starting case",
        )
        openings = {x["q"]["seed"]: x for x in probe}
        for seed, x in openings.items():
            verify.payments(x, arm, "chapter")
            speaker = next(v for v in x["front"] if v["kind"] == "crowd-persuasion")
            starts.append(
                {
                    "arm": arm,
                    "seed": seed,
                    "entered": int(x["entered"]),
                    "speaker": speaker["id"],
                    "floor": speaker["floor"],
                    "bonus": speaker["bonus"],
                    "foreseen": (x["watched"] or {}).get("caster", ""),
                    "start": x["risk"]["start"] if x["entered"] else "",
                    "end": x["stop"] if not x["entered"] else "",
                    "trace": x["witness"],
                }
            )
        for plan in runs.PLANS:
            names = {}
            for old, b, a, c in actual(work, meta, arm, plan, openings, programs):
                row = metrics(arm, plan, old, b, a, c)
                key = row["enemy"], row["seed"]
                if row["mode"] == "order" and arm == "full":
                    baseline = previous[plan, *key]
                    require(
                        int(baseline["main"]) == old["won"]
                        and int(baseline["deaths"]) == sum(v[1] for v in old["risk"]["end"]),
                        "old order drift",
                    )
                if row["mode"] == "observe":
                    names[key] = [b[k] for k in ("won", "pay", "risk", "rolls", "ops", "alive")]
                if row["mode"] == "names":
                    require(
                        names[key] == [b[k] for k in ("won", "pay", "risk", "rolls", "ops", "alive")],
                        "names leaked hidden abilities",
                    )
                trials.append(row)
        print(arm, len(openings), sum(x["entered"] for x in probe), len(trials), flush=True)
    for p in set(programs.values()) | set(meta["children"].values()):
        verify_bundle(work / "assembled" / p, p)
    summary = total(trials, ["arm", "plan", "mode", "enemy"], FIELDS)
    paired = contrasts(trials)
    differences = effects(paired)
    earlier()
    history = rows(OLDER / "history.csv")
    labels = {
        (x["plan"], x["from"], x["to"], x["arm"], x["enemy"], x["part"]): x["label"] for x in differences
    }
    for x in differences:
        x["repeat"] = int(
            all(
                labels[x["plan"], x["from"], x["to"], x["arm"], x["enemy"], p] == x["label"]
                for p in ("all", "a", "b")
            )
        )
    c = Counter(x["label"] for x in differences if x["part"] == "all")
    history.append({"scope": "4E-20-confirmed-only", "n": sum(c.values()), **{k: c[k] for k in LABELS}})
    dest.mkdir()
    meta["files"] = [
        save(dest, "scenes", trials, compress=True),
        save(dest, "summary", summary),
        save(dest, "approach", starts),
        save(dest, "paired", paired),
        save(dest, "effects", differences),
        save(dest, "history", history),
    ]
    meta["compared"] = len(trials)
    meta["controls"] = sum(x["strict"] for x in trials)
    (dest / "audit.json").write_bytes(encode(meta) + b"\n")
    public(dest)
    print(meta["compared"], meta["controls"], meta["pickup"], digest(meta))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
