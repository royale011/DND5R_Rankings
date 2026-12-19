"""Reconstruct every outcome and compare complete openings, never best-of-arm."""

import argparse
import csv as reader
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import bearing_audit as audit
from . import bearing_defense as alarm
from . import bearing_ledger as ledger
from . import bearing_survival as life
from . import grid_policy as grid
from . import wing_report as old
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode
from .wing_staff import AU

PUBLIC = ledger.trials.PUBLIC
PRIOR = ledger.trials.PRIOR


def history(v):
    return {
        k: v[k]
        for k in (
            "turns",
            "legs",
            "watch",
            "hp",
            "temp",
            "jump",
            "spells",
            "location",
            "outcome",
            "after",
        )
    }


def describe(study, n, m, job, r):
    role, arm, tag, _q = job
    f = r["route"]
    e = r.get("escape")
    z = r.get("loss")
    root = f or {}
    step, stats = old.count("transfer", r)
    b = (root.get("course") or {}).get("book", {})
    stamp = b.get("stamp")
    shown = e or root
    receipt = (shown.get("course") or {}).get("book", {}).get("receipt")
    data = dict(
        study=study,
        grid=m,
        origin=n,
        seat=role,
        plan=arm,
        seed=r["seed"],
        arm=tag,
        reached=int(bool(f)),
        saw=stats["saw"],
        recorded=len(b.get("log", ())),
        fix=int(bool(b.get("fix"))),
        marked=int(bool(stamp)),
        valid=int(bool(stamp and stamp["bearing"])),
        relay=int(bool(receipt)),
        opening=root.get("outcome", r["first"]["stop"]),
        exit=(e or {}).get("status", ""),
        hp=shown.get("hp", ""),
        shield=int(bool(e and any(a["paid"] for a in e["log"]))),
        treat=int(bool(r.get("care"))),
        sensor=int(
            bool(
                r.get("visit")
                and (
                    (e and e["status"] == "ready")
                    or (study == "passage" and root["outcome"] == "back-without-view")
                )
            )
        ),
        ended=step if r.get("visit") else (e or z or {}).get("status", step),
        underPost=0,
        stoppedAbove=0,
        acid=0,
        impact=0,
        blocked20=0,
        stable=0,
        awake=0,
        again=0,
        postDown=0,
        confirmedDead=0,
        **{k: stats[k] for k in ("contact", "installed", "safe", "dead", "left")},
    )
    if z:
        end = z.get("second", z)
        data.update(
            acid=int(z["events"][0][2]["wet"]),
            impact=int(any(x[1] == "impact" for x in z["events"])),
            blocked20=sum(
                t == "save" and meta["face"] == 20 and pre[-1]
                for _, t, meta, pre, _ in z["events"]
            ),
            stable=int(end["condition"][3]),
            awake=int(bool(z["wake"])),
            again=int("second" in z),
            postDown=int((z.get("exit") or {}).get("status") == "down"),
            confirmedDead=int(end["condition"][4]),
        )
        if z.get("exit"):
            data["exit"] = z["exit"]["status"]
    require(
        data["safe"] + data["dead"] + data["left"] == 4 * data["contact"]
        and data["installed"] <= data["contact"]
        and data["relay"] <= data["valid"],
        "false attribution",
    )
    return data


def review(m, key, group):
    for (study, n, arm, tag), (job, r, data) in group.items():
        if study in ("track", "upper"):
            audit.movement(m, job, r)
            if study == "upper":
                data["underPost"], data["stoppedAbove"] = audit.clearance(m, r["route"])
                a = group["track", n, arm, "declared"][1]
                require(
                    r["visit"] == a["visit"]
                    or not r["visit"]
                    and not a["visit"]
                    or old.count(n, r) == old.count(n, a),
                    "changed disposition",
                )
                if a["route"]:
                    require(
                        a["route"]["course"] == r["route"]["course"],
                        "observation order",
                    )
            if tag in ("strict", "direction", "distance"):
                pre = group["track", n, arm, "confirmed"][1]["route"]
                require(
                    history(pre) == history(r["route"]) and not r["visit"],
                    "different physical event",
                )
            if tag == "incidental":
                pre = group["track", n, arm, "declared"][1]["route"]
                require(
                    history(pre) == history(r["route"]) and not r["visit"],
                    "unplanned bearing",
                )
        elif study == "passage":
            audit.movement(m, job, r)
            audit.clearance(m, r["route"])
            first = group["track", "transfer", arm, "declared"][1]["route"]
            check_passage(m, job, r, first)
        elif study == "posts":
            audit.movement(m, job, r)
            alarm.check(m, job, r)
        else:
            life.death(m, job, r, study == "follow")
            if study == "follow":
                low = group["loss", n, arm, tag][1]
                if not 18 <= r["route"]["i"] <= 35:
                    peer = {k: v for k, v in r["loss"].items() if k != "exit"}
                    require(peer == low["loss"], "unrelated altered recovery")
                if r["loss"].get("exit"):
                    alarm.check(m, job, r)


