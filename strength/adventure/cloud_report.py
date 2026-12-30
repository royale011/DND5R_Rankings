"""Reconstruct the paired 2E comparison from native sessions or the compressed public receipts."""

import json
import lzma
import sys
from pathlib import Path

from . import cloud_aid as aid
from . import cloud_check as check
from . import cloud_custody as custody
from . import cloud_features as features
from . import cloud_flanks as flanks
from . import cloud_return as back
from . import cloud_tables as tables
from . import cloud_trial as trial
from . import friendly_grid, grid_policy, rejoin
from . import friendly_report as old
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/cloud-20261225"
TAPE = "cloud.jsonl.xz"
SOURCES = {
    "cloud": (trial, 428, back.PARENT),
    "features": (
        features,
        168,
        "744fc73589ed34dfbe35feebae62047da077e81d5ab086d7709694c3655a817b",
    ),
    "care": (
        aid,
        24,
        "74cf4908b433188e3f1230b759fcf85eca34c40870425c7d520eb0c572921782",
    ),
    "custody": (
        custody,
        16,
        "744fc73589ed34dfbe35feebae62047da077e81d5ab086d7709694c3655a817b",
    ),
    "survive": (
        back,
        112,
        "cefc22a007a4709fb17117515cf0bda68fe1a738f5823baa16db9668f7e6049b",
    ),
    "flanks": (
        flanks,
        40,
        "565f10a13e0c1b44ca8b70d63bad2efd416027666f91bcb1fcac4c33e168b0df",
    ),
}


def rebuild(root):
    require(
        not root.exists() and not root.resolve().is_relative_to(ROOT.resolve()),
        "new external directory",
    )
    root.mkdir(parents=True)
    for label, (mod, _, key) in SOURCES.items():
        p = mod.build(root)
        require(p.name == key, "unexpected code " + label)
        verify_bundle(p, key)
        print(label, key)


def parent(inputs):
    tape = old.PUBLIC / old.TAPE
    require(
        sha(tape.read_bytes())
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["tape"],
        "previous receipt changed",
    )
    cases = {
        digest(q): q for q in trial.friendly_trial.cases(inputs) if q["rule"] == "edge"
    }
    prior = {}
    with lzma.open(tape) as stream:
        for line in stream:
            name, key, x = json.loads(line)
            if name != "trade" or key not in cases:
                continue
            require(
                x["code"] == friendly_grid.PARENT and key not in prior, "wrong ancestry"
            )
            q = cases[key]
            prior[q["lane"], q["retry"], q["feature"]] = x | {"q": q}
    require(len(prior) == len(cases) == 256, "missing early opening")
    return prior


def metadata():
    here = Path(__file__).parent
    paths = [
        Path(m.__file__)
        for m in (
            trial,
            flanks,
            aid,
            back,
            custody,
            features,
            check,
            tables,
            friendly_grid,
            grid_policy,
        )
    ] + [Path(__file__), here / "cloud_field.js.inc", here / "cloud_response.js.inc"]
    return {
        "schema": "cloud-2e-v1",
        "parent": sha((old.PUBLIC / old.TAPE).read_bytes()),
        "programs": {
            k: {"code": code, "n": n, "driver": digest(m.driver())}
            for k, (m, n, code) in SOURCES.items()
        },
        "sources": digest(trial.sources()),
        "files": {p.name: sha(p.read_bytes()) for p in paths},
        "firstTurn": [
            [i, exposed, tables.first_turn(i, exposed), 20]
            for i in (1, 2)
            for exposed in (False, True)
        ],
    }


