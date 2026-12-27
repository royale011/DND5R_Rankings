"""Make the same map recovery possible from either real watch point."""

import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import giant_posts as posts
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

ROUTES = ("front", "rotate")


def contact(root, parent, ed):
    require(parent.name == posts.PACKS[ed], "unverified search")
    f = opened(parent)
    # Both named roads connect to camp. Retain the location and all
    # movement costs incurred on this actual assignment.
    change(
        f,
        "adventure/road_pair.mjs",
        [
            (
                "if(r.node!=='junction2')",
                "if(!['junction','junction2'].includes(r.node))",
                2,
            )
        ],
    )
    change(
        f,
        "adventure/road_pair.mjs",
        [
            (
                "assert.ok(r===guide&&r.hasDirections&&wait==='camp');",
                """assert.ok(r===guide&&r.hasDirections);
    if(wait!=='camp'){
      // There is a real report to give, but no verified listener. Only
      // the referee tracks this gap. Do not infer a death or a receipt.
      missing('The scout returned without a confirmed listener at camp');return;
    }""",
            )
        ],
    )
    return seal(root, f)


def specs(kind):
    require(kind in ROUTES, "unreviewed choice")
    for s in posts.live.road_probe.subjects("probe"):
        yield {**s, "q": {**s["q"], "map": kind}, "plan": kind}


def issue(work, ed, n, kinds=ROUTES):
    require(not work.resolve().is_relative_to(posts.ROOT.resolve()), "external only")
    folder = work / ed
    source = work / "units" / posts.PACKS[ed]
    program = contact(work / "units", source, ed)
    requests = [q for k in kinds for q in specs(k)]
    posts.live.road_trials.execute(folder, n, program, "field", "dispatch", requests)
    return program.name


def read(work, ed, kind, unit):
    prior = {
        (x["q"]["seed"], x["q"]["window"]): x for x in posts.base.reference().values()
    }
    for s in specs(kind):
        p = work / ed / "dispatch" / (digest(s) + ".json")
        re = json.loads(p.read_bytes())
        require(s == re["spec"], "different decision")
        q = s["q"]
        yield posts.inspect(
            re, ed, prior[q["seed"], q["window"]], mode=kind, address=unit
        )


PUBLIC = ROOT / "docs/work-notes/giant-choices-20261227"
PLANS = (*ROUTES, "posts")


def root(a, b):
    # Change (new minus prior) = a + p*(b-a), p is *not* estimated.
    if a == b:
        return "tie" if not a else ""
    threshold = F(a, a - b)
    return str(threshold) if 0 <= threshold <= 1 else ""


def summarize(rows):
    seen = set()
    groups = defaultdict(list)
    for z in rows:
        key = z["version"], z["plan"], z["window"], z["seed"]
        require(key not in seen and 0 <= z["low"] <= z["high"] <= 100, "bad point")
        seen.add(key)
        for batch in ("both", z["batch"]):
            groups[(*key[:3], batch)].append(z)
    require(len(seen) == 96 and len(groups) == 36, "missing tables")
    report = []
    indexed = {}
    for (ed, plan, route, batch), t in sorted(groups.items()):
        count = len(t)
        require(count == (8 if batch == "both" else 4), "mixed samples")
        row = {
            "version": ed,
            "plan": plan,
            "road": route,
            "batch": batch,
            "n": count,
            **{
                k: sum(x[k] for x in t)
                for k in (
                    "first",
                    "second",
                    "sent",
                    "map",
                    "dead",
                    "deadBeforeSecond",
                    "healing",
                    "pending",
                )
            },
            "both": sum(x["first"] * x["second"] for x in t),
            "partial": sum(
                0 < x[k] < 4 for x in t for k in ("firstThrough", "secondThrough")
            ),
            "through": sum(x["firstThrough"] + x["secondThrough"] for x in t),
            "low": F(sum(x["low"] for x in t), count),
            "high": F(sum(x["high"] for x in t), count),
            "rankEligible": False,
        }
        # Sensitivity ceiling ONLY. Not crossing is not necessarily a kill.
        # At most 1/4 of each 45% part, spread over four individuals.
        row["partialCeiling"] = F(45, 16 * count) * sum(
            4 - x[k]
            for x in t
            for k in ("firstThrough", "secondThrough")
            if 0 < x[k] < 4
        )
        report.append(row)
        indexed[ed, plan, route, batch] = row
    rates = []
    for (ed, batch), (a, b) in product(
        product(posts.PACKS, ("both", "A", "B")), combinations(PLANS, 2)
    ):
        values = []
        for route in ("default", "split"):
            prev = indexed[ed, a, route, batch]
            after = indexed[ed, b, route, batch]
            values.append((after["low"] - prev["high"], after["high"] - prev["low"]))
        (x, y), (s, t) = values
        rates.append(
            {
                "version": ed,
                "batch": batch,
                "before": a,
                "after": b,
                "sameMin": x,
                "sameMax": y,
                "splitMin": s,
                "splitMax": t,
                "lowerZero": root(x, s),
                "upperZero": root(y, t),
                "rankEligible": False,
            }
        )
    return {"sessions": rows, "summary": report, "boundaries": rates}


