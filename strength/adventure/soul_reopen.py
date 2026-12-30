"""At the stone, distinguish a delayed arrival from a late or unobserved appeal."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import roving
from . import soul_days as start
from . import soul_scope as room
from . import soul_watch as watch
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/stone-watch-20261224"
HERE = Path(__file__).parent
NAMES = ("checkpoints", "outcomes", "responses")
TAPE = "late.jsonl.xz"
PROGRAMS = {
    "late-watch": (
        "0e875335b1109677dbde6604fc9aae2c74b8e5011a79d2c5c5f6aa1897d604ff",
        watch.driver,
    )
}
PROGRAMS["strict-watch"] = (
    "9f9be2183bb37eb9869523e376f99dd3f91f0b617a67f083550e628b5c3ca815",
    watch.driver,
)
FILES = ("watch.py", "watch.js.inc", "reopen.py")


def verify_reaction(v):
    seen = {}
    for e in v["responses"]:
        if e["kind"] == "court-awake":
            seen[e["guard"]] = e["at"]
    for z in v["watches"]:
        require(
            z["seen"]
            and z["observer"] in ("wizard", "cleric", "warlock", "rogue")
            and z["phase"] in (0, 1, 2, 3)
            and all(
                i not in seen or t >= seen[i] for i, p in z["seen"] for t in [z["at"]]
            ),
            "unrevealed defender",
        )
        for i in z["down"]:
            changes = [
                e
                for e in v["care"]
                if e["at"] <= z["at"]
                and (
                    e["kind"] == "fallen"
                    and e["actor"] == i
                    or e["kind"] == "healing"
                    and e["target"] == i
                )
            ]
            require(any(e["kind"] == "fallen" for e in changes), "no fallen ally")
    require(not v["rankEligible"], "new ranking")
    if v["start"]["cause"] is None:
        start.check_end(v)
    else:
        require(
            not v["passed"] and not v["halted"] and not v["boundary"],
            "credit before gates",
        )


def batch(load, folder, tag, plan):
    prev = json.loads((folder / "evidence.json").read_bytes())
    book = folder / "matches.csv.gz"
    require(
        [book.name, 1536, sha(book.read_bytes())] in prev["tables"],
        "missing conditions",
    )
    base = {
        (r["mode"], int(r["level"]), int(r["seed"])): r
        for r in data(book)
        if r["plan"] == plan
    }
    rows = []
    details = []
    groups = defaultdict(Counter)
    paired = {m: {} for m in grid.MODES}
    files = {n: sha((HERE / ("soul_" + n)).read_bytes()) for n in FILES}
    code, js = PROGRAMS[tag]
    script = digest(js())
    for q in watch.cases(roving.sources()):
        mode, level, seed = q["lane"], q["level"], q["seed"]
        before = base[mode, level, seed]
        token = digest(q)
        v = load(tag, token, q)
        require(
            v["q"] == q and v["driver"] == script and v["code"] == code,
            "different witness",
        )
        verify_reaction(v)
        require((level, seed) not in paired[mode], "duplicate")
        paired[mode][level, seed] = v
        new = start.observation({"stop": v["start"]["cause"]}, v)
        seen = v["watches"]
        entry = dict(
            level=level,
            seed=seed,
            mode=mode,
            was=before["stop"],
            now=v["stop"],
            witness=int(bool(seen)),
            priorFull=int(before["full"]),
            priorDead=int(before["dead"]),
            gain=int(new["full"] > int(before["full"])),
            loss=int(new["full"] < int(before["full"])),
            stamp=token,
            **new,
        )
        if not seen:
            require(
                all(int(before[n]) == x for n, x in new.items())
                and before["stop"] == (v["stop"] or ""),
                "different untriggered opening",
            )
        rows.append(entry)
        for e in seen:
            follow = next(
                (
                    x
                    for x in v["spells"]
                    if x[0] >= e["at"]
                    and x[2] == "cast-healing-word"
                    and x[5] in e["down"]
                ),
                None,
            )
            details.append(
                {
                    "mode": mode,
                    "level": level,
                    "seed": seed,
                    "when": e["at"],
                    "point": e["point"],
                    "phase": e["phase"],
                    "observer": e["observer"],
                    "opponents": " ".join(k for k, p in e["seen"]),
                    "down": " ".join(e["down"]),
                    "healed": follow[5] if follow else None,
                    "healAt": follow[0] if follow else None,
                    "rank": follow[3] if follow else None,
                }
            )
        for part in ("all", str(level), "A" if seed < 310000 else "B"):
            total = groups[mode, part]
            total["n"] += 1
            total.update(
                {
                    key: entry[key]
                    for key in (
                        "witness",
                        "priorFull",
                        "priorDead",
                        "gain",
                        "loss",
                        *new,
                    )
                }
            )
    require(len(rows) == len(base) == 256, "incomplete control")
    distance = grid.choose(paired, lambda m, k, v: room.inspect(v, m))
    require(distance["primary"] == "square", "review anomalous geometry")
    totals = [dict(mode=m, part=p, **x) for (m, p), x in sorted(groups.items())]
    return {
        "schema": "stone-v1",
        "sources": files,
        "prior": sha((folder / "evidence.json").read_bytes()),
        "distance": distance,
        "rankEligible": False,
        "scoresWritten": False,
        "counts": {tag: len(rows)},
        "programs": {tag: [code, script]},
    }, [rows, totals, details]


def calculate(load, folder):
    info, first = batch(load, folder, "late-watch", "hold")
    other, second = batch(load, folder, "strict-watch", "always")
    require(
        set(info["programs"]).isdisjoint(other["programs"])
        and info["distance"] == other["distance"],
        "ruler mismatch",
    )
    info["programs"].update(other["programs"])
    info["counts"].update(other["counts"])
    return info, [
        [
            dict(plan=plan, **item)
            for plan, source in (("hold", one), ("always", two))
            for item in source
        ]
        for one, two in zip(first, second, strict=True)
    ]


def publish(root, out, parent=start.PUBLIC):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    for addr, _ in PROGRAMS.values():
        verify_bundle(root / "vault" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v["q"] == q, "request swapped")
            raw = encode([tag, key, {x: y for x, y in v.items() if x != "q"}])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 300000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load, parent)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "checkpoints")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC, parent=start.PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed ledger")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(tag, key, q):
            label, k, v = json.loads(next(f))
            require((tag, key) == (label, k), "wrong room")
            require("q" not in v, "unexpected embedded declaration")
            return v | {"q": q}

        expected, rows = calculate(load, parent)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "checkpoints" else "")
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
    print(publish(*args) if len(args) >= 2 else verify(*args))
