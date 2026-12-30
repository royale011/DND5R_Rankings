"""Freeze cold and retained-parent job costs, then report two separate route experiments."""

from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns
import sys, lzma, json, hashlib
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from strength.damage.handoff import COLUMNS
from field_report import guarded
from totals import load, table, db, rolls
from numerical import actions


def ledger(root, out, remote=False):
    before = perf_counter_ns()
    table0 = load(root / "fixed/class.json")
    reference = rolls(root / "firstcold")
    parent = rolls(root / "root13")
    require(
        len(set(r[0] for r in table0)) == len(table0) == len(reference) == 20213,
        "range",
    )
    checks = load(root / "fixed/verified.json")
    bench = load(root / "fixed/bench.json")
    require(digest(checks) == bench["raw"], "raw results")
    solution = {h: (a, f, c, n1, n2) for h, a, f, c, n1, n2 in checks}
    require(len(solution) == len(checks) == 14610, "coverage")
    aggregate = defaultdict(list)
    detail = []
    for h, kind, ns, count, prior in table0:
        k = bytes.fromhex(h)
        require(
            k in reference and (k in parent) == bool(prior) and ns >= 0,
            "wrong disposition",
        )
        analytic = kind in ("dp", "convolution")
        require(analytic == (h in solution), "wrong population")
        old = json.loads(reference[k])
        if prior:
            require(reference[k] == parent[k], "donor result changed")
        if analytic:
            a, b, c, full, cap = solution[h]
            require(
                old == a and b == c and len(c) == 4, "nonidentical analytic solution"
            )
        else:
            c = full = cap = None
        for area in ("all", "new" if not prior else "shared"):
            for n in (count, 0):
                aggregate[area, kind, n].append([ns, old, c, full, cap])
        detail.append([h, kind, count, prior, ns, old, c, full, cap])
    rows = []
    for (area, kind, n), vs in sorted(aggregate.items()):
        sim = sum(z[0] for z in vs)
        one = dict(scope=area, kind=kind, trials=n, unique=len(vs), referenceNS=sim)
        for col in (
            "fullNS",
            "absorbedNS",
            "maxRaw",
            "medianEffective",
            "maxEffective",
            "maxKill",
            "maxSE",
        ):
            one[col] = ""
        if vs[0][2] is not None:
            delta = [[abs(a - b) for a, b in zip(z[1], z[2], strict=True)] for z in vs]
            one.update(
                fullNS=sum(v[3] for v in vs),
                absorbedNS=sum(v[4] for v in vs),
                maxRaw=max(v[0] for v in delta),
                medianEffective=median(v[1] for v in delta),
                maxEffective=max(v[1] for v in delta),
                maxKill=max(v[2] for v in delta),
                maxSE=max(v[3] for v in delta),
            )
        rows.append(one)
    table(out / "breakdown.csv", rows)
    for r in rows:
        if r["trials"] == 0 and r["scope"] != "shared":
            print(r["scope"], r["kind"], r["unique"], round(r["referenceNS"] / 1e9, 4))
    info = dict(
        oracle=guarded(root, "diceTime"),
        tested=guarded(root, "lawStable"),
        records=bench,
        inputs=hashlib.sha256((root / "fixed/jobs").read_bytes()).hexdigest(),
        columns=[
            "physical",
            "group",
            "n",
            "fromParent",
            "originalNS",
            "reference",
            "analyticCompatibility",
            "fullNS",
            "capNS",
        ],
        rows=detail,
        rankEligible=False,
    )
    if remote:
        import gzip

        path = root / "pc"
        q = load(path / "win.json")
        other = gzip.decompress((path / "values.gz").read_bytes())
        require(
            q["input"] == info["inputs"]
            and q["source"]
            == hashlib.sha256(
                Path(__file__).with_name("absorb.cpp").read_bytes()
            ).hexdigest()
            and q["values"] == hashlib.sha256(other).hexdigest(),
            "foreign program",
        )
        other = json.loads(other)
        actual = load(root / "fixed/laws.json")
        require(
            q.get("format") == "LAW2" and other == [r[1:6] for r in actual],
            "different host",
        )
        info["secondary"] = q
    info["analysisNS"] = perf_counter_ns() - before
    (out / "jobs.json.xz").write_bytes(lzma.compress(encode(info), preset=2))
    pulls = [r for r in bench["records"] if r["arm"] == "cap"]
    full = [r for r in bench["records"] if r["arm"] == "full"]
    for k, v in [("cap", pulls), ("full", full)]:
        print(
            k,
            mean(x["elapsed"] for x in v) / 1e9,
            mean(x["kernel"] for x in v) / 1e9,
            xmedian(v, "rss"),
            max(q["maxWidth"] for q in v),
        )