def analyse(load):
    meta = metadata()
    inputs = rejoin.frozen()
    prior = parent(inputs)
    groups = {m: {} for m in grid_policy.MODES}
    jobs = list(trial.cases(inputs))
    singles = {}
    observed = []
    interventions = {}
    substitutes = []
    after = []
    other = []
    revisions = {}
    comparisons = []
    flanked = []
    flashes = []
    counts = {k: 0 for k in SOURCES}

    def play(name, q):
        key = digest(q)
        v = load(name, key, q)
        require(
            v["code"] == meta["programs"][name]["code"]
            and v["driver"] == meta["programs"][name]["driver"]
            and v["q"] == q,
            "different build or plan",
        )
        counts[name] += 1
        mode = q["lane"]
        case = (name, digest({k: w for k, w in q.items() if k != "lane"}))
        require(case not in groups[mode], "duplicate comparison")
        groups[mode][case] = v
        source = prior[mode, q["retry"], q["feature"]]
        check.verify(v, source)
        check.death_check(v)
        if name == "cloud":
            observed.append(tables.describe(v))
            if q["answer"] == "move" and q["origin"] == "middle":
                interventions[mode, q["retry"], q["feature"]] = v
            if q["answer"] == "move" and q["feature"] == "plain":
                singles[mode, q["origin"], q["retry"]] = v
                jobs.extend(trial.controls(q, v))
            else:
                if (
                    q["answer"] == "dispel"
                    and q["origin"] == "middle"
                    and any(e.get("reason") == "dispel" for e in v["fog"])
                ):
                    for spread, help_now, sacrifice in (
                        (False, True, False),
                        (True, False, False),
                        (True, True, False),
                        (True, False, True),
                        (True, True, True),
                    ):
                        other.append(
                            q
                            | {
                                "spread": spread,
                                "helpNow": help_now,
                                "sacrifice": sacrifice,
                            }
                        )
            if mode == "square" and q["feature"] == "plain" and q["answer"] == "move":
                for t in check.selected(v, "sight"):
                    flashes.append(
                        {
                            "retry": q["retry"],
                            "origin": q["origin"],
                            "time": t["at"] - trial.CONTACT,
                            "caster": t["host"],
                            "name": t["name"],
                            "inFog": int(bool(t["centre"])),
                            "memory": int(t["memory"]),
                            "seen": " ".join(g for g in t["visibleTo"][t["host"]]),
                            "observers": " ".join(t["observers"]),
                            "capable": " ".join(t["available"]),
                            "counter": next(
                                (
                                    h["hero"]
                                    for h in v["contest"]
                                    if h["kind"] == "proxy-answer"
                                    and h["token"] == t["token"]
                                ),
                                "",
                            ),
                        }
                    )
        elif name == "features":
            check.after_call(v, interventions[mode, q["retry"], q["feature"]])
            substitutes.append(tables.describe(v))
        elif name in ("survive", "custody"):
            baseline = source if q["fireOnly"] else singles[mode, "middle", q["retry"]]
            check.after_call(v, baseline)
            if name == "survive":
                if custody.needed(v):
                    revisions[digest(q)] = v
                else:
                    after.append(tables.describe(v))
            else:
                original = revisions[
                    digest({k: x for k, x in q.items() if k != "last"})
                ]
                require(
                    v["start"] == original["start"] and v["left"] == original["left"],
                    "changed before regrouping",
                )
                a, b = tables.describe(original), tables.describe(v)
                order = [
                    x[1]
                    for x in v["receipts"]
                    if x[2] == "cross-black" and x[5] == "g31"
                ]
                if original["stop"] == "outpost":
                    require(
                        len(order) > 1
                        and order[-1] == "warlock"
                        and "rogue" in order
                        and len(set(order)) == len(order),
                        "split the group",
                    )
                else:
                    require(
                        any(x["stage"].startswith("at bedside") for x in v["branch"])
                        or v["stop"] == "unassessed",
                        "unearned wait",
                    )
                comparisons.append(
                    {
                        "lane": mode,
                        "retry": q["retry"],
                        "variant": b["variant"],
                        "attack": b["attack"],
                        "before": a["stop"],
                        "after": b["stop"],
                        "order": " ".join(order),
                        "later": v["at"] - original["at"],
                        "deathsBefore": a["deaths"],
                        "deathsAfter": b["deaths"],
                        "gain": b["full"] - a["full"],
                    }
                )
                after.append(b)
        else:
            require(any(e.get("reason") == "dispel" for e in v["fog"]), "never cleared")
            attempts = [
                x
                for x in v["treatment"]
                if x["kind"] == "attended"
                and x["at"] == trial.CONTACT
                and x["actor"] == "warlock"
                and x["target"] == "cleric"
            ]
            require(len(attempts) == int(q["helpNow"]), "no hand to help")
            if attempts:
                one = attempts[0]
                require(
                    one["prior"] == "dying"
                    and one["mod"] == 1
                    and one["roll"] == q.get("firstCare", 3)
                    and (one["status"] == "stable") == ("firstCare" in q)
                    and any(
                        z[0:4] == [trial.CONTACT, "warlock", "bind-wounds", "main"]
                        and z[4] == "cleric"
                        for z in v["turns"]
                    ),
                    "wrong aid",
                )
            flanked.append(
                dict(
                    spread=int(q["spread"]),
                    aid=int(q["helpNow"]),
                    face=attempts[0]["roll"] if attempts else 0,
                    sacrifice=int(q["sacrifice"]),
                    stabilized=int(
                        bool(attempts and attempts[0]["status"] == "stable")
                    ),
                    steps=len(check.selected(v, "flank")),
                    **tables.describe(v),
                )
            )

    for q in jobs:
        play("cloud", q)
    for (mode, point, _), x in singles.items():
        if point != "middle" or not check.selected(x, "open"):
            continue
        for fire in (False, True):
            for fresh in (False, True):
                play("survive", x["q"] | {"fireOnly": fire, "fresh": fresh})
    for q in other:
        play("flanks", q)
        if q["helpNow"]:
            play("care", q | {"firstCare": 9})
    for record in revisions.values():
        play("custody", record["q"] | {"last": True})
    for record in after:
        if record["attack"] != "fog":
            continue
        for f in ("diviner", "evoker", "fiend"):
            play(
                "features",
                interventions[record["lane"], record["retry"], f]["q"]
                | {
                    "last": True,
                    "fresh": record["variant"] == "fresh",
                    "fireOnly": False,
                },
            )
    require(counts == {k: n for k, (_, n, _) in SOURCES.items()}, "wrong totals")
    meta["distance"] = grid_policy.choose(groups, check.geometry)
    return meta, tables.combine(observed, after) | {
        "flanks": flanked,
        "sight": flashes,
        "order": comparisons,
        "abilities": tables.continued(after, substitutes),
        "features": substitutes,
    }


