"""Do not conflate an altered victim with a completed objective."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import aftermath_audit as verify
from . import aftermath_evidence as past
from . import aftermath_scores as chamber
from . import daystart_report as day
from . import grid_policy
from . import lane_audit as compare
from . import lane_high as high
from . import lane_results as primary
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
ITEMS = (
    "burst",
    "chain",
    "cleaver",
    "approach",
    "surge",
    "sister",
    "heal",
    "care",
    "Sword",
    "Blight",
    "Fire Bolt",
)


def basis():
    return {
        p.name: sha(p.read_bytes())
        for p in (
            HERE / "lane_high.py",
            HERE / "lane_target.mjs",
            HERE / "lane_rules.mjs",
            HERE / "aftermath_probe.mjs",
            HERE / "aftermath_crown_probe.mjs",
            HERE / "daystart_sources.json",
            past.PUBLIC / "4A-input.json",
            day.PUBLIC / "audit.json",
        )
    }


def claims(q, events):
    seen = set()
    for t in events:
        key = t["actor"], t["scope"], t["n"]
        require(key not in seen and t["scope"] in ITEMS and len(t["choice"]["peers"]) > 1, "unexpected draw")
        compare.selection(q, t["actor"], t["n"], t["choice"])
        seen.add(key)
    return Counter(v["scope"] for v in events)


def row(site, mode, who, seed, old, now, claim, receipt):
    d = claims({"seed": seed}, claim)
    return dict(
        site=site,
        grid=mode,
        who=who,
        seed=seed,
        opportunity=int(bool(d)),
        count=len(claim),
        **{k.replace(" ", ""): d[k] for k in ITEMS},
        prior=old,
        after=now,
        changed=int(old != now),
        receipt=receipt,
        draws=digest(claim),
    )


def cold(room, a):
    verify.check(room, a)
    _, s, _ = chamber.observation(room, a)
    return "".join(
        "Y" if s[k] else "?" if a["paused"] or a["gap"] else "-"
        for k in ("dragonAliveFree", "fieldClear", "delivered")
    )


def aggregate(records):
    out = []
    for site in ("4A", "4D"):
        for rule in grid_policy.MODES:
            for who in ("Cleric", "Ref"):
                group = [r for r in records if r["site"] == site and r["who"] == who and r["grid"] == rule]
                n = len(group)
                require(
                    n == (64 if site == "4A" else 128) and len({r["seed"] for r in group}) == n,
                    "different cases",
                )
                info = {"site": site, "grid": rule, "who": who, "n": n}
                for k in ["opportunity", "count", *[v.replace(" ", "") for v in ITEMS], "changed"]:
                    info[k] = sum(r[k] for r in group)
                for k in ("prior", "after"):
                    for i in range(3):
                        info[k + str(i)] = sum(r[k][i] == "Y" for r in group)
                        info[k + str(i) + "Open"] = sum(r[k][i] == "?" for r in group)
                out.append(info)
    return out


def build(work, original, archive, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, original, archive, out)),
        "outside project",
    )
    states = []
    checks = {}
    versions = {}
    book = day.public()
    base, actors = high.shop_parent(original)
    before = {digest(r["input"]): r for r in past.decode_rows(past.PUBLIC, "4A")}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        driver = high.workshop(Path(tmp), base)
        versions["4D"] = driver.name
        for who, p in actors.items():
            file = "march-" + who + ".json.gz"
            first = day.raw(original / "main" / file)
            require(digest(first) == book["files"][file], "old workshop")
            verify_bundle(p, p.name)
            raw = load(work, "shop-" + who)
            require(raw["driver"] == driver.name and raw["actor"] == p.name, "wrong ward")
            batches = {m: {} for m in grid_policy.MODES}
            for a, b, q in zip(first, raw["rows"], high.shop.prepare(who, "march"), strict=True):
                require(
                    a["q"] == b["q"] == q
                    and not b["rankEligible"]
                    and a["before"] == b["before"]
                    and a.get("begin") == b.get("begin")
                    and a["prefix"].get("day") == b["prefix"].get("day"),
                    "different arrival",
                )
                day.audit.audit(b)
                x, y = [day.opening(r, "march")[0]["result"] for r in (a, b)]
                require(b["claims"] or x == y, "change without a tie")
                record = row("4D", q["grid"], who, q["seed"], x, y, b["claims"], digest(b))
                states.append(record)
                pre = b["prefix"]
                path = pre.get("day", {})
                batches[q["grid"]][q["seed"]] = (
                    b if pre["timeline"] else None,
                    path if "steps" in path else None,
                )
            checks["4D-" + who] = grid_policy.choose(batches, day.audit.geometry)
            print("4D", who, flush=True)
        sets = {"Ref": {m: {} for m in grid_policy.MODES}, "Cleric": {m: {} for m in grid_policy.MODES}}
        for (mode, control), parent in high.frozen(archive).items():
            label = f"ice-{mode}-{int(control)}"
            branch = high.f2(Path(tmp), parent)
            sample = load(work, label)
            require(sample["version"] == branch.name, "wrong chamber")
            versions[label] = branch.name
            who = "Ref" if control else "Cleric"
            tasks = [q for q in high.choices() if (q["mode"], q["control"]) == (mode, control)]
            for q, r in zip(tasks, sample["rows"], strict=True):
                a = before[digest(q)]
                b = r["observation"]
                require(
                    r["edition"] == branch.name
                    and a["edition"] == parent.name
                    and r["input"] == q
                    and not r["rankEligible"]
                    and b["begin"] == a["observation"]["begin"],
                    "changed opening",
                )
                prior = cold(q, a["observation"])
                now = cold(q, b)
                require(b["claims"] or prior == now, "unearned change")
                states.append(row("4A", mode, who, q["seed"], prior, now, b["claims"], digest(r)))
                sets[who][mode][q["seed"]] = b["geo"]
        for k, rows in sets.items():
            checks["4A-" + k] = grid_policy.choose(
                rows, lambda mode, key, data: verify.geometry("4A", mode, data)
            )
    for pin in versions.values():
        verify_bundle(work / "versions" / pin, pin)
    out.mkdir()
    report = {
        "basis": basis(),
        "geometry": checks,
        "versions": versions,
        "rankEligible": False,
        "files": [save(out, "peers", states, compress=True), save(out, "higher", aggregate(states))],
    }
    (out / "high.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=primary.PUBLIC):
    data = json.loads((folder / "high.json").read_bytes())
    require(
        not data["rankEligible"]
        and data["basis"] == basis()
        and len(data["versions"]) == 5
        and len(data["geometry"]) == 4,
        "stale",
    )
    require({r[0] for r in data["files"]} == {"peers.csv.gz", "higher.csv"}, "incomplete tests")
    for name, n, key in data["files"]:
        p = folder / name
        require(sha(p.read_bytes()) == key and len(primary.initial.old.read(p)) == n, "changed " + name)
    return data


if __name__ == "__main__":
    build(*(Path(k) for k in sys.argv[1:]))
