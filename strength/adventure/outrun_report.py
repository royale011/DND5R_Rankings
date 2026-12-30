"""Rebuild the boundary and active grips without importing an unresolved score."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import outrun_audit as audit
from . import outrun_batch as batch
from . import outrun_foot as foot
from . import outrun_grips as grips
from . import outrun_stats as stats
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/outrun-20261224"
PARENT = batch.source.PUBLIC
PROGRAMS = (
    "audit.py",
    "bounds.py",
    "stride.py",
    "report.py",
    "contact.py",
    "gate.py",
    "batch.py",
    "grips.py",
    "stats.py",
    "foot.py",
)
TAPE = "native.jsonl.xz"
NAMES = ("line", "control", "landing")


def authority():
    prev = PARENT / "evidence.json"
    prior = json.loads(prev.read_bytes())
    require(
        batch.source.build_info()
        == {
            k: v
            for k, v in prior.items()
            if k not in ("distance", "native", "tables", "tape")
        }
        and all(
            sha((PARENT / file).read_bytes()) == s for file, n, s in prior["tables"]
        ),
        "changed pursuit",
    )
    docs = {
        f + "#" + ptr: digest(read(f, ptr))
        for f, ptr in [
            ("bestiary/bestiary-mm.json", "/monster/211"),
            ("bestiary/bestiary-xmm.json", "/monster/232"),
            ("trapshazards.json", "/hazard/22"),
            ("conditionsdiseases.json", "/condition/23"),
            ("variantrules.json", "/variantrule/38"),
            ("variantrules.json", "/variantrule/56"),
            ("variantrules.json", "/variantrule/142"),
            ("spells/spells-xphb.json", "/spell/86"),
        ]
    }
    return {
        "schema": "outrun-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "parent": sha(prev.read_bytes()),
        "sources": docs,
        "native": {"street": batch.earlier.CODE, "contact": grips.CODES},
        "programs": {k: sha((HERE / ("outrun_" + k)).read_bytes()) for k in PROGRAMS},
        "boundTests": audit.bounds(),
    }


def calculate(load):
    info = authority()
    tally = Counter()
    cards = batch.earlier.old.party()
    current = None
    end = []
    contact = []
    fallen = []
    faults = {mode: {"motion": None} for mode in grid.MODES}
    for key, variant, policy, arm, x, r, p, packets in batch.frames():
        if current != key:
            current = key
            cache = {}
        try:
            row = stats.row(key, variant, policy, arm, x, r, p)
            audit.stride(key, x, p, arm, batch.sight.RULES[policy], cards)
        except grid.RangeConflict as exc:
            faults[key[2]]["motion"] = str(exc)
            continue
        label = key[-1]
        proofs = []
        pair = []
        for seat, q in packets.items():
            require(
                q["subject"] == seat and q["alternate"] == (key[2] == "alternating"),
                "seat switch",
            )
            stamp = digest(q)
            proofs.append(stamp)
            if stamp not in cache:
                group = "edge-" + label
                v = load(group, stamp, q)
                z = batch.native.verify(
                    p, q, v, batch.earlier.CODE[label], batch.earlier.DRIVER[label]
                )
                cache[stamp] = [z[0], z[1]["counts"], z[1]["remaining"], z[2:]]
                tally[group] += 1
            pair.append(cache[stamp])
        require(
            len(pair) == 2 and pair[0] == pair[1], "changed outcome in shared pursuit"
        )
        end.append(row | {"paired": digest(proofs), "trace": digest(p)})
    current = None
    for key, variant, policy, arm, x, bases, r, c, packets in grips.groups():
        seed, n, mode, plan = key
        if current != key:
            cache = {}
            current = key
        try:
            audit.local(key, x, r, c, grips.local.CASES[arm])
        except grid.RangeConflict as exc:
            faults[mode]["motion"] = str(exc)
            continue
        stamps = []
        pair = []
        for seat, q in packets.items():
            stamp = digest(q)
            require(q["subject"] == seat, "replaced contact")
            stamps.append(stamp)
            if stamp not in cache:
                group = "grip-" + plan
                b = load(group, stamp, q)
                grips.gate.verify(
                    x,
                    r,
                    c,
                    mode == "alternating",
                    bases[seat],
                    q,
                    b,
                    grips.CODES[plan],
                    digest(grips.driver(plan)),
                )
                cache[stamp] = [
                    b["at"],
                    b["body"][-1],
                    b["foot"]["counts"],
                    b["watchDuty"]["unconsciousRunner"],
                ]
                tally[group] += 1
            pair.append(cache[stamp])
        require(len(pair) == 2 and pair[0] == pair[1], "shared result changed")
        common = {
            "seed": seed,
            "repeat": n,
            "mode": mode,
            "plan": plan,
            "variant": variant,
            "decision": policy,
            "response": arm,
        }
        contact.append(
            common
            | {
                "start": r["stop"],
                "runner": r["runner"],
                "hunter": r["guard"],
                "hp": x["hp"],
                "endHp": c["hp"],
                "restore": 2 - x["heals"] - c["slots"],
                "out": c["stop"],
                "seconds": c["at"] - r["at"],
                "after": c["runner"],
                "guard": c["guard"],
                "strikes": c["strikes"],
                "attempts": c["spent"],
                "trace": digest(c),
                "paired": digest(stamps),
            }
        )
        if c["stop"] == "still-on-line":
            for dash in (False, True):
                for side in (False, True):
                    try:
                        fallen.append(
                            common | foot.land(key, x, r, c, dash=dash, side=side)
                        )
                    except grid.RangeConflict as exc:
                        faults[mode]["motion"] = str(exc)
    info["distance"] = grid.choose(faults, lambda mode, k, v: grid.consistent(not v, v))
    require(
        info["distance"]["primary"] == "square", "quarantine and rebuild whole batch"
    )
    info["unique"] = dict(tally)
    return info, [end, contact, fallen]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external new work only",
    )
    for addr in (*grips.CODES.values(), *batch.earlier.CODE.values()):
        verify_bundle(root / "museum-code" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def get(group, stamp, q):
            v = json.loads((root / group / (stamp + ".json")).read_bytes())
            require(v.pop("q") == q, "foreign request")
            raw = encode([group, stamp, v])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 100000,
                "unexpected receipt",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(get)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k != "landing")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["unique"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "invalid tape")
    with lzma.open(folder / TAPE, "rb") as f:

        def get(group, stamp, q):
            name, key, v = json.loads(next(f))
            require([name, key] == [group, stamp], "receipt order")
            return v

        meta, rows = calculate(get)
        require(next(f, None) is None and meta == info, "source or count drift")
    for (filename, n, h), k, table in zip(tables, NAMES, rows, strict=True):
        require(
            filename == k + ".csv" + (".gz" if k != "landing" else "")
            and len(table) == n
            and sha((folder / filename).read_bytes()) == h
            and data(folder / filename)
            == [
                {a: str(b) if b is not None else "" for a, b in r.items()}
                for r in table
            ],
            "bad table " + k,
        )
    return meta["unique"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
