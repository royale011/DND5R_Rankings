"""One observation per opening, regardless of the number of replayed faces."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_post as setup
from . import responder_chamber as chamber
from . import responder_collect as cc
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify

prior = cc.prior
read = prior.read
PUBLIC = ROOT / "docs/work-notes/responder-20261222"
FACES = ("roll", "mean", "1", "2", "3", "4")
STATS = (
    "called",
    "face",
    "total",
    "short",
    "deficit",
    "late",
    "patrol",
    "lost",
    "slow",
    "h6Out",
    "h7Out",
    "h8Out",
    "noPool",
    "saw",
    "patrolSight",
    "patrolShots",
    "extended",
    "addedDeaths",
    "report",
    "surge",
    "down",
    "encounterDeaths",
    "rejoin",
    "bridge",
    "flood",
    "reached",
    "cargo",
    "delivered",
    "guideDead",
    "open",
    "deaths",
    "subjectDeaths",
    "cleared",
)
PAIR = ("called", "down", "reached", "delivered", "cargo", "deaths", "subjectDeaths", "open", "guideDead")
SLICES = [("all", 0), *product(prior.I.BLOCKS, (1, 2))]


def proof():
    return {
        f.name: sha(f.read_bytes())
        for f in [
            cc.reference,
            cc.run.HERE / "approach_post.py",
            *sorted(
                p
                for p in cc.run.HERE.glob("responder_*")
                if p.is_file() and p.suffix in (".mjs", ".inc", ".py")
            ),
        ]
    }


def choose(items, face):
    cast = items[0]["roll"]
    values = {r["face"]: r for r in items}
    require(
        len(values) == len(items)
        and all(r["roll"] == cast for r in items)
        and (set(values) == {1, 2, 3, 4} and cast in values if cast else set(values) == {0}),
        "incomplete die",
    )
    if not cast or face == "roll":
        return [values[cast]]
    if face == "mean":
        return items
    return [values[int(face)]]


def groups(data):
    common = defaultdict(list)
    blocks = defaultdict(lambda: defaultdict(list))
    for r in data:
        pos = r["case"], r["side"], r["grid"], r["level"], r["seed"]
        if r["called"]:
            blocks[r["option"], r["arm"]][pos].append(r)
        else:
            common[pos].append(r)
    require(len(common) == 702 and set(blocks) == set(product(cc.OPTIONS, cc.run.RULES)), "missing starts")
    for op, rule in product(cc.OPTIONS, cc.run.RULES):
        bundle = blocks[op, rule]
        require(len(bundle) == 54 and bundle.keys().isdisjoint(common), "mismatched trigger")
        yield op, rule, bundle | common


def scene_totals(data):
    out = []
    for opt, rule, group in groups(data):
        relevant = [rows for rows in group.values() if rows[0]["called"]]
        for mode, face, level in product(cc.grid.MODES, FACES, (0, 1, 2)):
            starts = [
                choose(rows, face)
                for rows in relevant
                if rows[0]["grid"] == mode and (not level or rows[0]["level"] == level)
            ]
            total = Counter()
            for items in starts:
                for field in STATS:
                    total[field] += F(sum(t[field] for t in items), len(items))
            out.append(
                dict(
                    option=opt,
                    level=level,
                    arm=rule,
                    grid=mode,
                    faceMode=face,
                    n=len(starts),
                    seeds=len({items[0]["seed"] for items in starts}),
                    **total,
                )
            )
    return out


def values(group, face, cover=False):
    out = defaultdict(dict)
    for (case, side, mode, l, seed), rows in group.items():
        items = choose(rows, face)
        require(not cover or face == "roll", "cover changes are conditional")
        if cover and items[0]["withCover"] is not None:
            items = [
                dict(
                    r,
                    delivered=r["withCover"],
                    deaths=r["coverDeaths"],
                    open=1 - r["withCover"] - r["guideDead"],
                )
                for r in items
            ]
        base = items[0]
        ident = l, seed
        require(
            base["cargo"] == 1
            and all(
                r["cargo"] == 1 and r["source"] == base["source"] and r["driver"] == base["driver"]
                for r in items
            ),
            "branch changed start or cargo",
        )
        # Units below are quarter outcomes. A fixed face or a common,
        # non-triggering episode is kept at unit weight.
        row = {k: sum(r[k] for r in items) * (4 // len(items)) for k in PAIR}
        row["sensitive"] = sum(r["open"] for r in items if r["deficit"] or r["patrol"]) * (4 // len(items))
        out[case, mode, side][ident] = dict(source=base["source"], driver=base["driver"], **row)
    return out


def stats(cohort, keys, cover=False):
    a, b = cohort
    n = len(keys)
    ans = {"n": n, "sameDriver": sum(a[i]["driver"] == b[i]["driver"] for i in keys)}
    for side, t in zip(("Full", "Ref"), cohort, strict=True):
        for k in PAIR:
            ans[k + side] = F(sum(t[i][k] for i in keys), 4) if not cover or k != "subjectDeaths" else None
        ans["confirmed" + side] = F(75 * ans["cargo" + side] + 25 * ans["delivered" + side], n)
    ans["gap"] = ans["confirmedFull"] - ans["confirmedRef"]
    ans["gapMin"] = ans["gap"] - 25 * ans["openRef"] / n
    ans["gapMax"] = ans["gap"] + 25 * ans["openFull"] / n
    return ans


def policy_effect(orig, f, r, level):
    """Change only this split policy. The other paths cancel without assuming their scores."""
    starts = {
        (lv, base + j)
        for block in prior.I.BLOCKS.values()
        for base in block
        for j in range(setup.N)
        for lv in (1, 2)
        if not level or level == lv
    }
    total = len(starts)
    require(total == (64 if level else 128), "different road cohort")
    out = {"roadN": total}
    for before, after, label in zip(orig, (f, r), ("Full", "Ref"), strict=True):
        require(before.keys() == after.keys(), "dispatch changed road")
        ids = {i for i in after if not level or i[0] == level}
        require(ids <= starts, "out of bounds")
        out["road" + label] = F(sum(after[i]["delivered"] - before[i]["delivered"] for i in ids), 4)
        out["roadDeaths" + label] = F(sum(after[i]["deaths"] - before[i]["deaths"] for i in ids), 4)
        out["roadSplit" + label] = len(ids)
    out["roadDelta"] = 25 * (out["roadFull"] - out["roadRef"]) / total
    return out


def compare(data):
    observed = {}
    rows = []
    crossings = []
    counts = Counter()
    for option, arm, group in groups(data):
        for face in (*FACES, "cover"):
            view = values(group, "roll" if face == "cover" else face, face == "cover")
            for case, mode in product(prior.CASES, cc.grid.MODES):
                f, r = [view[case, mode, s] for s in cc.run.SIDES]
                pool = sorted(f.keys() & r.keys())
                require(
                    len(pool) == (76 if mode == "square" else 85)
                    and all(f[i]["source"] == r[i]["source"] for i in pool),
                    "changed cohort",
                )
                key = option, case, mode, face
                if arm == "local":
                    observed[key] = f, r
                    continue
                orig = observed.pop(key)
                diff = {}
                for idx in pool:
                    oldF, oldR = (t[idx] for t in orig)
                    full = f[idx]["delivered"] - oldF["delivered"]
                    ref = r[idx]["delivered"] - oldR["delivered"]
                    if full or ref:
                        diff[idx] = full - ref
                        if face in ("mean", "roll"):
                            crossings.append(
                                {
                                    "option": option,
                                    "case": case,
                                    "grid": mode,
                                    "faceMode": face,
                                    "level": idx[0],
                                    "seed": idx[1],
                                    "driverFull": f[idx]["driver"],
                                    "driverRef": r[idx]["driver"],
                                    "full": F(full, 4),
                                    "ref": F(ref, 4),
                                    "net": F(full - ref, 4),
                                }
                            )
                splits = SLICES if face in ("mean", "roll") else [SLICES[0]]
                for source, level in [*splits, ("all", 1), ("all", 2)]:
                    keys = [
                        i
                        for i in pool
                        if not level or i[0] == level and (source == "all" or f[i]["source"] == source)
                    ]
                    require(keys, "empty subgroup")
                    left = stats(orig, keys, face == "cover")
                    right = stats((f, r), keys, face == "cover")
                    require(
                        left["n"] == right["n"] and left["sameDriver"] == right["sameDriver"],
                        "different split",
                    )
                    delta = [right["confirmed" + s] - left["confirmed" + s] for s in ("Full", "Ref")]
                    d = classify(*[(x, x) for x in delta])
                    if source != "all" and face == "mean":
                        counts[d] += 1
                    change = right["gap"] - left["gap"]
                    check = sum(diff.get(i, 0) for i in keys)
                    require(change == F(25 * check, 4 * len(keys)), "weighted contribution")
                    leave = (
                        [F(25 * (check - diff.get(i, 0)), 4 * (len(keys) - 1)) for i in keys]
                        if len(keys) > 1
                        else [change]
                    )
                    extra = policy_effect(orig, f, r, level)
                    entry = dict(
                        option=option,
                        grid=mode,
                        case=case,
                        faceMode=face,
                        source=source,
                        level=level,
                        n=len(keys),
                        sameDriver=left["sameDriver"],
                        fullOnly=extra["roadSplitFull"] - len(keys) if source == "all" else None,
                        refOnly=extra["roadSplitRef"] - len(keys) if source == "all" else None,
                        **{k: v if source == "all" else None for k, v in extra.items()},
                        changed=sum(i in diff for i in keys),
                        direction=d,
                        delta=change,
                        deltaMin=change
                        - F(
                            25 * sum(orig[0][i]["sensitive"] + r[i]["sensitive"] for i in keys), 4 * len(keys)
                        ),
                        deltaMax=change
                        + F(
                            25 * sum(f[i]["sensitive"] + orig[1][i]["sensitive"] for i in keys), 4 * len(keys)
                        ),
                        omitMin=min(leave),
                        omitMax=max(leave),
                    )
                    for side, obj in (("local", left), ("fill", right)):
                        entry.update(
                            {side + "_" + k: v for k, v in obj.items() if k not in ("n", "sameDriver")}
                        )
                    rows.append(entry)
    require(not observed, "unpaired treatments")
    history = read(prior.PUBLIC / "history.csv") + [
        dict(scope="responder-confirmed-d4", n=sum(counts.values()), **{k: counts[k] for k in LABELS})
    ]
    return rows, crossings, history


def supplementary(data):
    # Stage omission and safe-wait contrasts exist on the recorded die only.
    rows = []
    for option, arm, group in groups(data):
        if option.endswith("-reserve"):
            continue
        for mode in cc.grid.MODES:
            a = [choose(t, "roll")[0] for (c, s, m, l, i), t in group.items() if mode == m]
            for label, cohort in (("common", False), ("alarm", True)):
                if not cohort and (option, arm) != ("join-call", "local"):
                    continue
                part = [t for t in a if bool(t["called"]) == cohort]
                rows.append(
                    dict(
                        option=option if cohort else label,
                        arm=arm if cohort else label,
                        grid=mode,
                        n=len(part),
                        **{
                            k: sum(x[k] for x in part)
                            for k in (
                                "beforePath",
                                "beforeAid",
                                "careTest",
                                "delivered",
                                "coverTest",
                                "sheltered",
                                "withCover",
                                "deaths",
                                "coverDeaths",
                            )
                        },
                    )
                )
    return rows


def common_grids(data):
    """Both parties must have split under both rulers. Isolate never-alerted openings."""
    result = []
    for option, arm, group in groups(data):
        for c in cc.run.CASES:
            blocks = {
                (s, m): {
                    (l, i): rows
                    for (case, seat, mode, l, i), rows in group.items()
                    if (c, s, m) == (case, seat, mode)
                }
                for s, m in product(cc.run.SIDES, cc.grid.MODES)
            }
            shared = set.intersection(*(set(t) for t in blocks.values()))
            quiet = {i for i in shared if all(not t[i][0]["called"] for t in blocks.values())}
            require(len(shared) == 66 and len(quiet) == 53, "unmatched distance condition")
            for (side, g), d in blocks.items():
                for label, keys in (("all", shared), ("quiet", quiet), ("alert", shared - quiet)):
                    result.append(
                        dict(
                            option=option,
                            arm=arm,
                            case=c,
                            side=side,
                            grid=g,
                            cohort=label,
                            n=len(keys),
                            **{
                                k: sum(F(sum(r[k] for r in d[i]), len(d[i])) for i in keys)
                                for k in (
                                    "called",
                                    "encounterDeaths",
                                    "deaths",
                                    "subjectDeaths",
                                    "delivered",
                                    "cleared",
                                    "reached",
                                )
                            },
                        )
                    )
    return result


def publish(k, z, root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    data, meta = cc.collect(k, z, root)
    probe, meta["diagnostic"] = chamber.checks(root)
    out.mkdir(parents=True, exist_ok=True)
    pairs, cross, history = compare(data)
    tables = {
        "executions": data,
        "arrival": scene_totals(data),
        "paired": pairs,
        "shared": common_grids(data),
        "chamber": probe,
        "changes": cross,
        "checks": supplementary(data),
        "history": history,
    }
    files = [
        save(out, name, values, compress=name in ("executions", "chamber")) for name, values in tables.items()
    ]
    meta.update(files=files, sources=cc.verify.pins(), basis=proof(), rankEligible=False, scoresWritten=False)
    (out / "evidence.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(meta["primary"], [(f, n) for f, n, h in files], flush=True)
    public(out)


def public(out=PUBLIC):
    parent = prior.public()
    m = json.loads((out / "evidence.json").read_text())
    counts = Counter()
    for tag, (n, h) in m["batches"].items():
        counts[tag.split("-")[0]] += n
    require(
        counts
        == {
            "source": 1566,
            "passage": 778,
            "aid": 138,
            "cover": 102,
            "faces": 2592,
            "reserve": 864,
            "tail": 37,
        }
        and sum(n for n, h in m["diagnostic"]["checks"].values()) == 506
        and set(m["geometry"]) == {k for k, (n, h) in m["batches"].items() if n}
        and m["sources"] == cc.verify.pins()
        and m["basis"] == proof()
        and m["scoresWritten"] is False
        and m["rankEligible"] is False
        and all(
            v["primary"] == ("alternating" if v["quarantined"] else "square")
            and "alternating" not in v["quarantined"]
            for v in m["geometry"].values()
        )
        and m["primary"] == prior.I.j.parent.prior.primary(parent, m["geometry"]),
        "unverified batch",
    )
    expected = {
        "executions.csv.gz": 5022,
        "arrival.csv": 720,
        "paired.csv": 1160,
        "checks.csv": 34,
        "shared.csv": 480,
        "chamber.csv.gz": 506,
        "changes.csv": 46,
        "history.csv": len(read(prior.PUBLIC / "history.csv")) + 1,
    }
    require(
        len(m["files"]) == len(expected) and {f for f, n, h in m["files"]} == set(expected),
        "incomplete file set",
    )
    for f, n, h in m["files"]:
        require(
            n > 0 and sha((out / f).read_bytes()) == h and n == expected.get(f, n) == len(read(out / f)),
            "stale " + f,
        )
    return m


if __name__ == "__main__":
    publish(*(Path(p) for p in sys.argv[1:5]))