def check_passage(m, job, r, first):
    role, arm, _, q = job
    f = r["route"]
    first_sight = f["noticed"][0]
    direction = -1 if first["outcome"].startswith("seen-in-") else 1
    require(
        first_sight
        == {
            "post": first["outcome"][-2:],
            "i": first["i"],
            "dir": direction,
            "at": first["at"],
        }
        and f["legs"][: len(first["legs"])] == first["legs"]
        and f["hides"][: len(first["hides"])] == first["hides"],
        "changed before sighting",
    )
    retry = f["outcome"] == "back-without-view" and role == AU
    require(bool(r["visit"]) == (retry or f["outcome"] == "reported"), "wrong fallback")
    if retry:
        visit = r["visit"]
        n = visit.get("first", visit)["prior"]["next"]
        treatment = r["care"]
        require(
            f["location"] == "cove"
            and f["hp"] > 0
            and f["jump"]
            and not f["picture"]
            and treatment
            and treatment["hit"]["rank"] == 1
            and treatment["hp"] == f["hp"]
            and treatment["after"] == audit.prior.carry.spell(treatment["before"], 1)
            and n["before"] == f["after"]
            and n["bardBefore"] == treatment["after"],
            "unpaid second attempt",
        )
        audit.prior.sensor(m, ("sensor", role, arm, r["seed"]), q, visit)
    else:
        require(not r["care"], "free care")


def supplemented(rows):
    entries = {
        (r["grid"], r["seed"], r["arm"]): r
        for r in rows
        if r["study"] in ("posts", "passage") and r["seat"] == AU
    }
    updates = []
    with (PRIOR / "recovery.csv").open(encoding="utf-8-sig") as src:
        for case in reader.DictReader(src):
            m = case["grid"]
            seed = int(case["seed"])
            row = {
                "grid": m,
                "seed": seed,
                "first": case["stop"],
                "eye": case["eye"],
                "before": case["withCare"],
            }
            for tag in ("escape", "reserve", "pass"):
                changed = entries.pop((m, seed, tag), None)
                require(
                    bool(changed) == case["stop"].startswith("seen-in-"),
                    "wrong retry eligibility",
                )
                row[tag] = changed["ended"] if changed else case["withCare"]
                row[tag + "HP"] = changed["hp"] if changed else ""
            updates.append(row)
    require(not entries and len(updates) == 128, "repeated attempt")
    return updates


def policies(rows):
    """No averaging over GM decisions. Join the matching contingent outcomes."""

    def key(r):
        return r["grid"], r["seat"], r["plan"], r["seed"]

    active = {key(r): r for r in rows if r["study"] == "posts" and r["arm"] == "escape"}
    calm = {key(r): r for r in rows if r["study"] == "passage"}
    require(
        active.keys() == calm.keys() and len(active) == 82, "different exposure groups"
    )
    retry = {(x["grid"], int(x["seed"])): x for x in supplemented(rows)}
    out = []
    for r in rows:
        if r["study"] != "upper" or r["plan"] == "missing":
            continue
        m, seat, arm, seed = key(r)
        intercepted = r["opening"].startswith("seen-")
        require(intercepted == (key(r) in active), "contact before departure")
        a = active.pop(key(r), r)
        b = calm.pop(key(r), r)
        if seat == AU:
            lookup = retry[m, seed]
            first, second = lookup["escape"], lookup["pass"]
        else:
            first, second = a["ended"], b["ended"]
        out.append(
            {
                "grid": m,
                "seat": seat,
                "plan": arm,
                "seed": seed,
                "exposed": int(intercepted),
                "first": r["opening"],
                "alert": first,
                "passage": second,
                "alertHP": a["hp"],
                "passageHP": b["hp"],
                "alertDelivery": int(first == "installed"),
                "passageDelivery": int(second == "installed"),
                "change": int(second == "installed") - int(first == "installed"),
            }
        )
    require(len(out) == 640 and not active and not calm, "unmatched attempt")
    return out


