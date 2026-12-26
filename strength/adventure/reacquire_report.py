"""Audit both seats from the sealed indoor route through the last observed contact."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import reacquire_audit as audit
from . import reacquire_batch as batch
from . import reacquire_native as native
from . import reacquire_relay as support
from . import reacquire_replay as run
from . import reacquire_sight as sight
from . import reacquire_stats as stats
from . import watchhouse_report as parent
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/reacquire-20261224"
FILES = (
    "batch.py",
    "sight.py",
    "replay.py",
    "relay.py",
    "carry.py",
    "native.py",
    "account.js.inc",
    "audit.py",
    "report.py",
    "stats.py",
)
TAPE = "seats.jsonl.xz"
TABLES = ("episodes", "corners", "recovery", "openings")


def build_info():
    proof = parent.PUBLIC / "evidence.json"
    b = json.loads(proof.read_bytes())
    require(
        all(
            sha((parent.HERE / ("watchhouse_" + k)).read_bytes()) == stamp
            for k, stamp in b["files"].items()
        )
        and all(
            sha((parent.PUBLIC / t).read_bytes()) == stamp
            for t, _, stamp in b["tables"]
        )
        and b["references"] == parent.facts(),
        "changed sealed input",
    )
    actions = {"actions.json": [6, 17, 37], "variantrules.json": [29, 117, 205, 225]}
    checks = {
        f"{k}#/{k.split('.')[0].removesuffix('s')}/{i}": digest(
            read(k, f"/{k.split('.')[0].removesuffix('s')}/{i}")
        )
        for k, ix in actions.items()
        for i in ix
    }
    checks["bard"] = digest(read("class/class-bard.json", "/classFeature/28"))
    return {
        "schema": "trail-v1",
        "scoresWritten": False,
        "rankEligible": False,
        "prior": sha(proof.read_bytes()),
        "programs": {f: sha((HERE / ("reacquire_" + f)).read_bytes()) for f in FILES},
        "references": checks,
        "ledger": batch.CODE,
        "driver": batch.DRIVER,
    }


def calculate(get):
    info = build_info()
    cards = batch.old.party()
    summary = []
    corners = []
    assistance = []
    seen = Counter()
    faults = {m: {"motion": None} for m in grid.MODES}
    prev = None
    for key, arm, x, name, r, qs in batch.groups(cards):
        seed, n, mode, plan = key
        if key != prev:
            cache = {}
            prev = key

        def check(
            run_result, extra=0, layout="blocks", *, key=key, x=x, name=name, mode=mode
        ):
            try:
                audit.check(
                    key, x, run_result, sight.RULES[name], extra=extra, layout=layout
                )
            except grid.RangeConflict as e:
                faults[mode]["motion"] = str(e)

        check(r)
        stamps = []
        ready = {}
        outcomes = []
        for seat, q in qs.items():
            require(
                q["subject"] == seat
                and q["seed"] == seed
                and q["repeat"] == n
                and q["alternate"] == (mode == "alternating"),
                "wrong paired replay",
            )
            code = digest(q)
            stamps.append(code)
            if code not in cache:
                v = get(plan, code, q)
                result = native.verify(r, q, v, batch.CODE[plan], batch.DRIVER[plan])
                arrival = support.arrival(v, "examined")
                bard = support.arrival(v, "one")
                require(
                    max(arrival, bard) <= 7506
                    and v["foot"]["guide"]
                    == ("one" if seat == "Wizard" else "examined")
                    and result[0][2] == x["hp"]
                    and result[0][3][0] == 2 - x["heals"],
                    "late supporter or stale PC",
                )
                cache[code] = (result, arrival, bard)
                seen[plan] += 1
            result, arrival, bard = cache[code]
            ready[seat] = arrival
            outcomes.append(
                [result[0], result[1]["counts"], result[1]["remaining"], result[2:]]
            )
        if qs:
            require(
                len(outcomes) == 2 and outcomes[0] == outcomes[1],
                "different seat outcome",
            )
        detail = stats.result(key, arm, name, r, digest(stamps) if stamps else None)
        summary.append(detail)
        if arm == "relief" and name in ("follow", "aid", "guard"):
            assistance.extend(stats.rescues(key, name, x, r, ready, cards))
        if arm == "relief" and name in stats.CONTRAST:
            for extra, layout in stats.LENGTHS:
                longer = run.chase(
                    seed,
                    n,
                    mode == "alternating",
                    plan,
                    x,
                    cards["Ranger"],
                    sight.RULES[name],
                    extra=extra,
                    layout=layout,
                )
                check(longer, extra, layout)
                corners.append(
                    stats.case(key, arm, name)
                    | {
                        "length": 220 * (extra + 1),
                        "layout": layout,
                        "old": detail["free"],
                        "free": int(longer["stop"] == "clear"),
                        "stop": longer["stop"],
                        "trace": digest(longer),
                    }
                )
    info["distance"] = grid.choose(
        faults, lambda mode, part, f: grid.consistent(not f, f)
    )
    require(
        info["distance"]["primary"] == "square",
        "quarantine square and rebuild entire review",
    )
    info["native"] = dict(seen)
    require(
        sum(d["policy"] == "follow" and d["arm"] == "relief" for d in summary) == 1819,
        "lost old deliveries",
    )
    return info, [summary, corners, assistance, stats.opening(summary)]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external fresh destination",
    )
    for code in batch.CODE.values():
        verify_bundle(root / "museum-code" / code, code)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(plan, key, q):
            v = json.loads((root / ("trail-" + plan) / (key + ".json")).read_bytes())
            require(v.pop("q") == q, "mismatched request")
            payload = encode([plan, key, v])
            require(
                b"/tmp/" not in payload
                and b"/home/" not in payload
                and len(payload) < 100000,
                "unpublishable",
            )
            f.write(payload + b"\n")
            return v

        info, sets = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, rows, compress=k != "openings")
        for k, rows in zip(TABLES, sets, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["native"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "invalid replay")
    tables = info.pop("tables")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(plan, key, q):
            label, addr, v = json.loads(next(f))
            require((label, addr) == (plan, key), "out-of-order records")
            return v

        meta, sets = calculate(load)
        require(next(f, None) is None and meta == info, "stale result")
    for name, (file, count, stamp), rows in zip(TABLES, tables, sets, strict=True):
        p = folder / file
        require(
            file == name + ".csv" + (".gz" if name != "openings" else "")
            and sha(p.read_bytes()) == stamp
            and len(rows) == count
            and data(p)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()} for r in rows
            ],
            "bad table " + name,
        )
    return meta["native"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
