"""V13 continuations. Count each launch once, never add alternative permissions together."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import gemstone_audit as audit
from . import gemstone_batch as runs
from . import grid_policy as grid
from . import outrun_report as road
from . import reacquire_report as former
from . import watchhouse_report as watch
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/gemstone-20261224"
SOURCES = (
    "audit.py",
    "room.py",
    "batch.py",
    "contact.js.inc",
    "service.py",
    "service.js.inc",
    "force.py",
    "force.js.inc",
    "report.py",
)
TAPE = "party.jsonl.xz"
TABLES = ("recovered", "openings")


def authority():
    root = former.PUBLIC
    facts = json.loads((root / "evidence.json").read_bytes())
    require(
        all(sha((root / z).read_bytes()) == a for z, n, a in facts["tables"]),
        "changed chase",
    )
    prev = json.loads((road.PUBLIC / "evidence.json").read_bytes())
    require(
        road.authority()["programs"] == prev["programs"]
        and facts["prior"] == sha((watch.PUBLIC / "evidence.json").read_bytes()),
        "changed bound",
    )
    pointers = [
        ("spells/spells-xphb.json", "/spell/14"),
        ("bestiary/bestiary-mm.json", "/monster/211"),
        ("book/book-xdmg.json", "/bookData/0/data/2/entries/3"),
        ("items.json", "/item/159"),
        ("items.json", "/item/764"),
        ("items.json", "/item/1730"),
        ("items.json", "/item/1965"),
    ]
    chapter = runs.gate.gear
    refs = {name + "#" + p: digest(read(name, p)) for name, p in pointers}
    for tail in (
        "/5/entries/5/entries/6",
        "/6/entries/4/entries/5",
        "/6/entries/4/entries/7",
        "/7/entries/2/entries/14",
        "/9/entries/0",
    ):
        refs[chapter.CH + "#" + chapter.DATA + tail] = digest(
            read(chapter.CH, chapter.DATA + tail)
        )
    return {
        "schema": "gemstone-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "content": refs,
        "editions": audit.EDITIONS,
        "sources": {f: sha((HERE / ("gemstone_" + f)).read_bytes()) for f in SOURCES},
        "edge": sha((road.PUBLIC / "evidence.json").read_bytes()),
        "prior": sha((root / "evidence.json").read_bytes()),
    }


def combine(rows):
    # The split is made by the first unresolved contact, not by
    # whether a given solution eventually succeeds.
    old = defaultdict(set)
    succeeded = defaultdict(Counter)
    for r in data(watch.PUBLIC / "holds.csv.gz"):
        if r["policy"] == "relief":
            k = (int(r["seed"]), r["mode"], r["plan"])
            old[k].add(int(r["repeat"]))
            succeeded[k]["delivered"] += int(r["delivery"])
    for r in data(former.PUBLIC / "episodes.csv.gz"):
        if r["arm"] == "relief" and r["policy"] == "follow":
            k = (int(r["seed"]), r["mode"], r["plan"])
            require(int(r["repeat"]) in old[k] and r["paired"], "unverified base")
            succeeded[k]["free"] += int(r["free"])
    extra = defaultdict(Counter)
    seen = defaultdict(set)
    for r in rows:
        if not r["pair"]:
            continue
        key = (r["seed"], r["mode"], r["plan"], r["policy"])
        require(
            r["repeat"] not in seen[key] and r["repeat"] not in old[key[:3]],
            "duplicate opening",
        )
        seen[key].add(r["repeat"])
        counts = extra[key]
        for name in (
            "took",
            "door",
            "help",
            "authorized",
            "forced",
            "attempts",
            "through",
            "edge",
            "clear",
            "reroute",
        ):
            counts[name] += r[name]
        counts["breach"] += int(r["attempts"] > 0)
    results = []
    require(len(old) == 32 and len(extra) == 128, "unmatched conditions")
    for (seed, mode, plan, policy), c in sorted(extra.items()):
        k = (seed, mode, plan)
        y = k + (policy,)
        require(seen[y] | old[k] == set(range(128)), "lost launch")
        results.append(
            dict(
                seed=seed,
                mode=mode,
                plan=plan,
                policy=policy,
                n=128,
                prior=len(old[k]),
                additional=len(seen[y]),
                before=succeeded[k]["delivered"],
                beforeFree=succeeded[k]["free"],
                **c,
            )
        )
    return results


def calculate(load):
    info = authority()
    rows = []
    counts = Counter()
    current = None
    faults = {m: {"gallery": None} for m in grid.MODES}
    for key, label, s, h, v, r, packets in runs.groups(
        runs.earlier.party(), runs.room.PLANS
    ):
        seed, n, mode, plan = key
        if current != key:
            cache = {}
            current = key
        try:
            staff, tests, forced = audit.check(key, label, s, h, v, r)
        except grid.RangeConflict as exc:
            faults[mode]["gallery"] = str(exc)
            continue
        fresh = []
        pair = []
        for seat, q in packets.items():
            e = q["expedition"]
            require(
                q["subject"] == seat
                and q["repeat"] == n
                and q["seed"] == seed
                and q["alternate"] == (mode == "alternating"),
                "substituted request",
            )
            group = audit.which(e) + "-" + plan
            stamp = digest(q)
            fresh.append(stamp)
            if stamp not in cache:
                record = load(group, stamp, q)
                cache[stamp] = audit.observe(key, h, v, r, q, record)
                counts[group] += 1
            pair.append(cache[stamp])
        if packets:
            require(
                len(pair) == 2 and pair[0] == pair[1], "different outcome across seats"
            )
        admit = next((e for e in h["log"] if e[1] == "arrival"), None)
        row = {
            "seed": seed,
            "repeat": n,
            "mode": mode,
            "plan": plan,
            "policy": label,
            "stop": s["stop"],
            "door": int(not s["hasEgg"]),
            "took": int(bool(h["owner"])),
            "picked": h["owner"],
            "start": h["start"],
            "end": h["at"],
            "hp": h["hp"],
            "arrived": admit[0] if admit else None,
            "staff": staff,
            "help": int(bool(staff)),
            "authorized": int(bool(admit and admit[5] and label == "pass")),
            "attempts": tests,
            "forced": int(forced),
            "through": int(bool(v)),
            "edge": int(bool(r)),
            "clear": int(bool(r and r["stop"] == "clear")),
            "later": r["stop"] if r else v["stop"] if v else h["stop"],
            "reroute": int(
                bool(
                    packets
                    and v
                    and "handover" in runs.handover(v, mode == "alternating")
                )
            ),
            "pair": digest(fresh) if fresh else None,
            "trace": digest([s, h, v, r]),
        }
        rows.append(row)
    info["distance"] = grid.choose(faults, lambda m, k, v: grid.consistent(not v, v))
    require(
        info["distance"]["primary"] == "square", "replace both ledgers in one batch"
    )
    info["unique"] = dict(counts)
    return info, [rows, combine(rows)]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external output",
    )
    for pairs in audit.EDITIONS.values():
        for v in pairs.values():
            verify_bundle(root / "museum-code" / v, v)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(group, key, q):
            v = json.loads((root / group / (key + ".json")).read_bytes())
            require(v.pop("q") == q, "stale experiment")
            row = encode([group, key, v])
            require(
                b"/tmp/" not in row and b"/home/" not in row and len(row) < 100000,
                "invalid record",
            )
            f.write(row + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "recovered")
        for k, t in zip(TABLES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["unique"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed receipt")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(group, key, q):
            g, k, body = json.loads(next(f))
            require((g, k) == (group, key), "unmatched receipt")
            return body

        check, rows = calculate(load)
        require(next(f, None) is None and check == info, "mismatched release")
    for k, table, (file, n, s) in zip(TABLES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "recovered" else "")
            and sha((folder / file).read_bytes()) == s
            and n == len(table)
            and data(folder / file)
            == [
                {key: str(v) if v is not None else "" for key, v in r.items()}
                for r in table
            ],
            "failed verification " + k,
        )
    return check["unique"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
