"""Inventory the signed function vectors and price narrow hypotheses, without changing a release."""

import gzip, json, math
from collections import Counter, defaultdict
from contextlib import closing
from statistics import mean
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from strength import build_careers
from strength.basis import unpack
from strength.function import FunctionStore
from strength.function.core import FIELDS, REF, FIXED, sampled_seat, tier, packed, sha
from strength.function.named_results import ManuscriptReader
from strength.scoring import Scores
from strength.scope import public_keys
from strength.storage import read_only, atomic_bytes
from strength.release import hydrate
from probe import inputs, EDITION


def skill_values(folder):
    data = json.loads(gzip.decompress((HERE / "ranger_pick.json.gz").read_bytes()))
    assert data["source"] == sha(HERE / "ranger_pick.py") and data["edition"] == EDITION
    name = data["identity"]
    matrix, results = build_careers.load(folder)
    out = {}
    with ManuscriptReader(folder, name, "default") as m:
        for case in data["rows"]:
            lv = case["level"]
            t = tier(lv)
            _, fields, _ = m._data(1, m.alias, lv, "standard", 0)
            ref = m._data(1, REF, lv, "standard", 0)[1]
            bard = m._data(1, FIXED, lv, "standard", 0)[1]
            for skill, observed in case["skills"].items():
                assert not observed["control"]
                by = defaultdict(float)
                for i, j, r, x, y in observed["day"]:
                    by[f"day.{i}"] += (y - x) * 100 / 4
                updated = defaultdict(dict)
                for i, b, h, j, x, y in observed["field"]:
                    assert not h and fields[i, b, h]["ab"[j]] == x
                    updated[i, b, h][j] = y
                for k, samples in updated.items():
                    a, b, h = ([base[k][r] for r in "ab"] for base in [fields, ref, bard])
                    change = [samples.get(j, v) for j, v in enumerate(a)]
                    by[f"field.{k[0]}.{k[1]}.t{t}"] = mean(
                        sampled_seat(change, b, h, party) - sampled_seat(a, b, h, party) for party in [0, 1]
                    )
                terms = {x.term_id: x.default_weight for x in matrix.level_terms(name, lv, "standard", "mixed")}
                net = sum(terms[k] * v for k, v in by.items())
                out.setdefault(skill, {})[lv] = {"delivery": dict(by), "weighted_pp": net}
    preview = {}
    for skill, levels in out.items():
        for t in (2, 3, 4):
            ls = [lv for lv in range(1, 21) if tier(lv) == t]
            v = mean(levels.get(l, {}).get("weighted_pp", 0) for l in ls)
            old = results[name, t].primary
            after = matrix.curves[t].project(old.net_pp + v, old.cap_start)[1]
            preview.setdefault(skill, {})[t] = [v, old.continuous, after]
    return {"conditional": preview, "levels": out, "baseline": sum(x["base_checks"] for x in data["rows"])}