def xmedian(rows, field):
    return median(r[field] for r in rows)


def winner(folder):
    with db(folder / "damage-actions.sqlite3") as c:
        [(data,)] = c.execute(
            "select body from evaluation join menu_use on menu_use.menu=evaluation.menu join actor_card on actor_card.key=menu_use.card where profile='ordinary|scc=unpaid' and menu_use.lane='close_sustained'"
        )
        val = actions.unpack(data)
        return {
            k: {
                p: val[k][p]
                for p in (
                    "raw",
                    "damage",
                    "kill20",
                    "se20",
                    "sampleComponent20",
                    "route",
                )
                if p in val[k]
            }
            for k in ("Xt", "sacrifice", "Xt20")
        }


def branches(root, out):
    sets = {}
    lanes = []
    before = {}
    # Keep the diagnostic counterexample, never a source for another trial.
    for prefix, arm, label in (
        ("path", "incremental", "dpincremental"),
        ("path", "incrementalFull", "dpincrementalFull"),
        ("stable", "incremental", "stableCap"),
        ("stable", "incrementalFull", "stableFull"),
        ("stable", "keep", "stableFixed"),
        ("stable", "choose", "stableChoose"),
    ):
        name = prefix + "-" + arm
        work = root / name
        if prefix == "path" and not work.is_dir():
            # Archive the original defect. Only the corrected implementations are replayed.
            archived = (
                Path(__file__).resolve().parents[2]
                / "docs/work-notes/increment-20261229/selections.json.xz"
            )
            x = json.loads(lzma.decompress(archived.read_bytes()))[name]
            require(
                not x["rankEligible"] and len(x["summary"]) == 18,
                "historical diagnostic only",
            )
            sets[name] = x
            if not before:
                before = x["original"]
                for k, t in before.items():
                    lanes.append(
                        dict(
                            arm="reference",
                            lane=k,
                            **dict(zip(COLUMNS, t, strict=True)),
                        )
                    )
            for k, t in x["raw"].items():
                lanes.append(
                    dict(arm=name, lane=k, **dict(zip(COLUMNS, t, strict=True)))
                )
            continue
        x = load(work / "comparison.json")
        x["timer"] = guarded(root, label)
        a, b, c, d = x.pop("clock")
        x["inside"] = [b - a, c - b, d - c]
        x["example"] = winner(work / "trial-only")
        require(
            x["fixed"] == 18 and len(x["summary"]) == 18 and x["rankEligible"] is False,
            "wrong enumeration",
        )
        sets[name] = x
        if not before:
            before = x["original"]
            for k, t in before.items():
                lanes.append(
                    dict(arm="reference", lane=k, **dict(zip(COLUMNS, t, strict=True)))
                )
        require(before == x["original"], "changed original")
        for k, t in x["raw"].items():
            lanes.append(dict(arm=name, lane=k, **dict(zip(COLUMNS, t, strict=True))))
        print(
            name,
            [
                (key, sum(row[key] for row in x["summary"]))
                for key in ("added", "removed")
            ],
            sum(len(t["changed"]) for t in x["summary"]),
            x["unexpected"],
            x["omitted"],
            x["timer"]["wall"] / 1e9,
        )
    a, b = (sets["stable-" + arm] for arm in ("incremental", "incrementalFull"))
    for field in ("shares", "summary", "stageEdits", "raw", "example"):
        require(a[field] == b[field], "unstable rerouting " + field)
    for table0 in sets.values():
        if table0["mode"] == "keep":
            require(
                all(not v["added"] and not v["removed"] for v in table0["summary"]),
                "wrong screen",
            )
    (out / "selections.json.xz").write_bytes(lzma.compress(encode(sets), preset=2))
    table(out / "lanes.csv", lanes)


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    if "ledger" in sys.argv:
        ledger(root, out, "remote" in sys.argv)
    if "compare" in sys.argv:
        branches(root, out)
