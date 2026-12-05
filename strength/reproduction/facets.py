"""Regenerate printable summaries and conditional evidence from individual measurements."""

from collections import defaultdict
from contextlib import closing
import gzip, math
from statistics import fmean
from ..contracts import LEVELS
from ..damage.store import CN, LANES, digest, packed as compress
from ..damage.witnesses import OLD_PATH, number
from ..function.core import packed
from ..review_facets import controlled_stages
from ..scope import public_keys
from ..storage import checksum, csv_rows, read_only, write_json, new_database
from .archive import AUTHORED
from .observations import alias, read

SCHEMA = """CREATE TABLE tier(identity TEXT,shelf TEXT,variant TEXT,tier INTEGER,lane TEXT,named INTEGER,
 first_level INTEGER,last_level INTEGER,n REAL,own REAL,central REAL,self REAL,deployment REAL,scarce REAL,rich REAL,
 grade TEXT,ordinary_grade TEXT,conditional_ex INTEGER,stage_ex INTEGER,raw_screen REAL,numeric_proof TEXT,details BLOB,
 PRIMARY KEY(identity,shelf,variant,tier,lane)) WITHOUT ROWID;"""


def conditional(folder):
    table = defaultdict(list)
    for f in (OLD_PATH, AUTHORED / "dpr-sorrow-conditional-ex.csv"):
        stamp = checksum(f)
        for i, r in enumerate(csv_rows(f), 2):
            if r["分项"] not in CN or r["判定"].strip() != "条件EX":
                continue
            lane = CN[r["分项"]]
            p = number(r["单场或单回合成功率"])
            both = number(r["两战均成功率"])
            observed = both if lane.endswith("sustained") and both is not None else p
            if observed is None or observed < 0.5:
                continue
            who = r["身份"]
            if who == "EldritchKnight":
                who = "Fighter/Eldritch Knight/XPHB"
            table[who, None, int(r["Tier"]), lane].append(
                dict(
                    id=digest((stamp, i, r)),
                    level=int(r["等级"]) if r["等级"].isdigit() else None,
                    success=p,
                    both_success=both,
                    enemy=r["目标"],
                    route=r["资源／路线"],
                    task=r["任务"],
                )
            )
    for items in table.values():
        items.sort(key=lambda x: x["id"])
    for k, shelf, lv, lane, q in read(folder / "witnesses.gz"):
        if q["success"] >= 0.5:
            table[k, shelf, 1 + (lv >= 5) + (lv >= 11) + (lv >= 17), lane].append(dict(q, level=lv))
    return table


def write_tiers(out, m):
    from dpr.resource_matrix.rank_bands import grade

    ex = conditional(m.raw)
    subjects = [(k, s, False) for k, s, lv, *_ in m.plan["shelves"] if lv == 1]
    with closing(read_only(out / "build-roster.sqlite3")) as b:
        named = [(k, s, True) for k, s in b.execute("select identity,variant from build_variant")]
    rows = []
    for k, s, is_named in sorted(subjects + named):
        name = alias(k, s)
        for t, (lo, hi) in enumerate(LEVELS, 1):
            hi = min(hi, m.names[name]["cap"])
            if hi < lo:
                break
            for i, lane in enumerate(LANES):
                raw = [m.damage[lv][name][i] for lv in range(lo, hi + 1)]
                n, own, central, unit, scarce, rich = map(fmean, zip(*raw, strict=True))
                actor = fmean(x[2] - x[3] for x in raw)
                if not all(math.isfinite(x) for r in raw for x in r) or abs(actor + unit - central) > 1e-8:
                    raise ValueError((name, t, lane))
                witnesses = ex[k, s, t, lane] if is_named else ex[k, None, t, lane] + ex[k, s, t, lane]
                ordinary = grade(lane, central, t)
                # The current rules have isolated conditional demonstrations,
                # no approved whole-stage EX lower bound. Never extrapolate one.
                detail = compress(dict(conditional_ex=witnesses, stage_ex=[], levels=raw))
                rows.append(
                    (
                        k,
                        "manuscript" if is_named else s,
                        s if is_named else "default",
                        t,
                        lane,
                        int(is_named),
                        lo,
                        hi,
                        n,
                        own,
                        central,
                        actor,
                        unit,
                        scarce,
                        rich,
                        ordinary,
                        ordinary,
                        len(witnesses),
                        0,
                        None,
                        digest([name, t, lane, raw]),
                        detail,
                    )
                )
    for include, pattern in ((False, "damage-class"), (True, "damage")):
        path = out / (pattern + "-tiers.sqlite3")
        with new_database(path, SCHEMA) as db:
            db.executemany(
                "insert into tier values(" + ",".join("?" for _ in range(22)) + ")",
                (r for r in rows if include or not r[5]),
            )
            count = db.execute("select count(*) from tier").fetchone()[0]
        write_json(
            out / ("damage-manifest.json" if include else "damage-class-ready.json"),
            dict(
                complete=True,
                scope="unrounded measured lanes for public presentation",
                tier_views=dict(file=path.name, sha256=checksum(path), rows=count),
            ),
        )
    return len(rows)


def write_functions(out, m):
    schema = """CREATE TABLE stage(identity TEXT,tier INTEGER,axis TEXT,first_level INTEGER,last_level INTEGER,
    candidate REAL NOT NULL,ordinary REAL NOT NULL,fixed_bard REAL NOT NULL,gap REAL,
    PRIMARY KEY(identity,tier,axis)) WITHOUT ROWID;"""
    view = out / "function-class-facets.sqlite3"
    count = 0
    with new_database(view, schema) as db:
        for k in sorted(public_keys(out)):
            cap = m.names[k]["cap"]
            rates = controlled_stages(m, k, cap)
            for (t, axis), values in rates.items():
                lo, hi = LEVELS[t - 1]
                db.execute(
                    "insert into stage values(?,?,?,?,?,?,?,?,?)", (k, t, axis, lo, min(hi, cap), *values)
                )
                count += 1
    raw = checksum(m.raw / "observations.json")
    write_json(
        out / "function-class-facets.json",
        dict(
            complete=True,
            rows=count,
            sha256=checksum(view),
            sources=dict(
                scope_sha256=checksum(out / "public-scope.csv"),
                current_function_sha256=raw,
                observations_sha256=raw,
            ),
        ),
    )
    with (
        new_database(
            out / "function-builds.sqlite3",
            """create table build(identity text,variant text,level integer,
            controlled blob not null, primary key(identity,variant,level)) without rowid;""",
        ) as db,
        closing(read_only(out / "build-roster.sqlite3")) as roster,
    ):
        for k, v in roster.execute("select identity,variant from build_variant"):
            name = alias(k, v)
            for l in range(1, 21):
                ctrl = m._data(1, name, l, "standard", 2)[2]
                blob = gzip.compress(packed(ctrl).encode(), mtime=0)
                db.execute("insert into build values(?,?,?,?)", (k, v, l, blob))
    return count