def paired(rows):
    cohorts = defaultdict(dict)
    for row in rows:
        if row["study"] != "track" or row["plan"] != "survey":
            continue
        cohorts[row["grid"], row["seat"], row["seed"]][row["arm"]] = row
    for (m, seat, seed), arms in cohorts.items():
        if "confirmed" not in arms:
            continue
        require(set(arms) == set(ledger.trials.ARMS), "unmatched pressure")
        yield dict(
            grid=m,
            seat=seat,
            seed=seed,
            **{
                a + "_" + k: v[k]
                for a, v in arms.items()
                for k in ("opening", "relay", "installed", "hp")
            },
        )


def render(read):
    ledger.parents.cache_clear()
    out = {}
    rows = []
    batches = {m: defaultdict(dict) for m in grid.MODES}
    heads = {}
    ref = json.loads((PRIOR / "summary.json").read_bytes())
    for k, sig in ref["files"].items():
        if k == "recovery.csv" or k.split("-")[0].split(".")[0] in (
            "posts",
            "transfer",
            "muster",
            "care",
        ):
            require(sha((PRIOR / k).read_bytes()) == sig, "changed ancestor evidence")
    for name in ledger.MODULES:
        parts = read(name)
        heads[name] = parts[0]["info"][1]
        out.update(ledger.old.files(name, *parts))
        for n, m, job, base, r in ledger.unpack(name, *parts):
            role, arm, tag, _q = job
            audit.base_check(n, m, job, base, r)
            group = batches[m][role, r["seed"]]
            key = name, n, arm, tag
            require(key not in group, "duplicate")
            data = describe(name, n, m, job, r)
            group[key] = job, r, data
            rows.append(data)
    for n, m, uid, native, low, hi, *_ in heads["follow"]:
        require(
            any(h[:4] == [n, m, uid, native] and h[-2] == low for h in heads["loss"])
            and any(
                h[1] == m and h[3] == native and h[-2] == hi for h in heads["upper"]
            ),
            "lost antecedent",
        )
    ancestor = json.loads((PRIOR / "care.json").read_bytes())[0]["info"][1]
    for n, m, uid, native, hi, care, *_ in heads["passage"]:
        require(
            any(h[:4] == [n, m, uid, native] and h[-2] == hi for h in heads["upper"])
            and any(h[0] == m and h[3] == native and h[-2] == care for h in ancestor),
            "wrong flight",
        )
    require(all(len(batch) == 192 for batch in batches.values()), "unpaired openings")
    decision = grid.choose(batches, review)
    totals = defaultdict(Counter)
    for r in rows:
        bucket = totals[
            r["study"], r["grid"], r["origin"], r["seat"], r["plan"], r["arm"]
        ]
        bucket["rows"] += 1
        bucket.update(
            {
                k: v
                for k, v in r.items()
                if type(v) is int and k not in ("hp", "recorded", "seed")
            }
        )
    pairs = list(paired(rows))
    require(
        Counter(a["grid"] for a in pairs) == {"square": 60, "alternating": 64},
        "wrong exposure population",
    )
    out.update(
        {
            "cases.csv": csv(rows),
            "matched.csv": csv(pairs),
            "recovery.csv": csv(supplemented(rows)),
            "policies.csv": csv(policies(rows)),
            "groups.csv": csv(
                [
                    dict(study=s, grid=m, origin=n, seat=k, plan=p, arm=t, **v)
                    for (s, m, n, k, p, t), v in totals.items()
                ]
            ),
        }
    )
    out["summary.json"] = encode(
        {
            "cases": ledger.COUNTS,
            "records": len(rows),
            "grid": decision,
            "rankEligible": False,
            "scope": "2D-level-10-fixed-bard-declared-measurement",
            "prior": sha((PRIOR / "summary.json").read_bytes()),
            "programs": {
                n: digest(module.protocol()) for n, module in ledger.MODULES.items()
            },
            "checks": {
                p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("bearing_*.py"))
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    ledger.parents.cache_clear()
    return out


def verify(path=PUBLIC):
    out = render(lambda n: ledger.old.parse(path, n))
    require(
        {p.name for p in path.iterdir()} == set(out)
        and all((path / n).read_bytes() == b for n, b in out.items()),
        "stale evidence",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    args = p.parse_args()
    if args.generate:
        src, dest = args.generate
        require(
            not dest.exists() and not dest.resolve().is_relative_to(ROOT),
            "new external output",
        )
        payload = render(lambda n: ledger.read(src, n))
        for k, b in payload.items():
            write(dest / k, b)
        result = json.loads(payload["summary.json"])
    else:
        result = verify()
    print(result["grid"], result["records"])
