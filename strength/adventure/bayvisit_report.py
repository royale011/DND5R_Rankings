"""Native records for the passage, including interrupted preparations. Never allocate missing awards."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import bayvisit_audit as audit
from . import bayvisit_batch as work
from . import bayvisit_window as clock
from . import gala_report as previous
from . import grid_policy as grid
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/bayvisit-20261224"
NAMES = ("episodes", "groups", "timing")
TAPE = "ledger.jsonl.xz"
CODES = {
    "bay-grasp-service-wand": [
        "7a5a0bb7ea20299042a1c872e78d2a9a3c4670cfd1805beac52d9455aa099a54",
        "37f92e82184aa6fd3920831b80673c29466501660844636983dd6481a83997c7",
    ],
    "bay-grasp-service-mundane": [
        "a398e20d3b01a609f37a4778c5f1e5ec533b126e75c60a6719cf1ad1316dbb75",
        "8b3f07172940c32b7e8c00e4e0c15637381eef75ada4f926bcedd0adbd0b538b",
    ],
    "bay-none-service-wand": [
        "03875c63bb4206cf019f0b65d22e3e6d98439b2dda2b8afd97c3fee2cc832779",
        "3ad76184992cbc54223d4e95fa456ae57dbc5345d7705fe306d47006daa3c35d",
    ],
    "bay-none-service-mundane": [
        "b7920e1017cdd90c155ec94b27833c04ecd19db3a6cb81595e02fbddb4114dad",
        "fe35c454ab73a80fa317dd5fb74979f959587c28f2bc08ac590ddac1907fc96f",
    ],
    "bay-none-pair-wand": [
        "468ef68b40b058487f27f082cc52cd146af3846d424dd90f18be3f1244616a33",
        "0151e609d9718ce0a8443444f4ecdd2be153dbcf16db8897ee196d5cb46f7071",
    ],
    "bay-none-pair-mundane": [
        "b96cd8883dbbe93727dff64c2b414faef1cf5d4e5e78095d80df8568f4e2d9e5",
        "d2f11fc98dd1848e3dd11217621965344c5f07fc2aac1780c8c1415bf45b2010",
    ],
}
FILES = (
    "edition.py",
    "storage.js.inc",
    "driver.js.inc",
    "window.py",
    "batch.py",
    "audit.py",
    "report.py",
)


def sources():
    manifest = previous.PUBLIC / "evidence.json"
    evidence = json.loads(manifest.read_bytes())
    require(
        all(evidence.get(k) == v for k, v in previous.sources().items()),
        "outdated parent",
    )
    table = previous.PUBLIC / "party.csv.gz"
    require(
        evidence["tables"][0] == [table.name, 20480, sha(table.read_bytes())],
        "changed reference",
    )
    chapter = previous.full.gem.gate.gear
    parts = (
        "/5/entries/5/entries/6",
        "/5/entries/5/entries/8",
        "/6/entries/4",
        "/6/entries/5",
        "/7/entries/0",
        "/7/entries/1",
        "/7/entries/2/entries/14",
    )
    for label, (_, script) in CODES.items():
        _, p, staff, magic = label.split("-")
        require(
            script == digest(work.ed.driver(p, staff == "service", magic == "wand")),
            "driver drift",
        )
    return {
        "schema": "bayvisit-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "programs": CODES,
        "prior": sha(manifest.read_bytes()),
        "chapter": {
            chapter.CH + "#" + chapter.DATA + k: digest(
                read(chapter.CH, chapter.DATA + k)
            )
            for k in parts
        },
        "sources": {p: sha((HERE / ("bayvisit_" + p)).read_bytes()) for p in FILES},
    }


def reference(name, ac):
    if name == "ward":
        return "ward"
    require(ac in (13, 15), "armor unavailable")
    if name.startswith("base"):
        return "ref-kit" if ac == 15 else "ref"
    return "kit" if ac == 15 else "control"


def calculate(load):
    info = sources()
    old = {
        (
            int(row["seed"]),
            int(row["repeat"]),
            row["mode"],
            row["plan"],
            row["arm"],
        ): row
        for row in data(previous.PUBLIC / "party.csv.gz")
    }
    cards = previous.full.gem.earlier.party()
    counts = Counter()
    rows = []
    due = {m: {} for m in grid.MODES}
    matched = {}
    outcomes = Counter()
    main = []
    times = {}
    for key, case, name, method, start, h, v, r, label, packet in work.cases(cards):
        seed, n, mode, plan = key
        k = (seed, n, plan, case, name)
        require(k not in due[mode], "duplicate visit")
        due[mode][k] = None
        stamp = digest(packet)
        b = load(label, stamp, packet)
        require(
            not b["rankEligible"] and [b["edition"], b["driver"]] == CODES[label],
            "wrong build",
        )
        require(
            packet["subject"] == ("Ref" if name.startswith("base") else "Wizard"),
            "wrong team",
        )
        status = audit.timings(method, case, packet, b)
        counts[label] += 1
        result = status["outcome"]
        outcomes[result] += 1
        row = dict(
            seed=seed,
            repeat=n,
            mode=mode,
            plan=plan,
            case=case,
            arm=name,
            method=method,
            **status,
            end=b["at"],
            stamp=stamp,
            trace=None,
            delivery=None,
            free=None,
            hp=b["body"][-1][2],
        )
        if result not in ("blocked", "contact"):
            ac = status["armor"]
            try:
                previous.audit.check(key, "pass", start, h, v, r, ac=ac)
            except grid.RangeConflict as err:
                due[mode][k] = str(err)
            previous.audit.observe(key, h, v, r, packet, b, binding=CODES[label])
            tag = reference(name, ac)
            ref = old[(*key, tag)]
            row.update(
                trace=digest([start, h, v, r]),
                delivery=int(b["award"]["handoff"] == 75),
                free=int(b["award"]["free"] == 25),
            )
            require(
                all(
                    str(row[f]) == ref[f]
                    for f in ("trace", "delivery", "free", "hp", "end", "armor")
                ),
                "different post-entry game",
            )
            if case == "quiet" and method != "cache":
                main.append(
                    {
                        x: int(ref[x])
                        for x in (
                            "entered",
                            "took",
                            "through",
                            "unconscious",
                            "hits",
                            "stable",
                            "far",
                        )
                    }
                    | row
                )
        if name != "ward":
            pair = (*key, case, method)
            match = tuple(
                row[x]
                for x in (
                    "trace",
                    "delivery",
                    "free",
                    "hp",
                    "end",
                    "given",
                    "identified",
                    "outcome",
                    "armor",
                    "post",
                )
            )
            if name.startswith("base"):
                matched[pair] = match
            else:
                require(matched.pop(pair) == match, "different common response")
        if not n:
            # Earlier visits differ by a few seconds between openings.
            # Keep that part in the individual records.
            visit = clock.CASES[case]
            item = dict(
                case=case,
                method=method,
                arrives=visit.arrival if visit else None,
                leaves=visit.end if visit else None,
                told=(visit.report() or {}).get("until") if visit else None,
                **{
                    x: y
                    for x, y in status.items()
                    if x not in ("left", "dropped", "soldier")
                },
            )
            require(
                times.setdefault((case, method), item) == item,
                "timing depends on an unrelated roll",
            )
        rows.append(row)
    require(
        not matched and len(rows) == 25024 and len(main) == 20480 and len(times) == 84,
        "missing group",
    )
    info.update(
        counts=dict(counts),
        outcomes=dict(outcomes),
        distance=grid.choose(due, lambda mode, k, f: grid.consistent(not f, f)),
    )
    require(info["distance"]["primary"] == "square", "review entire batch")
    return info, [rows, previous.aggregate(main), list(times.values())]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    for addr, _ in CODES.values():
        verify_bundle(root / "museum-code" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v.pop("q") == q, "request swapped")
            raw = encode([tag, key, v])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 100000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "episodes")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed ledger")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(tag, key, q):
            label, k, v = json.loads(next(f))
            require((tag, key) == (label, k), "wrong room")
            return v

        expected, rows = calculate(load)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "episodes" else "")
            and n == len(table)
            and sha((folder / file).read_bytes()) == s
            and data(folder / file)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()}
                for r in table
            ],
            "changed table",
        )
    return expected["counts"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
