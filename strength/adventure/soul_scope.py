"""An upstream sensitivity experiment stops before the first disruption attempt."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_audit, roving
from . import grid_policy as grid
from . import soul_court as court
from . import soul_snapshot as source
from . import soul_troll as troll
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/sightline-20261224"
PROGRAMS = {
    "scope": (troll.PARENT, court.driver),
    "heat": (
        "567bf3c3243282c68d48d36ccad26d7aeec80674c835c24e617a5f14ce6c00f8",
        troll.driver,
    ),
}
FILES = ("court.py", "troll.py", "scope.py")
TAPE = "court.jsonl.xz"
NAMES = ("observed", "totals", "changes", "targeting")
POINTS = {"gap32": [25, 0, 0], "far32": [50, 10, 0]}
STAGES = ("locked", "space", "focus", "cover")


def inspect(v, mode):
    q = v["q"]
    require(q["lane"].endswith(mode) and not v["rankEligible"], "unknown resolution")
    fire = [
        (a, b, c[3], c[5])
        for c in v["spells"]
        if c[2] == "cast-fireball" and c[5] in POINTS
        for a, b in [c[:2]]
    ]
    bonus = []
    for r in v["aims"]:
        center = r["center"]
        require(
            [r["at"], r["actor"], "cast-fireball", r["rank"], "slot", r["aim"]]
            in v["spells"],
            "unpaid blast",
        )
        for g, p, x, d, *_ in r["team"] + r["seen"] + r["targets"]:
            actual = grid_audit.span(grid_audit.diff(x, center), mode)
            grid.consistent(actual == d, f"{g} at {p}")
        hits = {g for g, _, _, _, _ in r["targets"]}
        allies = {z[0] for z in r["team"]}
        grid.consistent(
            all(d > 20 for g, p, x, d in r["team"])
            and all(d <= 20 for g, p, x, d, h in r["targets"]),
            "misplaced blast",
        )
        require(
            hits.isdisjoint(allies) and WIZARD in allies and r["actor"] == WIZARD,
            "ally targeted",
        )
        if r["aim"] in POINTS:
            require(
                q["lane"] == mode
                and r["rank"] in (3, 4)
                and center == POINTS[r["aim"]],
                "unearned placement",
            )
            affected = {i for i, p, x, d in r["seen"] if d <= 20}
            require(
                len(affected) >= 2
                and affected <= hits
                and r["choices"][0]["point"] == r["aim"]
                and r["choices"][0]["count"] == len(affected),
                "no observable target cluster",
            )
            bonus.append((r["at"], r["actor"], r["rank"], r["aim"]))
    require(fire == bonus, "unobserved cast")
    if "observations" in v:
        known = set()
        for ev in v["observations"]:
            if ev["kind"] == "closes-wounds":
                require(ev["after"] > ev["before"], "no healing")
                if WIZARD in ev["viewers"]:
                    known.add(ev["at"])
            if ev["kind"] == "burn-check":
                require(
                    ev["known"] == bool(known)
                    and ev["seenAt"] == max(known, default=None)
                    and any(
                        x[0] == ev["at"]
                        and x[1] == WIZARD
                        and x[2] == "cast-fire-bolt"
                        and x[5] == "troll35"
                        for x in v["spells"]
                    ),
                    "unseen growth",
                )


WIZARD = "wizard"


def reading(v):
    a = v["final"]
    p = next(x for x in a if x["id"] == "cleric")
    offsets = [x for x in v["aims"] if x["aim"] in POINTS]
    casts = [
        r
        for r in v["spells"]
        if r[2] == "cast-fireball" and r[5] in (*POINTS, "post32")
    ]
    return {
        "ready": int(v["stop"] is None),
        "allStanding": int(all(x["hp"] > 0 for x in a)),
        "noneStanding": int(all(not x["hp"] for x in a)),
        "dead": sum(x["dead"] for x in a),
        "priestLost": int(p["dead"]),
        "priestFell": int(not p["hp"]),
        "newAims": len(offsets),
        "games": int(bool(offsets)),
        "blasts": len(casts),
        "fourth": sum(r[3] == 4 for r in casts),
        "seconds": v["at"],
        "events": sum(
            x["kind"] == "burn-check"
            and x["known"]
            and x["weak"]
            and bool(x["alternatives"])
            for x in v.get("observations", [])
        ),
    }


def delta(a, b):
    return "more" if b > a else "less" if b < a else "same"


def calculate(load):
    codes = {k: [h, digest(f())] for k, (h, f) in PROGRAMS.items()}
    info = {
        "schema": "sightline-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "programs": codes,
        "prior": sha((roving.court_report.PUBLIC / "evidence.json").read_bytes()),
        "inputs": {name: sha((HERE / ("soul_" + name)).read_bytes()) for name in FILES},
        "grid": sha(
            (Path(roving.__file__).with_name("grid_geometry.mjs")).read_bytes()
        ),
    }
    base = roving.sources()
    ids = set(source.calls())
    kept = {}
    visits = {}
    corrections = {}
    counts = Counter()

    def read_case(tag, q):
        i = digest(q)
        v = load(tag, i, q)
        require(
            v["q"] == q
            and [v["code"], v["driver"]] == codes[tag]
            and not v["rankEligible"],
            "different program",
        )
        counts[tag] += 1
        return i, v

    for q in court.cases(base):
        token, v = read_case("scope", q)
        kept[token] = v
        key = q["level"], q["seed"]
        visits[key, q["lane"]] = v
        if q["lane"] == "previous":
            prev = base["post", *key]
            for field in ("salvos", "spells", "shots", "care"):
                n = min(len(prev[field]), len(v[field]))
                require(prev[field][:n] == v[field][:n], "changed control")
            if prev["stop"] not in ("courtyard", "occupied return"):
                require(prev["start"]["actors"] == v["actors"], "changed entrants")
    for q in troll.cases(base, kept.__getitem__):
        _, v = read_case("heat", q)
        key = q["level"], q["seed"]
        if q["fire"]:
            visits[key, "fire-" + q["lane"]] = v
        else:
            corrections[key, q["lane"]] = v
    keys = sorted({key for key, mode in visits})
    require(
        len(keys) == 128
        and counts["scope"] == 640
        and counts["heat"] == 512 + len(corrections),
        "different cohort",
    )
    entries = []
    summaries = defaultdict(Counter)
    changes = []
    target = []
    paired = {m: {} for m in grid.MODES}
    for k in keys:
        prior = visits[k, "previous"]
        for mode in grid.MODES:
            before = visits[k, "locked-" + mode]
            space = visits[k, mode]
            burn = visits[k, "fire-" + mode]
            rows = [
                ("original", before),
                ("original-space", space),
                ("locked", corrections.get((k, "locked-" + mode), before)),
                ("space", corrections.get((k, mode), space)),
                ("focus", visits[k, "fire-locked-" + mode]),
                ("cover", burn),
            ]
            for label, v in rows:
                require(
                    v["approachTurns"] == prior["approachTurns"]
                    and v["loss"] == prior["loss"],
                    "changed entry",
                )
                paired[mode][k, label] = v
                measured = reading(v)
                marker = {
                    "level": k[0],
                    "seed": k[1],
                    "mode": mode,
                    "plan": label,
                    "stop": v["stop"],
                    "request": int(k in ids),
                    "stamp": digest(v["q"]),
                }
                entries.append(marker | measured)
                for part in ("all", "A" if k[1] < 310000 else "B", str(k[0])):
                    total = summaries[mode, label, part]
                    total["n"] += 1
                    total.update(measured)
                if k in ids:
                    target.append(
                        marker
                        | {
                            "priestHP": v["actors"][1][1],
                            "lost": measured["priestLost"],
                            "wizardFourth": v["actors"][0][2][3],
                            "aims": " ".join(
                                f"{r['at']}/{r['aim']}"
                                for r in v["aims"]
                                if r["aim"] in POINTS
                            ),
                        }
                    )
            group = dict(rows)
            for i, j in (
                ("locked", "space"),
                ("space", "cover"),
                ("locked", "cover"),
                ("locked", "focus"),
                ("focus", "cover"),
            ):
                a, b = group[i], group[j]
                ra, rb = reading(a), reading(b)
                changes.append(
                    {
                        "level": k[0],
                        "seed": k[1],
                        "mode": mode,
                        "comparison": i + "/" + j,
                        "before": a["stop"],
                        "after": b["stop"],
                        "completion": delta(ra["ready"], rb["ready"]),
                        "priest": delta(ra["priestLost"], rb["priestLost"]),
                        "dead": rb["dead"] - ra["dead"],
                        "aims": rb["newAims"] - ra["newAims"],
                        "fourth": rb["fourth"] - ra["fourth"],
                    }
                )
    info["distance"] = grid.choose(paired, lambda mode, k, v: inspect(v, mode))
    require(info["distance"]["primary"] == "square", "quarantine cohort")
    info["counts"] = dict(counts)
    return info, [
        entries,
        [
            dict(mode=m, plan=label, part=b, **v)
            for (m, label, b), v in sorted(summaries.items())
        ],
        changes,
        target,
    ]


def publish(root, out):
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
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 250000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "observed")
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
            require("q" not in v, "unexpected embedded declaration")
            return v | {"q": q}

        expected, rows = calculate(load)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "observed" else "")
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