def common_start(t):
    # The exit is an external condition. Neither the briefing nor either
    # team's information at the first regroup may encode its future value.
    require(t["prefix"]["at"] == 4530, "not the agreed handover")
    return digest([t["message"], t["moves"], t["prefix"]])


def verify_starts(rows):
    pairs = defaultdict(dict)
    for t in rows:
        key = (t["version"], t["plan"], t["seed"])
        require(t["window"] not in pairs[key], "repeated road")
        pairs[key][t["window"]] = t["start"]
    require(
        len(pairs) == 48
        and all(
            set(sides) == {"default", "split"}
            and sides["default"] == sides["split"]
            and len(sides["default"]) == 64
            for sides in pairs.values()
        ),
        "different pre-reveal state",
    )


def bind_starts(work, rows):
    expected = {t["evidence"]: t for t in rows}
    require(len(expected) == 96, "duplicated report")
    for ed in posts.PACKS:
        for kind in PLANS:
            inputs = (
                specs(kind)
                if kind in ROUTES
                else posts.live.road_probe.subjects("probe")
            )
            for q in inputs:
                path = (
                    work
                    / ed
                    / ("dispatch" if kind in ROUTES else "check")
                    / (digest(q) + ".json")
                )
                raw = json.loads(path.read_bytes())
                ref = expected.pop(digest(raw))
                require(
                    ref["version"] == ed and ref["plan"] == kind and q == raw["spec"],
                    "other team",
                )
                ref["start"] = common_start(raw)
    require(not expected, "incomplete pairing")
    verify_starts(rows)


def build(out=None, work=None, n=1):
    meta = {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "prior": sha((posts.PUBLIC / "evidence.json").read_bytes()),
    }
    if out is None:
        older = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = older.pop("files")
        require(
            set(older.pop("programs")) == set(posts.PACKS) and older == meta,
            "changed deployments",
        )
        for (file, k, h), (name, count) in zip(
            files,
            (("sessions.csv", 96), ("summary.csv", 36), ("boundaries.csv", 18)),
            strict=True,
        ):
            require(
                file == name
                and k == len(data(PUBLIC / name)) == count
                and sha((PUBLIC / name).read_bytes()) == h,
                "bad program receipts",
            )
        verify_starts(data(PUBLIC / "sessions.csv"))
        return
    require(
        work and not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "outside",
    )
    built = {}
    table = posts.collect(work, n)
    rows = [dict(plan="posts", **t) for t in table]
    for ed in posts.PACKS:
        program = issue(work, ed, n)
        built[ed] = program
        for kind in ROUTES:
            rows.extend(dict(plan=kind, **t) for t in read(work, ed, kind, program))
    bind_starts(work, rows)
    all_tables = summarize(rows)
    out.mkdir()
    meta["programs"] = built
    meta["files"] = [save(out, k, values) for k, values in all_tables.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["files"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
