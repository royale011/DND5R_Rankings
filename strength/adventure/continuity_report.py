"""Publish comparisons while keeping raw campaign states outside the synced worktree."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import continuity_audit as audit
from . import continuity_column as column
from . import continuity_faces as faces
from . import continuity_late as late
from . import continuity_previous as previous
from . import continuity_start as start
from . import continuity_trials as earlier
from . import grid_policy as grid
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = previous.NOTES / "continuity-20261220"
PINS = HERE / "continuity_sources.json"
DETAIL = {"handoff", "saves", "incoming", "tape"}
TABLES = DETAIL | {"clock", "scope", "previous", "cave", "column", "route", "kas", "chime", "pairs"}


def code():
    return {
        p.name: sha(p.read_bytes())
        for p in sorted(HERE.glob("continuity*"))
        if p.suffix in (".py", ".mjs", ".inc")
    }


def verify():
    pins = json.loads(PINS.read_bytes())
    for file, path, proof in pins["sources"]:
        require(digest(read(file, path)) == proof, "source changed " + file + path)
    for file, h in pins["files"].items():
        require(sha((ROOT / file).read_bytes()) == h, "parent changed " + file)
    return pins


def public(folder=PUBLIC):
    m = json.loads((folder / "audit.json").read_bytes())
    require(
        m["code"] == code() and m["sources"] == sha(PINS.read_bytes()) and m["rankEligible"] is False,
        "changed records",
    )
    expected = {k + (".csv.gz" if k in DETAIL else ".csv") for k in TABLES}
    for k, n, h in m["tables"]:
        require(k in expected and n > 0 and sha((folder / k).read_bytes()) == h, "changed " + k)
        expected.remove(k)
    require(not expected, "incomplete dossier")
    return m


def columns(d, tab, expected):
    previousArm = {}
    for name in ("column", "faces"):
        f = column if name == "column" else faces
        for side in ("camp", "old"):
            data = json.loads((d / name / side).read_bytes())
            require(digest(data) == expected[name + "/" + side], "unidentified column")
            a = data["results"]
            require([x["q"] for x in a] == f.questions(), "incomplete policy")
            for i, r in enumerate(a):
                q = r["q"]
                p = r.get("price")
                eligible = side == "camp"
                s = r["start"]
                require(
                    r["t"] == q["feet"] // 20 * 6
                    and r["order"] == 0
                    and r["t"] < r["opened"] < r["end"] < 86400,
                    "misplaced order",
                )
                require(
                    r["guards"] == 2
                    and r["paid"] + r["delivered"] == 1000
                    and r["spellPassengers"] == 0
                    and not r["rankEligible"],
                    "unverified reception",
                )
                require(
                    all(a[1] - a[0] == (0 if eligible else 3) and a[2] == 17 for a in s.values())
                    and s["cleric"][4] == eligible
                    and all(s[k][3][0] == 3 + int(eligible) for k in ("cleric", "wizard"))
                    and s["warlock"][-1] == ("ready" if eligible else "used"),
                    "invented effort",
                )
                if p:
                    high = q["spokesperson"] == "warlock"
                    (face,) = p["faces"]
                    require(
                        (name != "faces" or face == i % 20 + 1)
                        and p["modifier"] == (11 if high else 6)
                        and p["minimum"] == (1 if high else 10)
                        and p["dc"] == 20
                        and p["success"] == (face >= (9 if high else 14))
                        and not r["debt"]
                        and r["paid"] == (250 if p["success"] else 500),
                        "different offer",
                    )
                else:
                    require(r["paid"] == 0 and r["debt"], "forgiven debt")
                resp = {k: v for k, v in r.items() if k != "start"}
                if eligible:
                    previousArm[name, i] = resp
                else:
                    require(resp == previousArm[name, i], "historical sensitivity")
                tab.append(
                    {
                        "test": name,
                        "origin": side,
                        "role": q["spokesperson"],
                        "method": q["term"],
                        "seed": q["seed"],
                        "feet": q["feet"],
                        "bridge": r["t"],
                        "open": r["opened"],
                        "last": r["end"],
                        "face": p["faces"][0] if p else None,
                        "paid": r["paid"],
                        "debt": int(r["debt"]),
                        "received": r["delivered"],
                        "guards": r["guards"],
                        "score": round(r["score"] * 100, 4),
                        "proof": r["receipt"],
                    }
                )


def readLate(d, name, pins):
    f = d / name
    files = sorted(f.glob("*.gz"), key=lambda k: int(k.stem))
    key = (f / "program").read_text()
    verify_bundle(f / key, key)
    a = [r for file in files for r in json.loads(gzip.decompress(file.read_bytes()))]
    require(
        [key, digest(a)] == pins[name] and len(a) == len({b["key"] for b in a}), "unregistered combat " + name
    )
    return {r["key"]: r for r in a}


def validated(d, tables, pins):
    m = json.loads((d / "checked" / "manifest.json").read_bytes())
    require(m == pins["march"], "changed treatment")
    arm = readLate(d, "instrument", pins)
    other = readLate(d, "mercy", pins)
    sequential = readLate(d, "late", pins)
    require(arm.keys() == other.keys() == sequential.keys(), "unpaired branches")
    for k, a in arm.items():
        b = other[k]
        count = audit.combat(a, b)
        require(a["opening"] == sequential[k]["opening"], "changed baseline")
        tables["tape"].append(
            {
                "key": k,
                "seed": a["seed"],
                "policy": a["mode"],
                "actions": count,
                "charged": len(a["magic"]),
                "pulls": len(a["pulls"]),
                "stop": a["stop"] or "",
                "spoke": int(a["informed"]),
                "after": int(b["informed"]),
                "loss": int(a["finalHP"] == 0),
                "wakeSeconds": b["mercy"][1][1] - b["mercy"][0][1] if len(b["mercy"]) == 3 else None,
                "wakeHP": b["mercy"][1][4] if len(b["mercy"]) == 3 else None,
                "turns": json.dumps(a["chances"], separators=(",", ":")),
                "pressure": json.dumps(a["edge"], separators=(",", ":")),
                "rolls": digest(a["rolls"]),
                "direct": a["trace"],
                "mercy": b["trace"],
                "prior": sequential[k]["trace"],
            }
        )
    groups = defaultdict(Counter)
    pairs = defaultdict(Counter)
    used = set()
    slots = defaultdict(Counter)
    grids = {mode: {} for mode in grid.MODES}
    for mode in grid.MODES:
        for cohort in earlier.PARTIES:
            name = cohort + "-" + mode
            raw = json.loads(gzip.decompress((d / "checked" / (name + ".gz")).read_bytes()))
            require(
                digest(raw) == m["files"][name] and [r["q"] for r in raw] == earlier.questions(cohort),
                "lost exposure",
            )
            for i, r in enumerate(raw):
                audit.approach(r)
                require((r["spec"]["grid"], r["spec"]["cohort"]) == (mode, cohort), "wrong party")
                grids[mode][cohort, i] = r
                q = r["q"]
                plan = (
                    "dash-safe"
                    if q["care"] and q["dash"]
                    else "safe"
                    if q["care"]
                    else "dash"
                    if q["dash"]
                    else "move"
                )
                who = r["line"][1]
                receipt = r["digest"]
                for k, id_, before, amount, hp, rolls, old, now, at in r["damage"]:
                    tables["saves"].append(
                        {
                            "mode": mode,
                            "seed": q["seed"],
                            "second": who,
                            "plan": plan,
                            "phase": q["phase"],
                            "actor": id_,
                            "round": k + 1,
                            "at": at,
                            "before": before,
                            "damage": amount,
                            "after": hp,
                            "save": rolls[0] if rolls else None,
                            "lost": int(bool(old and not now)),
                            "witness": receipt,
                        }
                    )
                b = r["end"]
                tables["incoming"].append(
                    {
                        "mode": mode,
                        "cohort": cohort,
                        "second": who,
                        "plan": plan,
                        "rest": int(q["rest"]),
                        "phase": q["phase"],
                        "seed": q["seed"],
                        "at": r["scoreAt"],
                        "arrival": int(r["reached"]),
                        "lost": int(r["broken"]),
                        "hp": sum(v["hp"] for v in b.values()),
                        "slot1": sum(v["slots"][0] for v in b.values() if v["slots"]),
                        "cloak": b["Wizard"]["slots"][4],
                        "inspiration": b.get("Bard", {}).get("song", ""),
                        "recovery": int("recovery" in b["Wizard"]["used"]),
                        "witness": receipt,
                    }
                )
                for batch in ["all", "first" if q["seed"] < 90000000 else "second"]:
                    counts = groups[mode, cohort, who, plan, int(q["rest"]), batch]
                    counts.update(
                        n=1,
                        hit=len(r["damage"]),
                        exposed=int(bool(r["damage"])),
                        loss=r["broken"],
                        arrived=r["reached"],
                        elapsed=r["seconds"],
                        hidden=sum(r["attempts"].values()),
                        one=sum(v["slots"][0] for v in b.values() if v["slots"]),
                        fifth=b["Wizard"]["slots"][4],
                        song=b.get("Bard", {}).get("song", 0),
                        recovery=int("recovery" in b["Wizard"]["used"]),
                    )
                if cohort != "same":
                    continue
                keys = late.cases([r])
                link = {k["mode"]: k["key"] for k in keys}
                route = {
                    "mode": mode,
                    "second": who,
                    "plan": plan,
                    "seed": q["seed"],
                    "phase": q["phase"],
                    "at": r["scoreAt"],
                    "arrived": int(r["reached"]),
                }
                route.update({key: link.get(key, "") for key in late.PLANS})
                if keys:
                    used.update(link.values())
                    arrival = audit.handoff(
                        r, late.handoff(r), [arm[link[key]] for key in ("current", "wounds")]
                    )
                    proof = arrival.witness
                else:
                    proof = ""
                tables["handoff"].append(dict(**route, proof=proof))
                for stage in (q["phase"], -1):
                    row = pairs[mode, who, plan, stage]
                    row.update(n=1, pending=int(not keys))
                    if keys:
                        x, y = link["current"], link["wounds"]
                        for group, paths in (("old", sequential), ("ordered", arm), ("mercy", other)):
                            diff = int(paths[y]["informed"]) - int(paths[x]["informed"])
                            row[group + "Plus"] += int(diff > 0)
                            row[group + "Minus"] += int(diff < 0)
                    for policy in late.PLANS:
                        c = slots[mode, who, plan, stage, policy]
                        c.update(n=1)
                        if not keys:
                            continue
                        k = link[policy]
                        a = arm[k]
                        target = other[k]
                        ids = {v[0] for v in a["chances"]}
                        c.update(
                            admitted=1,
                            seal=a["sealed"],
                            informed=a["informed"],
                            spared=target["informed"],
                            cost=a["wind"],
                            loss=int(a["stop"] is not None),
                            mass=sum(e[2] == "Mass Heal" for e in a["magic"]),
                            hour=int(bool(ids)),
                            zero=int(a["finalHP"] == 0),
                            before=sequential[k]["informed"],
                        )
                        for owner in audit.IDS:
                            c[owner] += int(owner.title() in ids)
                            c["extra" + owner] += int(owner.title() in ids and not a["informed"])
    require(used == arm.keys(), "unused later control")
    for (m, party, second, p, rest, batch), c in sorted(groups.items()):
        tables["route"].append(dict(grid=m, cohort=party, second=second, plan=p, rest=rest, batch=batch, **c))
    for (m, who, p, h, k), c in sorted(slots.items()):
        b = {"grid": m, "second": who, "plan": p, "phase": h, "rule": k}
        tables["kas"].append(
            dict(
                **b,
                **{
                    t: c[t]
                    for t in (
                        "n",
                        "admitted",
                        "seal",
                        "informed",
                        "spared",
                        "cost",
                        "loss",
                        "mass",
                        "zero",
                        "before",
                    )
                },
            )
        )
        tables["chime"].append(
            dict(
                **b,
                admitted=c["admitted"],
                anyone=c["hour"],
                **{t: c[t] for t in audit.IDS + ["extra" + t for t in audit.IDS]},
            )
        )
    for (m, who, p, h), r in sorted(pairs.items()):
        tables["pairs"].append(
            dict(
                grid=m,
                second=who,
                plan=p,
                phase=h,
                n=r["n"],
                pending=r["pending"],
                **{k + j: r[k + j] for k in ("old", "ordered", "mercy") for j in ("Plus", "Minus")},
            )
        )
    return grid.choose(grids, audit.geometry)


def build(work, out):
    require(
        not out.exists()
        and not work.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "outside only",
    )
    pins = verify()
    tables = defaultdict(list)
    tables["scope"] = start.coverage()
    tables["clock"] = start.chime_panel()
    tables["previous"] = previous.legacy()
    require(pins["first"] == sha((work / "first.jsonl").read_bytes()), "different first-level trace")
    tables["cave"] = previous.crossings(work / "first.jsonl")
    columns(work, tables["column"], pins["columns"])
    selection = validated(work, tables, pins)
    require(set(tables) == TABLES, "incomplete reporting")
    out.mkdir()
    note = {
        "rankEligible": False,
        "code": code(),
        "sources": sha(PINS.read_bytes()),
        "grid": selection,
        "tables": [save(out, k, tables[k], compress=k in DETAIL) for k in sorted(tables)],
    }
    (out / "audit.json").write_bytes(encode(note) + b"\n")
    print(public(out)["grid"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
