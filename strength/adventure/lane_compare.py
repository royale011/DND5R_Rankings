"""Cross-check the additional live scenes. Keep no-contact cases in their own strata."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy, lane_mounts
from . import lane_cove as lab
from . import lane_dragon as b13
from . import lane_field as road
from . import lane_results as lane
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
FOLDER = lane.PUBLIC


def source_files():
    return {
        f: sha((HERE / f).read_bytes())
        for f in (
            "lane_compare.py",
            "lane_rules.mjs",
            "lane_road.mjs",
            "lane_mounts.py",
            "lane_field.py",
            "lane_dragon.py",
            "lane_cove.py",
            "lane_cove.js.inc",
            "field_compare.mjs",
            "draw_cove.py",
            "contest_sources.json",
            "contest_audit.py",
        )
    }


def route(mode, key, x):
    for v in x["events"]:
        if v["kind"] != "path":
            continue
        p = v["old"]
        carry = v["phase"]
        for step, charge in zip(v["path"], v["steps"], strict=True):
            d = [abs(a - b) for a, b in zip(p, step, strict=True)]
            grid_policy.consistent(max(d) == 5 and min(d) in (0, 5), "nonadjacent")
            diagonal = min(d) == 5
            cost = 5 + (5 if mode == "alternating" and carry and diagonal else 0)
            grid_policy.consistent(charge in (cost, cost + 5), "bad diagonal/terrain")
            carry = (carry + diagonal) % 2 if mode == "alternating" else 0
            p = step
        grid_policy.consistent(sum(v["steps"]) == v["spent"] <= v["budget"], "unfunded step")


def street(site, mode, arm, x):
    events = x["events"]
    result = x["result"]
    ids = {"wizard", "warlock", "rogue", "cleric"}
    types = Counter(e["kind"] for e in events)
    triggers = Counter()
    for e in events:
        if e["kind"] == "cross":
            require(e["visible"] and e["a"] <= e["r"] < e["b"], "bad trigger")
            triggers[e["walker"], e["attacker"]] += 1
        if e["kind"] in ("mount-loss", "dismount"):
            delta = max(abs(a - b) for a, b in zip(e["point"], e["centre"], strict=True))
            require(delta == 7.5, "not next to mount")
            if e["kind"] == "dismount":
                require(e["cost"] > 0 and e["remaining"] == e["budget"] - e["cost"] >= 0, "unpaid dismount")
        if e["kind"] == "strike":
            k = e["walker"], e["enemy"]
            require(triggers[k] > 0, "no departure")
            triggers[k] -= 1
        if e["kind"] == "route":
            require(e["first"] >= e["last"] and e["n"] >= 2, "worse route")
    info = next((e for e in events if e["kind"] == "ending"), {})
    return {
        "site": site,
        "grid": mode,
        "plan": arm,
        "seed": x["q"]["seed"],
        "cross": types["cross"],
        "strike": types["strike"] if site == "2A" else types["cross"],
        "againstParty": sum(e["kind"] == "strike" and e["walker"] in ids for e in events)
        if site == "2A"
        else types["cross"],
        "decisions": types["route"],
        "better": sum(e["kind"] == "route" and e["first"] > e["last"] for e in events),
        "withdraw": types["withdraw"],
        "paths": types["path"],
        "drops": types["mount-loss"],
        "unseat": types["dismount"],
        "safety": info.get("safe"),
        "death": info.get("dead"),
        "resolved": int(None not in result["goal"]),
        "objectives": "".join("?" if s is None else "Y" if s else "-" for s in result["goal"]),
        "why": " / ".join(info.get("material", [])),
        "round": info.get("round"),
        "receipt": digest(x),
    }


def table(streets):
    out = []
    for site, modes in road.GRIDS.items():
        for mode in modes:
            a, b = (
                [r for r in streets if r["site"] == site and r["grid"] == mode and r["plan"] == arm]
                for arm in ("preserve", "choice")
            )
            before, after = list(a), list(b)
            if not before and not after:
                continue
            require([r["seed"] for r in before] == [r["seed"] for r in after], "changed events")
            pairs = list(zip(before, after, strict=True))
            info = {
                "site": site,
                "grid": mode,
                "n": len(pairs),
                "changed": sum(x["objectives"] != y["objectives"] for x, y in pairs),
                "clearChange": sum(
                    x["objectives"] != y["objectives"] and x["resolved"] and y["resolved"] for x, y in pairs
                ),
                "wasOpen": sum(not x["resolved"] and y["resolved"] for x, y in pairs),
                "nowOpen": sum(x["resolved"] and not y["resolved"] for x, y in pairs),
            }
            for k in (
                "cross",
                "strike",
                "againstParty",
                "decisions",
                "better",
                "withdraw",
                "paths",
                "drops",
                "unseat",
                "resolved",
            ):
                for col, sequence in (("A", before), ("B", after)):
                    info[k + col] = sum(x[k] for x in sequence)
            out.append(info)
    return out


def verify_fields(work, start, continued=False):
    cases = []
    witness = {}
    rules = {}
    with tempfile.TemporaryDirectory(dir=work) as temp:
        for site, modes in road.GRIDS.items():
            if continued and site != "2A":
                continue
            old = load(start, site)
            parent = start / road.source.CONFIG[site][0] / old["program"]
            verify_bundle(parent, parent.name)
            for mode in modes:
                folder = (
                    lane_mounts.child(Path(temp) / "stage", parent, mode)
                    if continued
                    else road.edition(parent, Path(temp) / "stage", site, mode)
                )
                for variant in ("preserve", "choice"):
                    name = site + "-" + mode + "-" + variant
                    source = load(work, name)
                    require(source["program"] == folder.name, "field mismatch")
                    verify_bundle(work / "fields" / folder.name, folder.name)
                    witness[name] = digest(source)
                    for x, y in zip(source["rows"], old["rows"], strict=True):
                        require(x["q"] == y["q"], "different case")
                        if not continued and variant == "preserve" and mode != "alternating":
                            require(x["result"] == y["result"] and x["rolls"] == y["rolls"], "stale control")
                        cases.append(street(site, mode, variant, x))
                        if site == "2A":
                            rules.setdefault(mode, {})[variant, x["q"]["seed"]] = x
    return cases, witness, grid_policy.choose(rules, route)


def verify_dragon(work, source):
    evidence = []
    witness = {}
    sets = {}
    with tempfile.TemporaryDirectory(dir=work) as temp:
        for name, base, isRef, jobs in lab.supplied():
            mode = base["mode"]
            side = "ref" if isRef else "full"
            for arm in lab.VARIANTS:
                k = name + "-" + arm
                sample = load(work, k)
                data = sample["rows"]
                folder = lab.stage(Path(temp) / "stage", source, base, isRef, arm)
                verify_bundle(work / "arena" / folder.name, folder.name)
                require(
                    folder.name == sample["program"]
                    and sample["queries"] == digest(jobs)
                    and len(data) == 128,
                    "different inputs",
                )
                witness[k] = digest(sample)
                _, conflicts = lab.old.scan({k: data}, True)
                require(not conflicts, "shared rolls")
                for q, x in zip(jobs, data, strict=True):
                    row = b13.measure(arm, side, q, x)
                    require(x["mode"] == mode and row["fire"] == 3, "opening")
                    evidence.append(row)
                    group = sets.setdefault(mode, {})
                    key = side, arm, row["seed"]
                    require(key not in group, "repeated outcome")
                    group[key] = x
    decision = grid_policy.choose(sets, b13.geometry)
    by = {}
    for r in evidence:
        key = r["grid"], r["side"], r["seed"]
        require(by.setdefault(key, r["start"]) == r["start"], "changed pre-contact")
    return evidence, witness, decision


def summarize(evidence):
    rows = []
    for g in grid_policy.MODES:
        for side in ("full", "ref"):
            for arm in lab.VARIANTS:
                subset = [x for x in evidence if (x["grid"], x["side"], x["arm"]) == (g, side, arm)]
                require(len(subset) == 128, "missing cohort")
                rows.append(
                    dict(
                        grid=g,
                        side=side,
                        arm=arm,
                        n=len(subset),
                        **{
                            k: sum(x[k] for x in subset)
                            for k in (
                                "fight",
                                "target",
                                "ties",
                                "rays",
                                "steps",
                                "return",
                                "stepped",
                                "parting",
                                "breath",
                                "struck",
                                "cleared",
                                "slain",
                                "vane",
                                "unknown",
                                "dead",
                            )
                        },
                    )
                )
    return rows


def build(work, sites, cove, source, rider, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, sites, cove, source, rider, out)),
        "external only",
    )
    x, field, field_mode = verify_fields(work, sites)
    z, ride, ride_mode = verify_fields(rider, sites, True)
    y, dragon, cove_mode = verify_dragon(cove, source)
    out.mkdir()
    info = {
        "basis": source_files(),
        "field": field,
        "street": field_mode,
        "rider": ride,
        "mounted": ride_mode,
        "dragon": dragon,
        "cove": cove_mode,
        "rankEligible": False,
        "files": [
            save(out, "approaches", x, compress=True),
            save(out, "town", table(x)),
            save(out, "mounted", z, compress=True),
            save(out, "rider", table(z)),
            save(out, "bay", y, compress=True),
            save(out, "dragon", summarize(y)),
        ],
    }
    (out / "cross.json").write_text(json.dumps(info, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=FOLDER):
    info = json.loads((folder / "cross.json").read_bytes())
    require(
        not info["rankEligible"]
        and info["basis"] == source_files()
        and len(info["field"]) == 6
        and len(info["rider"]) == 4
        and len(info["dragon"]) == 12,
        "stale cross check",
    )
    require(
        {r[0] for r in info["files"]}
        == {"approaches.csv.gz", "mounted.csv.gz", "rider.csv", "bay.csv.gz", "town.csv", "dragon.csv"},
        "incomplete report",
    )
    for k, n, d in info["files"]:
        p = folder / k
        require(sha(p.read_bytes()) == d and len(lane.initial.old.read(p)) == n, "mismatch " + k)
    return info


if __name__ == "__main__":
    build(*(Path(s) for s in sys.argv[1:]))
