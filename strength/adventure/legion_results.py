"""Pair every doorway with the original day. The extra rows are controls, never extra votes."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import legion_checks as audit
from . import legion_cure as medic
from . import legion_draw as draw
from . import legion_edition as arrival
from . import legion_field as field
from . import legion_stock as gear
from . import roving
from . import roving_report as prior
from . import roving_study as old
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/legion-20261224"
TAPE = "session.jsonl.xz"
NAMES = ("paired", "conditions", "inventory", "roster")
FILES = (
    "draw.py",
    "edition.py",
    "field.py",
    "column.js.inc",
    "spirits.js.inc",
    "stock.py",
    "cure.py",
    "checks.py",
    "results.py",
)
PROGRAMS = {
    "outpost": (field.PARENT, arrival.driver),
    "field": (gear.FIELD, field.driver),
    "stocks": (medic.PARENT, gear.driver),
    "cure": (
        "1b593635c8a8f4017e1c4aad53911392552c6c621689ce90934d402aec767f3b",
        medic.driver,
    ),
}
STAGES = ("fixed", "flex", "ending", "onset", "care", "care-end", "care-now")
TEAM = {"wizard", "cleric", "warlock", "rogue"}


def geometry():
    # Both sets of square-grid distances must reproduce the threshold tests
    # of this local model (not an independent reconstruction of the map).
    points = {
        "rim": (-10, 0),
        "main": (0, 0),
        "crowd": (0, 25),
        "other": (15, 0),
        "reach": (-5, 0),
    }
    conditions = [
        ("rim", "other", 25, True),
        ("rim", "other", 20, False),
        ("main", "other", 20, True),
        ("reach", "other", 20, True),
        ("crowd", "other", 20, False),
        ("crowd", "main", 20, False),
        ("crowd", "rim", 15, False),
        ("rim", "main", 15, True),
        ("rim", "main", 5, False),
        ("rim", "reach", 5, True),
    ]

    def verify(mode, i, x):
        a, b, limit, within = x
        minor, major = sorted(
            abs(i - j) for i, j in zip(points[a], points[b], strict=True)
        )
        distance = major + (minor // 10 * 5 if mode == "alternating" else 0)
        grid.consistent(
            (distance <= limit) == within == ((minor**2 + major**2) <= limit**2), str(x)
        )

    batches = {m: dict(enumerate(conditions)) for m in grid.MODES}
    result = grid.choose(batches, verify)
    require(result["primary"] == "square", "distance review")
    return result


def pins():
    manifest = prior.PUBLIC / "evidence.json"
    oldpin = json.loads(manifest.read_bytes())
    priorTable = prior.PUBLIC / "rolls.csv"
    require(
        oldpin["base"]
        == sha((roving.court_report.PUBLIC / "evidence.json").read_bytes())
        and oldpin["chapter"] == {k: digest(v) for k, v in roving.inputs().items()}
        and [priorTable.name, 256, sha(priorTable.read_bytes())] in oldpin["tables"]
        and all(
            sha((prior.HERE / k).read_bytes()) == s for k, s in oldpin["files"].items()
        ),
        "previous release",
    )
    require(
        digest(read(*gear.RULE))
        == "df2acfd4abab151187e40e991f657777799e0b2ef2d19e4ac79dc4347761ba1a"
        and digest(read("spells/spells-xphb.json", "/spell/322")) == field.SPELL
        and digest(read("spells/spells-xphb.json", "/spell/86")) == medic.CURE,
        "different spell or equipment",
    )
    return {
        "schema": "legion-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "prior": sha(manifest.read_bytes()),
        "geometry": geometry(),
        "sources": {s: sha((HERE / ("legion_" + s)).read_bytes()) for s in FILES},
        "programs": {g: [h, digest(d())] for g, (h, d) in PROGRAMS.items()},
        "monsters": {k: v["sha256"] for k, v in arrival.sources().items()},
        "cure": medic.CURE,
        "guardians": field.SPELL,
    }


def fields(v, t, base):
    flag = bool(roving.first(v))
    x = old.costs(v) if flag else {}
    heal = (v.get("cure") or [{}])[0]
    # Costs from the original decision point, including the new pre-crossing action.
    additional = len(heal.get("faces", [])) // 2
    early = roving.first(v)[0] - t if flag else 0
    ward = v.get("field", [])

    def total(kind):
        return sum(e["kind"] == kind for e in ward)

    unresolved = any(z["kind"] == "var-notice" for z in v.get("pending", []))
    tally = Counter(e["cause"] for e in ward if e["kind"] == "spirits-end")
    return {
        "entered": int(flag),
        "passed": int(v["passed"]),
        "complete": int(old.full(v)),
        "g31": int("g31" in v["halted"]),
        "g33": int("g33" in v["halted"]),
        "link": int(unresolved),
        "opposed": int(v["stop"] == "outpost" and not unresolved),
        "spent": x.get("usages", 0) + bool(heal),
        "ranks": x.get("ranks", 0) + additional,
        "words": x.get("words", 0),
        "falling": x.get("fallen", 0),
        "dead": x.get("died", 0),
        "down": x.get("incapable", 0),
        "seconds": x.get("seconds", 0) + early,
        "preDelay": early,
        "fire": len(v.get("blasts", [])),
        "fifth": sum(z["rank"] == 5 for z in v.get("blasts", [])),
        "care": additional,
        "healed": heal.get("healed", 0),
        "aura": total("spirits-begin"),
        "saves": total("spirits-check"),
        "broken": tally["lost"],
        "casterDown": tally["down"],
        "attacks": x.get("actions", 0),
        "fromClose": sum(z[2] == "2e-guard-move" for z in v.get("orders", [])),
        "fortitude": sum(bool(z.get("stand")) for z in v.get("patrolHits", [])),
        "lost": int(old.full(base) and not old.full(v)),
        "gained": int(old.full(v) and not old.full(base)),
    }


def calculate(get):
    info = pins()
    base = roving.sources()
    drawn = {
        (x["garrison"], int(x["level"]), int(x["seed"])): x
        for x in data(prior.PUBLIC / "rolls.csv")
    }
    counts = Counter()
    cached = {}
    inventory = []
    paired = []
    summary = defaultdict(Counter)
    roster = []

    def record(group, q, b):
        k = digest(q)
        require((group, k) not in cached, "duplicate packet")
        cached[group, k] = True
        v = get(group, k, q)
        require(
            v["q"] == q and [v["code"], v["driver"]] == info["programs"][group],
            "program mismatch",
        )
        audit.check(b, v)
        counts[group] += 1
        return v

    def limited(tag, q, b):
        v = record(tag, q, b)
        missing = gear.shortages(v)
        if not missing:
            return v
        r = record("stocks", gear.refill(q), b)
        t = min(missing.values())
        for metric in ("spells", "shots", "salvos", "orders", "actions"):
            require(
                [x for x in v[metric] if x[0] < t]
                == [x for x in r[metric] if x[0] < t],
                "early stock leak",
            )
        inventory.append(
            {
                "garrison": q["dispatch"],
                "level": q["level"],
                "seed": q["seed"],
                "formation": q["detail"]["formation"],
                "choice": q["detail"].get("tactic", "fixed"),
                "first": t,
                "short": " ".join(sorted(missing)),
                "before": int(old.full(v)),
                "after": int(old.full(r)),
                "priorDeaths": old.costs(v)["died"],
                "deaths": old.costs(r)["died"],
                "priorFalls": old.costs(v)["fallen"],
                "falls": old.costs(r)["fallen"],
            }
        )
        return r

    for k, e, group, dice, q in draw.cases(base):
        g, l, s, variant = k
        b = base[k[:3]]
        roll = drawn[k[:3]]
        t = e.at if e else None
        require(
            group == ("before" if not e else "posted" if e.blocking else roll["detail"])
            and bool(int(roll["vacant"])) == bool(e and not e.blocking),
            "different initial draw",
        )
        if e:
            require(
                roll["at"] == str(t)
                and not any(
                    z["at"] >= b["start"]["at"]
                    and z["at"] < t
                    and (
                        (z["kind"] == "fallen" and z["actor"] == "cleric")
                        or (z["kind"] == "healing" and z.get("target") == "cleric")
                    )
                    for z in b["care"]
                ),
                "new pre-gate medical state",
            )
        if variant == "standard":
            roster.append(
                {
                    "garrison": g,
                    "level": l,
                    "seed": s,
                    "at": t,
                    "kind": group,
                    "rollA": roll["a"] if e and not e.blocking else None,
                    "rollB": roll["b"] if e and not e.blocking else None,
                    "detail": " ".join(map(str, dice)),
                    "occupants": " / ".join(
                        f"{name} × {n}"
                        for name, n in Counter(
                            z["type"] for z in q["detail"]["people"]
                        ).items()
                    )
                    if e
                    else "",
                }
            )
        if not e:
            variants = [b] * 7
        else:
            fixed = limited("outpost", q, b)
            active = field.possible(e, q)
            ordinary = (
                [limited("field", field.adapt(q, x), b) for x in field.TESTS]
                if active
                else [fixed] * 3
            )
            after = ordinary
            if medic.candidate(b):
                after = [
                    record("cure", gear.refill(field.adapt(q, x)), b)
                    for x in medic.actions(q, e)
                ]
                require(all(len(x["cure"]) == 1 for x in after), "missed self care")
                if not active:
                    after *= 3
            variants = [fixed, *ordinary, *after]
        for stage, v in zip(STAGES, variants, strict=True):
            values = fields(v, t, b)
            paired.append(
                dict(
                    garrison=g,
                    level=l,
                    seed=s,
                    formation=variant,
                    kind=group,
                    strategy=stage,
                    origin=digest(v["q"]),
                    **values,
                )
            )
            if variant == "standard":
                for subset in ("all", "A" if s < 310000 else "B", str(l)):
                    result = summary[g, stage, subset]
                    result.update(values)
                    result["starts"] += 1
    require(
        counts == {"outpost": 168, "field": 255, "stocks": 56, "cure": 95}
        and len(paired) == 282 * 7
        and len(roster) == 256,
        "coverage",
    )
    info["counts"] = dict(counts)
    cols = [
        dict(garrison=g, strategy=stage, batch=batch, **summary[g, stage, batch])
        for g in ("entrance", "post")
        for stage in STAGES
        for batch in ("all", "A", "B", "9", "10")
    ]
    require(
        all(c["starts"] == (128 if c["batch"] == "all" else 64) for c in cols),
        "repeated openings",
    )
    return info, [paired, cols, inventory, roster]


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
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 300000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "paired")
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
            file == k + ".csv" + (".gz" if k == "paired" else "")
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