def inventory(folder):
    bank = Scores(folder)
    scope = public_keys(folder)
    roster = {s.id: s for s in bank.by_key.values() if s.identity_key in scope and s.class_name != "Artificer"}
    actors = Counter()
    vectors = Counter()
    census = {}
    seen = set()
    for sid, s in roster.items():
        actors[s.kind, s.shelf] += 1
        census[s.key] = {
            "class": s.class_name,
            "limit": s.level_limit,
            "shelf": s.shelf,
            "rows": 0,
            "nonpositive": Counter(),
            "zero": Counter(),
        }
    with closing(read_only(bank.path)) as db:
        for r in db.execute("select * from level_basis"):
            sid = r["subject"]
            if sid not in roster:
                continue
            ident = roster[sid]
            info = census[ident.key]
            lv = r["level"]
            ix = (sid, lv, r["environment"], r["team"])
            assert ix not in seen and 1 <= lv <= ident.level_limit
            seen.add(ix)
            info["rows"] += 1
            kinds = Counter()
            for (k, g, w), value in zip(bank.layouts[r["layout"]], unpack(r["values_f64le"]), strict=True):
                if g == "damage":
                    continue
                assert math.isfinite(value)
                typ = k.split(".")[0]
                kinds[typ] += 1
                vectors[typ] += 1
                if value <= 1e-9:
                    info["nonpositive"][typ] += 1
                if abs(value) < 1e-9:
                    info["zero"][typ] += 1
            assert kinds == Counter(day=5, field=34, control=44, ward=8, alarm=12, civil=6)
    assert all(item["rows"] == item["limit"] * 4 for item in census.values())
    # Independent branch evidence for the base classes, including absolute results
    # when the two-seat net is zero. Do not infer a missing route from a tie.
    mon = []
    base = {}
    movement = []
    dashes = []
    with FunctionStore(folder) as f:
        for s in roster.values():
            if s.kind != "base" or s.shelf != "same":
                continue
            key = s.key
            zs = Counter()
            floors = Counter()
            examples = {}
            for lv in range(1, s.level_limit + 1):
                co = f._cohort(key, lv)
                ds, fs, ct = f._data(co, key, lv, "standard", 2)
                rs, rf, rc = f._data(co, REF, lv, "standard", 2)
                pc = f.controlled_rates(key, lv)["rows"]
                movement.append([key, lv, *[x[10, 0, 0][j] for x in (fs, rf) for j in "ab"]])
                if key in ("base:Champion/TLotRR", "base:Treasure Hunter/TLotRR") and lv >= 5:
                    speeds = {
                        q["speed"]
                        for w in range(4)
                        for g in range(4)
                        for row in f.prepared(key, lv, w, g)
                        for q in row["profiles"]
                    }
                    dashes.append(
                        [key, lv, min(speeds), pc[5]["cases"][0]["subject"], pc[5]["cases"][3]["subject"]]
                    )
                for i in range(17):
                    for j in range(2):
                        own, other = [mean(x[i, j, 0][u] for u in "ab") for x in (fs, rf)]
                        if abs(own) < 1e-9:
                            zs["field"] += 1
                        if abs(other) < 1e-9 and abs(own) < 1e-9:
                            floors["field"] += 1
                for a in pc:
                    for case in a["cases"]:
                        if abs(case["subject"]) < 1e-9:
                            zs["control"] += 1
                        if abs(case["subject"]) < 1e-9 and abs(case["ordinary"]) < 1e-9:
                            floors["control"] += 1
                for i in sorted(set(k[0] for k in ds)):
                    for party in range(2):
                        vals = [mean(x[i, party, j]["success"] for j in range(2)) for x in (ds, rs)]
                        if vals[0] < 1e-9:
                            zs["day"] += 1
                        if max(vals) < 1e-9:
                            floors["day"] += 1
                if lv in (min(10, s.level_limit), min(14, s.level_limit), min(18, s.level_limit)):
                    examples[lv] = {
                        "day": {
                            str(i): mean(ds[i, j, z]["success"] for j in (0, 1) for z in (0, 1))
                            for i in sorted(set(k[0] for k in ds))
                        },
                        "field": {
                            lab: [mean(fs[i, j, 0][a] for a in "ab") for j in (0, 1)]
                            for i, lab in enumerate(FIELDS)
                        },
                        "control": {a["axis"]: [c["subject"] for c in a["cases"]] for a in pc},
                    }
                if key == "Monk" and lv >= 9:
                    speeds = {
                        q["speed"]
                        for w in range(4)
                        for g in range(4)
                        for row in f.prepared(key, lv, w, g)
                        for q in row["profiles"]
                    }
                    transfer = pc[5]["cases"][1]
                    mon.append(
                        [
                            lv,
                            min(speeds),
                            [0, 35, 50, 80, 100][tier(lv)],
                            transfer["subject"],
                            pc[1]["cases"][1]["subject"],
                        ]
                    )
            base[key] = {"levels": s.level_limit, "zero": zs, "both_zero": floors, "checkpoints": examples}
    return dict(
        identities={str(k): v for k, v in actors.items()},
        cells=vectors,
        by_identity=census,
        raw_base=base,
        monk=mon,
        movement=movement,
        dashes=dashes,
    )


if __name__ == "__main__":
    directory = inputs()
    hydrate(
        patterns=(
            "build-score-basis.sqlite3",
            "build-roster.sqlite3",
            "function-builds.sqlite3",
            "build-score-ready.json",
        ),
        version=EDITION,
    )
    result = inventory(directory)
    result.update(edition=EDITION, source=sha(Path(__file__)), ranger=skill_values(directory))
    print(result["identities"], result["cells"], result["monk"])
    print(result["ranger"]["conditional"])
    atomic_bytes(HERE / "inventory.json.gz", gzip.compress(packed(result).encode(), mtime=0))