def publish(root, out):
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "external only",
    )
    for tag, (module, _, code) in SOURCES.items():
        verify_bundle(root / "vault" / code, code)
        require(
            (root / (tag + ".mjs")).read_text() == module.driver(), "unmatched program"
        )
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=3) as tape:

        def load(tag, key, q):
            x = json.loads((root / tag / (key + ".json")).read_bytes())
            line = encode([tag, key, {k: w for k, w in x.items() if k != "q"}])
            require(
                len(line) < 524288 and b"/tmp/" not in line and b"/home/" not in line,
                "unpublishable path",
            )
            tape.write(line + b"\n")
            return x

        meta, rows = analyse(load)
    meta["tape"] = sha((out / TAPE).read_bytes())
    meta["tables"] = [
        save(out, k, t, compress=k in ("visits", "pairs")) for k, t in rows.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["distance"]


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    require(meta.pop("tape") == sha((folder / TAPE).read_bytes()), "wrong receipt")
    files = meta.pop("tables")
    with lzma.open(folder / TAPE) as tape:

        def load(tag, key, q):
            t, k, x = json.loads(next(tape))
            require((t, k) == (tag, key) and "q" not in x, "wrong plan")
            return x | {"q": q}

        info, t = analyse(load)
        require(info == meta and not tape.read(1), "unexpected or stale results")
    for (name, rows), (filename, n, h) in zip(t.items(), files, strict=True):
        require(
            filename == name + ".csv" + (".gz" if name in ("visits", "pairs") else "")
            and len(rows) == n
            and sha((folder / filename).read_bytes()) == h
            and data(folder / filename)
            == [
                {k: str(x) if x is not None else "" for k, x in row.items()}
                for row in rows
            ],
            "unreproducible " + name,
        )
    require(
        {x.name for x in folder.iterdir()}
        == {TAPE, "evidence.json", *(x[0] for x in files)},
        "unexpected files",
    )
    return info["distance"]


if __name__ == "__main__":
    args = sys.argv[1:]
    require(len(args) <= 2, "unexpected arguments")
    if len(args) == 2 and args[0] == "--cold":
        rebuild(Path(args[1]))
    elif len(args) == 2:
        print(publish(*map(Path, args)))
    else:
        print(verify(*map(Path, args)))
