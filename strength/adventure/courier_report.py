"""Trace the two physical objects; retain interruptions, alternative orders and totals."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cavern_sources
from . import courier_audit as audit
from . import courier_replay as replay
from . import courier_sight as ranges
from . import courier_trials as trial
from . import grid_policy as grid
from . import harbour_bundle as archive
from . import signal_ledger as ledger
from . import tabletop_archive as former
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = trial.PUBLIC


def source():
    refs = cavern_sources.evidence()
    for lang in ("src", "cn"):
        folder = ROOT / ("5etools-" + lang) / "data"
        chapter = json.loads(
            (folder / "adventure/adventure-drde-bts.json").read_bytes()
        )["adventureData"][0]["data"][1]["entries"][7]["entries"]
        monsters = json.loads((folder / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ]
        rules = json.loads((folder / "book/book-xdmg.json").read_bytes())

        def entries(x):
            if isinstance(x, dict):
                if x.get("id") in ("0c9", "0ca") and x.get("page") == 45:
                    yield x
                for v in x.values():
                    yield from entries(v)
            if isinstance(x, list):
                for v in x:
                    yield from entries(v)

        lines = list(entries(rules))
        require(len(lines) == 2, "missing line of sight or cover")
        sections = chapter[6]["entries"]
        require(
            sections[13]["id"] == "2e6"
            and sections[12]["id"] == "2e4"
            and sections[9]["id"] == "2dd",
            "different rooms",
        )
        refs[lang] = {
            "map": digest(chapter[0]["images"][0]),
            "features": digest(chapter[:6]),
            "rooms": {i: digest(sections[i]) for i in (1, 2, 3, 4, 6, 9, 12, 13)},
            "monsters": {i: digest(monsters[i]) for i in (5, 114, 332, 458)},
            "sight": {x["id"]: digest(x) for x in lines},
        }
    return refs


def earlier():
    base = trial.prior.base.PUBLIC
    hashes = json.loads((base / "summary.json").read_bytes())["files"]
    rows = {}
    for name in ("plain", "scout"):
        data = former.read(base, name)
        require(
            all(sha(b) == hashes[k] for k, b in data.items()), "stale first delivery"
        )
        for m, j, r in former.restore(data, name, None):
            if j[3] != "mixed":
                continue
            key = trial.prior.base.identity(m, j)
            require(key not in rows, "repeated test slot")
            rows[key] = (audit.prefix(r), r["first"]["stop"])
    require(len(rows) == 1280, "unpaired team")
    return rows


def summarize(r):
    z = r["carrierTest"]
    b = z["room"]
    actor = b["id"]
    f = r["route"]
    stop = f.get("status", f.get("outcome"))
    events = b["events"]
    body = b["room"]
    air = actor == "wizard"
    seat = next(a for a in r["final"] if a["id"] == actor)
    arrival = b["arrived"]
    entered = arrival is not None
    paid = bool(b["carry"])
    delivered = z["installed"]
    bear = next((v for v in events if v["op"] == "drop"), None)
    room = body["tape"] if entered else []
    price = next((e for e in events if e["op"] == "identify"), None)
    return {
        "first": 1,
        "arrived": int(entered),
        "checked": int(bool(price and price["token"])),
        "took": int(paid),
        "exitedRoom": int(b["completed"]),
        "breath": int(any(x[2] == "breath" for x in room)),
        "dropped": int(bool(bear)),
        "down": int(not seat["hp"]),
        "atCove": int(z["before"][1][1] == "cove" and z["before"][1][2] == actor),
        "installed": int(delivered),
        "spentAtGate": arrival["spent"] if entered else "",
        "timeAtGate": arrival["t"] if entered else "",
        "leave": z["depart"] or "",
        "return": z["returned"] or "",
        "install": z["at"] if delivered else "",
        "groundAcid": sum(x["op"] == "acid" for x in f.get("log", []))
        if not air
        else 0,
        "heldAtBank": int(any(x["op"] == "pause" for x in f.get("log", []))),
        "endHP": seat["hp"],
        "site": z["before"][1][1],
        "owner": z["before"][1][2] or "",
        "end": stop,
        "actor": actor,
        "shapeUses": (f["before"]["wild"] - seat["wild"]) if air else 0,
    }


STAT = (
    "first",
    "arrived",
    "checked",
    "took",
    "exitedRoom",
    "breath",
    "dropped",
    "down",
    "atCove",
    "installed",
    "groundAcid",
    "heldAtBank",
    "shapeUses",
)
ORDER = ("grid", "batch", "seat", "plan", "order")


def panels(benchmark, attempts):
    rows = []
    groups = defaultdict(list)
    for k, (_, state) in sorted(benchmark.items()):
        m, _, seat, plan, seed = k
        choices = (
            ["search", "match"]
            if seat != "Ref"
            else [
                a + "-" + mode
                for a in ("rogue", "cleric")
                for mode in ("working", "watched", "bank", "match")
            ]
        )
        batch = "prior" if seed < 350000000 else "check"
        for choice in choices:
            pre = {
                "grid": m,
                "batch": batch,
                "seat": seat,
                "plan": plan,
                "order": choice,
                "seed": seed,
            }
            first = state == "returned"
            if first:
                obs = attempts.pop((k, choice))
                row = {**pre, **obs}
            else:
                row = {**pre, **{f: 0 for f in STAT}, "end": "first-" + state}
            rows.append(row)
            groups[m, batch, seat, plan, choice].append(row)
    require(not attempts, "extra delivery")
    # Entries with no second trip have no last known HP, holder or time of their own.
    fields = list(dict.fromkeys(q for x in rows for q in x))
    details = [{k: x.get(k, "") for k in fields} for x in rows]
    totals = []
    for k, items in sorted(groups.items()):
        require(
            len(items) == len({x["seed"] for x in items}) == 64, "different denominator"
        )
        totals.append(
            {
                **dict(zip(ORDER, k, strict=True)),
                "n": len(items),
                **{col: sum(row[col] for row in items) for col in STAT},
            }
        )
    references = {
        (v["grid"], v["seed"], v["order"]): v for v in rows if v["seat"] == "Ref"
    }
    paired = []
    for row in rows:
        if row["seat"] == "Ref":
            continue
        control = "-match" if row["order"] == "match" else "-bank"
        other = {
            k: references[(row["grid"], row["seed"], k + control)]["installed"]
            for k in ("rogue", "cleric")
        }
        paired.append(
            {
                **{k: row[k] for k in (*ORDER, "seed", "installed")},
                **other,
                "versusGuide": row["installed"] - other["rogue"],
                "versusGuard": row["installed"] - other["cleric"],
            }
        )
    return details, totals, paired


def render(load, patch):
    benchmark = earlier()
    results = {}
    counts = Counter()
    checked = Counter()
    # Both grids retain every previously verified start, even where
    # one team failed to recover the first stone and could not leave.
    faults = {m: defaultdict(list) for m in grid.MODES}
    for opening in benchmark:
        faults[opening[0]][opening[-1]]
    require(all(len(v) == 128 for v in faults.values()), "unpaired starting cohort")
    corpus = {"clearance.json": patch}
    seen = {}
    rays = []
    for tag in archive.EXTRA:
        data = load(tag)
        corpus.update(data)
        trials = (
            replay.revised(data, patch, checked)
            if tag == "courier"
            else archive.restore(data, tag)
        )
        for k, j, r in trials:
            m = k[0]
            base = trial.prior.base.identity(m, j)
            require(
                benchmark[base] == (audit.prefix(r), "returned"),
                "different first sapphire",
            )
            faults[m][r["seed"]]
            try:
                audit.check(m, j, r)
                ranges.check(m, r)
            except grid.RangeConflict as err:
                faults[m][r["seed"]].append(str(err))
            log = r["carrierTest"]["room"]
            obs = summarize(r)
            if tag == "outside":
                require(
                    not log["arrived"]
                    and not r["route"]["join"]
                    and not obs["installed"],
                    "changed before diversion",
                )
                methods = trial.POLICIES
            elif tag == "courier":
                require(log["policy"] == k[-1] and log["arrived"], "missing approach")
                methods = [k[-1]]
                arrival = log["arrived"]
                same = digest(
                    [
                        arrival,
                        r["route"]["join"],
                        r["route"]["hides"][0],
                        log["events"][:2],
                    ]
                )
                require(
                    seen.setdefault(base, same) == same,
                    "choice made after an earlier divergence",
                )
                for event in log["room"]["tape"]:
                    if event[2] != "cover":
                        continue
                    v = event[4]
                    rays.append(
                        {
                            "grid": m,
                            "seat": j[0],
                            "plan": j[1],
                            "seed": r["seed"],
                            "order": k[-1],
                            "turn": event[0],
                            "effect": event[3],
                            "x": v["from"][0],
                            "y": v["from"][1],
                            "height": v["from"][2],
                            "center": int(v["center"]),
                            "corners": v["lines"],
                            "bonus": v["bonus"],
                        }
                    )
            else:
                methods = [k[1] + "-" + k[2]]
            for method in methods:
                require((base, method) not in results, "duplicated role")
                results[base, method] = obs
            counts[tag] += 1

    def reject(m, k, errors):
        if errors:
            raise grid.RangeConflict(str(errors[0]))

    choice = grid.choose(faults, reject)
    require(not choice["quarantined"], "withhold failed measurements")
    details, totals, pairs = panels(benchmark, results)
    for name, table in (
        ("delivery", details),
        ("groups", totals),
        ("paired", pairs),
        ("lines", rays),
    ):
        corpus[name + ".csv"] = csv(table)
    corpus["sources.json"] = encode(source())
    corpus["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": choice,
            "counts": counts,
            "clearance": checked,
            "seeds": 128,
            "entered": len(seen),
            "scope": "2D mixed roster, first physical sortie, held loose gem, continued initiative",
            "files": {n: sha(v) for n, v in corpus.items()},
            "code": {
                p.name: sha(p.read_bytes())
                for p in sorted(HERE.glob("courier_*"))
                if p.is_file()
            },
            "inputs": {
                n: sha((root / "summary.json").read_bytes())
                for n, root in (
                    ("scout", trial.prior.base.PUBLIC),
                    ("cavern", trial.prior.PUBLIC),
                    ("harbour", trial.edition.posts.PUBLIC),
                )
            },
        }
    )
    return corpus


def verify(root=PUBLIC):
    data = render(
        lambda name: ledger.read(root, name), (root / "clearance.json").read_bytes()
    )
    require(
        {f.name for f in root.iterdir()} == set(data)
        and all((root / n).read_bytes() == b for n, b in data.items()),
        "stale mixed comparison",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        folder, dst = a.generate
        require(
            not dst.exists() and not dst.resolve().is_relative_to(ROOT),
            "new external output only",
        )
        data = render(
            lambda name: archive.pack(folder / name, name),
            (folder / "clearance/clearance.json").read_bytes(),
        )
        for name, b in data.items():
            write(dst / name, b)
        print(json.loads(data["summary.json"])["counts"])
    else:
        print(verify()["counts"])
