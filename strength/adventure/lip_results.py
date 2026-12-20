"""Re-enumerate legal landing cells. Retain both completed and interrupted arrivals."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import lip_test as sim
from . import shaft_results as first
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

FOLDER = first.PUBLIC
HERE = Path(__file__).parent


def sources():
    return {
        p.name: sha(p.read_bytes())
        for p in (HERE / "lip_results.py", HERE / "lip_test.py", HERE / "lip_draw.mjs", FOLDER / "audit.json")
    }


def choices(r):
    checks = ties = 0
    for _, _, _, _, s, _ in r["steps"]:
        if not s or s.get("action") != "emerge":
            continue
        if r["q"].get("landing") not in ("blind", "aware"):
            require("selection" not in s, "unexpected tie")
            continue
        checks += 1
        selection = s["selection"]
        ranks = selection["options"]
        require(len(ranks) == len({i[0] for i in ranks}) > 0, "duplicate exit")
        floor = min(t[1] for t in ranks)
        if r["q"]["landing"] == "blind":
            require(all(t[1] == 0 for t in ranks), "hidden risk")
        eligible = sorted(pos for pos, n in ranks if n == floor)
        value = roll(r["q"]["seed"], len(eligible), "shaft-exit", s["round"], s["id"])
        require(
            selection["eligible"] == eligible
            and value == selection["roll"]
            and floor == selection["count"]
            and selection["choice"] == eligible[value - 1] == ",".join(map(str, s["position"])),
            "wrong independent landing",
        )
        ties += len(eligible) > 1
    return checks, ties


def character(r):
    arrival = next(
        (s[4] for s in r["steps"] if (s[4] or {}).get("action") == "emerge" and s[4]["id"] == "wizard"), None
    )
    attacks = Counter()
    for t, _, _, who, v, _ in r["steps"]:
        if v and v.get("action") in ("Scimitar", "Javelin", "Bite", "Morningstar"):
            attacks[v["target"]] += 1
    return dict(
        position="/".join(map(str, arrival["position"])) if arrival else None,
        round=arrival and arrival["round"],
        other=sum(attacks.values()) - attacks["wizard"],
        cleric=attacks["cleric"],
        rogue=attacks["rogue"],
        warlock=attacks["warlock"],
        **{"d" + id: int(dead) for id, hp, dead, _, _ in r["remaining"]},
    )


def fields(side, tag, place, r, other, old):
    line = first.detail(tag, side, r, old)
    d = character(r)
    d["checks"], d["ties"] = choices(r)
    require(
        line["shotAt"]
        == sum(
            v[4]["target"] == "wizard"
            for v in r["steps"]
            if (v[4] or {}).get("action") in ("Scimitar", "Javelin", "Bite", "Morningstar")
        ),
        "occupation",
    )

    def opening(x):
        before = []
        for e in x["log"]:
            before.append(e)
            if e["type"] == "contact":
                break
        return digest([x["asked"], x["first"], x["began"], before])

    receipt = opening(other)
    require(opening(r) == receipt, "future floor cell influenced earlier action")
    return {
        "landing": place,
        **{
            k: line[k]
            for k in (
                "level",
                "grid",
                "part",
                "seed",
                "side",
                "group",
                "lead",
                "roster",
                "enter",
                "acted",
                "exposed",
                "shotAt",
                "seatDead",
                "dead",
                "delivered",
                "liveOpen",
                "witness",
            )
        },
        **d,
        "checkpoint": receipt,
    }


def intersection(left, right):
    require(
        [(r["seed"], r["lead"]) for r in left] == [(r["seed"], r["lead"]) for r in right], "not same leader"
    )
    paired = [
        (a, b)
        for a, b in zip(left, right, strict=True)
        if a["roster"] != b["roster"] and a["enter"] and b["enter"]
    ]
    equal = [(a, b) for a, b in paired if a["position"] and a["position"] == b["position"]]
    changed = [
        (a, b) for a, b in paired if a["position"] and b["position"] and a["position"] != b["position"]
    ]
    result = {
        "n": len(left),
        "joint": len(paired),
        "equal": len(equal),
        "different": len(changed),
        "incomplete": len(paired) - len(equal) - len(changed),
    }
    for i, (label, group) in enumerate((("second", left), ("last", right))):
        result[label] = sum(r["delivered"] for r in group)
        result[label + "Open"] = sum(r["liveOpen"] for r in group)
        result[label + "SameCell"] = sum(p[i]["delivered"] for p in equal)
        result[label + "ChangedCell"] = sum(p[i]["delivered"] for p in changed)
        for k in (
            "delivered",
            "seatDead",
            "exposed",
            "acted",
            "dead",
            "shotAt",
            "other",
            "cleric",
            "rogue",
            "warlock",
            "dcleric",
            "drogue",
            "dwarlock",
        ):
            result[label + "_" + k] = sum(p[i][k] for p in paired)
    return result


def build(work, out):
    require(all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, out)), "external output")
    meta = first.public()
    evidence = []
    ranges = {}
    signatures = {}
    for side in ("full", "ref"):
        prior = load(work, "react-start" if side == "full" else "old-ref")
        require(digest(prior) == meta["parents"][2 if side == "full" else 1], "wrong anchors")
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            for level, root in load(work, "draw-" + side).items():
                verify_bundle(work / "lip" / root, root)
                require(
                    sim.stepped(Path(tmp), sim.parent(work, side, int(level))).name == root,
                    "independent choice edition",
                )
            addresses = load(work, "lip-" + side)
            for level, root in addresses.items():
                verify_bundle(work / "lip" / root, root)
                require(
                    sim.edition(Path(tmp), sim.parent(work, side, int(level))).name == root,
                    "landing code mismatch",
                )
        for tag in ("second", "last"):
            source = ("paid-" if side == "full" else "formation-ref-") + tag
            old = load(work, source)
            require(digest(old) == meta["hashes"][source], "old inputs")
            for place in ("original", 10, 12, "blind", "aware"):
                label = f"lip-{side}-{place}-{tag}"
                rows = old if place == "original" else load(work, label)
                if place != "original":
                    require([r["q"] for r in rows] == sim.cases(side, tag, place), "question")
                signatures[label] = digest(rows)
                both = {m: {} for m in grid_policy.MODES}
                for i, (x, base) in enumerate(zip(rows, old, strict=True)):
                    q = x["q"]
                    evidence.append(fields(side, tag, place, x, base, prior[i // 2]))
                    both[q["grid"]][q["level"], q["seed"]] = x
                ranges[label] = grid_policy.choose(both, first.check.geometry)
    summary = []
    effect = []
    for mode in grid_policy.MODES:
        for lv in (1, 2):
            for place in ("original", 10, 12, "blind", "aware"):
                for part in ("all", "a", "b"):
                    rows = {}
                    info = {"grid": mode, "level": lv, "part": part, "landing": place}
                    for side in ("full", "ref"):
                        a, b = (
                            [
                                r
                                for r in evidence
                                if r["side"] == side
                                and r["level"] == lv
                                and r["grid"] == mode
                                and r["landing"] == place
                                and r["group"] == tag
                                and part in ("all", r["part"])
                            ]
                            for tag in ("second", "last")
                        )
                        pairs = intersection(a, b)
                        summary.append({**info, "side": side, **pairs})
                        rows[side] = pairs
                    x, y = rows["full"], rows["ref"]
                    delta = x["last"] - x["second"]
                    d = y["last"] - y["second"]
                    effect.append(
                        {
                            **info,
                            "n": x["n"],
                            "front": x["second"] - y["second"],
                            "back": x["last"] - y["last"],
                            "own": delta,
                            "other": d,
                            "net": delta - d,
                            "label": classify((delta, delta), (d, d)),
                            "withOpen": classify(
                                (delta - x["secondOpen"], delta + x["lastOpen"]),
                                (d - y["secondOpen"], d + y["lastOpen"]),
                            ),
                        }
                    )
    primary = (
        "alternating"
        if meta["primary"] == "alternating" or any(v["primary"] == "alternating" for v in ranges.values())
        else "square"
    )
    history = first.old.read(FOLDER / "ledger.csv")
    for key in ("label", "withOpen"):
        counts = Counter(v[key] for v in effect if v["part"] == "all")
        history.append(
            {"scope": "1A-landing-" + key, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
        )
    out.mkdir()
    files = [
        save(out, "landing", summary),
        save(out, "positions", evidence, compress=True),
        save(out, "gap", effect),
        save(out, "history", history),
    ]
    meta = {
        "sources": sources(),
        "primary": primary,
        "runs": 16 * 384,
        "hashes": signatures,
        "ranges": ranges,
        "files": files,
    }
    (out / "landing.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=FOLDER):
    info = json.loads((folder / "landing.json").read_bytes())
    require(
        info["sources"] == sources()
        and len(info["hashes"]) == 20
        and info["hashes"].keys() == info["ranges"].keys(),
        "landing metadata",
    )
    require(
        {v[0] for v in info["files"]} == {"landing.csv", "positions.csv.gz", "gap.csv", "history.csv"},
        "landing files",
    )
    for f, n, h in info["files"]:
        require(
            h == sha((folder / f).read_bytes()) and n == len(first.old.read(folder / f)), "landing evidence"
        )
    return info


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
