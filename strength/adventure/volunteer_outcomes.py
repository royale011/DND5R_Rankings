"""Cross-check exit controls by original opening; do not assign any phase weights."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.validation import encode

if __package__:
    from . import volunteer_balance as compare
    from . import volunteer_exit as trial
else:
    import volunteer_balance as compare
    import volunteer_exit as trial

TAPE = "movements.jsonl.xz"
PUBLIC = compare.PUBLIC.parent / "volunteer-exit-20261225"
OLD = compare.PUBLIC.parent / "soul-20261224/history.csv"
KEYS = (
    "acquired",
    "delivered",
    "pieceOut",
    "missingSecond",
    "missingStores",
    "atDoor",
    "crossed",
    "dead",
    "heroCarry",
    "heroOut",
    "heroDead",
)
GRIDS = trial.base.tr.MODES


def metadata(folder):
    return {
        "rankEligible": False,
        "prior": sha((folder / "evidence.json").read_bytes()),
        "previous": sha(OLD.read_bytes()),
        "inputs": {
            q.name: sha(q.read_bytes()) for q in (Path(__file__), Path(trial.__file__))
        },
        "fields": list(trial.OUTPUT),
        "order": list(trial.CASES),
    }


def valid(result):
    require(
        len(result) == len(trial.OUTPUT)
        and all(type(v) is int and v >= 0 for v in result),
        "bad metric",
    )
    a = dict(zip(trial.OUTPUT, result, strict=True))
    require(
        0
        <= a["delivered"]
        == int(a["crossed"] > 0)
        <= a["atDoor"]
        <= a["pieceOut"]
        <= a["acquired"]
        <= a["engine"]
        <= 1
        and a["missingStores"] + a["missingSecond"] + a["atDoor"] == a["pieceOut"]
        and a["crossed"] + a["dead"] <= 4
        and a["droppedOnTouch"] <= a["acquired"]
        and a["spentAction"] <= a["keyHelp"],
        "incomplete trace",
    )
    return a


def scenarios(folder):
    table = defaultdict(dict)
    for r in data(folder / "validation.csv"):
        if r["arm"] != "live":
            continue
        k = r["trial"], r["batch"], r["grid"], r["day"]
        require(int(r["index"]) not in table[k], "duplicate seat")
        table[k][int(r["index"])] = {
            "count": int(r["count"]),
            "first": int(r["first"]),
            "finish": int(r["finish"]),
            "residual": int(r["residual"]),
            "safe": int(r["saved"]),
            "dead": int(r["dead"]),
        }
    require(
        len(table) == 24 and all(set(d) == set(range(41)) for d in table.values()),
        "partial scores",
    )
    return table


def mixed(model, day, pc):
    # Multiply the delivery count by 300. One rescued patrol member is a
    # third of an intermediate objective. Only unresolved deliveries
    # may retain any of that credit.
    n = model["count"]
    first, finish, remainder = model["first"], model["finish"], model["residual"]
    require(
        day in ("station", "colossus")
        and type(pc) is int
        and 0 <= pc <= 100
        and all(type(v) is int for v in (n, first, finish, remainder))
        and n > 0
        and 0 <= finish <= n
        and 0 <= remainder <= min(first, 3 * (n - finish))
        and first - remainder <= 3 * finish,
        "bad partial",
    )
    if day == "colossus":
        require(first % 3 == 0 and first - remainder == 3 * finish, "missing piece")
    return 300 * model["finish"] + pc * model["residual"]


def switches(table):
    output = []
    for day, pct, cohort in product(
        ("station", "colossus"), (10, 25, 50, 100), ("core", "screen")
    ):
        pairs = list(combinations(range(1, 14 if cohort == "core" else 41), 2))
        changes = defaultdict(set)
        for wave, part, g in product(
            ("range", "confirmation"), ("all", "a", "b"), GRIDS
        ):
            set_ = table[wave, part, g, day]
            line = {
                "task": day,
                "share": pct,
                "cohort": cohort,
                "wave": wave,
                "batch": part,
                "grid": g,
                "pairs": len(pairs),
            }
            shifted = untied = tied = 0
            for i, j in pairs:

                def delta(v, left=set_[i], right=set_[j], day=day):
                    return mixed(left, day, v) - mixed(right, day, v)

                before, after = delta(0), delta(pct)
                if before * after < 0:
                    shifted += 1
                    changes[wave, part, g].add((i, j) if before > 0 else (j, i))
                untied += int(before == 0 != after)
                tied += int(after == 0 != before)
            output.append(dict(**line, switched=shifted, untied=untied, newTie=tied))
        fixed = set.intersection(
            *(
                changes[w, "all", g]
                for w, g in product(("range", "confirmation"), GRIDS)
            )
        )
        strict = set.intersection(
            *(
                changes[w, k, g]
                for w, k, g in product(("range", "confirmation"), ("a", "b"), GRIDS)
            )
        )
        for row in output[-12:]:
            row.update(
                bothWavesAndRulers=len(fixed), allFourBatchesAndRulers=len(strict)
            )
    return output


def add_branch(rows, steps, batch, side, mode, index, key):
    tags = trial.CASES if index == 24 else trial.CASES[:8]
    if side == "panel":
        tags = ("same", "fast")
    for kind, z in zip(tags, steps, strict=True):
        obs = valid(z)
        if kind == "same":
            origin = obs
        require(obs["engine"] == origin["engine"], "changed approach")
        if kind not in ("fast", "together"):
            require(
                all(
                    origin[k] == obs[k]
                    for k in ("acquired", "takenBy", "droppedOnTouch", "touched")
                ),
                "different pickup",
            )
        if kind in ("key", "fast", "together"):
            require(obs["assigned"] <= 1 and obs["exchange"] <= 1, "duplicated key")
        if kind not in ("relay", "together"):
            require(not obs["keyHelp"], "unplanned transfer")
        if kind in ("same", "moreHP", "standing", "ten", "climb", "walk", "normal"):
            require(not obs["exchange"], "different owner")
        for token in (batch, "all"):
            cell = rows[side, key, token, mode, index, kind]
            cell.update(obs)
            cell["n"] += 1
            cell["win"] += obs["delivered"] > origin["delivered"]
            cell["loss"] += obs["delivered"] < origin["delivered"]


def results(folder, raw):
    table = scenarios(folder)
    ledger = defaultdict(Counter)
    with lzma.open(raw / TAPE) as tape:
        for scope, cohorts in (
            ("focus", ("range", "confirmation")),
            ("panel", ("confirmation",)),
        ):
            for wave in cohorts:
                cases = (
                    trial.base.groups.cases("fresh")
                    if wave == "range"
                    else trial.draw.fresh()
                )
                for number, case in enumerate(cases):
                    seed, records = json.loads(next(tape))
                    require(seed == case[0], "wrong opening")
                    positions = trial.INDICES if scope == "focus" else range(41)
                    for (idx, m, x), (i, g) in zip(
                        records, product(positions, GRIDS), strict=True
                    ):
                        require((idx, m) == (i, g), "swapped seat")
                        add_branch(ledger, x, "ab"[number // 286], scope, g, i, wave)
        require(not tape.read(1), "unexpected replay")
    flow = []
    shifts = []
    for (scope, wave, batch, g, i, case), v in sorted(ledger.items()):
        require(v["n"] == (572 if batch == "all" else 286), "wrong denominator")
        if case == "same":
            old = table[wave, batch, g, "colossus"][i]
            require(
                (3 * v["acquired"], v["delivered"], v["crossed"], v["dead"])
                == (old["first"], old["finish"], old["safe"], old["dead"]),
                "different parent",
            )
        if scope == "focus" and wave == "confirmation" and case in ("same", "fast"):
            require(v == ledger["panel", wave, batch, g, i, case], "different rotation")
        back = (
            ledger[scope, wave, batch, g, 0, case]
            if case not in ("climb", "walk", "normal")
            else ledger[scope, wave, batch, g, 0, "same"]
        )
        row = {
            "scope": scope,
            "wave": wave,
            "batch": batch,
            "grid": g,
            "index": i,
            "case": case,
            **v,
        }
        for k in KEYS:
            row[k + "Net"] = v[k] - back[k]
        flow.append(row)
        if (
            i
            and case != "same"
            and not (scope == "focus" and wave == "confirmation" and case == "fast")
        ):
            for k in ("acquired", "delivered", "crossed"):
                change = v[k] - ledger[scope, wave, batch, g, i, "same"][k]
                ref = back[k] - ledger[scope, wave, batch, g, 0, "same"][k]
                shifts.append(
                    {
                        "scope": scope,
                        "wave": wave,
                        "batch": batch,
                        "grid": g,
                        "index": i,
                        "case": case,
                        "outcome": k,
                        "party": change,
                        "ref": ref,
                        "net": change - ref,
                        "direction": classify((change, change), (ref, ref)),
                    }
                )
    history = data(OLD)
    # One aggregate per non-overlapping batch set. Never add the pooled
    # figures as if there were a third batch or recount the focused cases.
    hist = defaultdict(Counter)
    for r in shifts:
        if r["batch"] == "all":
            hist[
                "/".join(
                    ("13/volunteer", r["scope"], r["wave"], r["grid"], r["outcome"])
                )
            ][r["direction"]] += 1
    for k, n in sorted(hist.items()):
        history.append(dict(scope=k, n=sum(n.values()), **{q: n[q] for q in LABELS}))
    return {
        "steps": flow,
        "movements": shifts,
        "history": history,
        "weight": switches(table),
    }


def write(source, site, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "unpublished only",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as fp:
        for location, orders in (
            ("reassign", trial.base.groups.cases("fresh") + trial.draw.fresh()),
            ("broader", trial.draw.fresh()),
        ):
            require(
                {x.name for x in (source / location).iterdir()}
                == {str(c[0]) + ".json" for c in orders},
                "later files",
            )
            for case in orders:
                row = json.loads(
                    (source / location / (str(case[0]) + ".json")).read_bytes()
                )
                fp.write(encode(row) + b"\n")
    meta = metadata(site)
    meta["tape"] = sha((out / TAPE).read_bytes())
    tables = results(site, out)
    meta["files"] = [
        save(out, k, v, compress=k in ("movements", "steps")) for k, v in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    print([(k, len(v)) for k, v in tables.items()])


def verify(site=compare.SITE, folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    require(meta.pop("tape") == sha((folder / TAPE).read_bytes()), "tampered inputs")
    files = meta.pop("files")
    require(meta == metadata(site), "different evidence")
    require(
        {x.name for x in folder.iterdir()}
        == {TAPE, "evidence.json", *(f[0] for f in files)},
        "unexpected files",
    )
    for (file, count, h), (k, t) in zip(
        files, results(site, folder).items(), strict=True
    ):
        require(
            file.split(".")[0] == k
            and count == len(t)
            and sha((folder / file).read_bytes()) == h
            and data(folder / file) == [{k: str(v) for k, v in o.items()} for o in t],
            "stale " + file,
        )
    return True


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--write":
        write(*map(Path, a[1:]))
    else:
        print(verify(*map(Path, a)))
