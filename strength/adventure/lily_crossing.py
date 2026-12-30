"""Post-curse audit. Resolve only observed passage on a known safe route."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import (
    lily_goals,
    lily_pairs,
    lily_paths,
    lily_roles,
    mission_registry,
    shrine_exit,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import lily_depart as entry
else:
    import lily_depart as entry

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-exit-20261227"
PLANS = ("steady", "boost", "escort", "clue")
VISITS = (1, 3, 5, 10, 60)
STYLES = ("team", "team3")
REF = ("Ref", "")


def cross(inputs, out, n, *, batch=12, first=0, last=570, modes=grid.MODES):
    require(
        type(n) is int
        and 1 <= n <= 16
        and 0 <= first < last <= 570
        and type(batch) is int
        and batch > 0
        and all(x in grid.MODES for x in modes)
        and not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (inputs, out)),
        "use external replay",
    )
    out.mkdir(exist_ok=True)
    tasks = []
    for mode in modes:
        for j in range(first, last, batch):
            ids = list(range(j, min(last, j + batch)))
            key = mode + str(j)
            file = out / (key + ".part")
            require(
                not file.exists()
                and all((inputs / mode / f"{i}.snap.gz").is_file() for i in ids),
                "missing opening",
            )
            tasks.append(
                Job(
                    key,
                    [
                        "node",
                        str(HERE / "lily_crossing.mjs"),
                        str(inputs),
                        mode,
                        json.dumps(ids),
                        str(file),
                    ],
                    timeout=1200,
                )
            )
    for task in run_jobs(tasks, n):
        require(
            task.exitcode == 0 and not task.error and not task.timed_out,
            task.key + " " + task.stderr.decode()[-750:],
        )


def inputs():
    lily_pairs.verify()
    task = mission_registry.current(5, "spa")
    require(
        task.primary == "equal" and task.parts == lily_goals.MAIN_PARTS,
        "unreviewed primary",
    )
    pins = json.loads((HERE / "lily_passage.json").read_bytes())
    require(
        len(pins) == 14
        and all(digest(read(*k.split("#"))) == v for k, v in pins.items()),
        "different right of way",
    )
    need = read("bestiary/bestiary-mm.json", "/monster/86")
    require(
        need["str"] == 10 and need["speed"]["walk"] == 30 and not need.get("skill"),
        "different companion",
    )
    return {
        "rankEligible": False,
        "goal": task.signature,
        "prior": sha((lily_pairs.PUBLIC / "evidence.json").read_bytes()),
        "source": digest(pins),
        "exit": shrine_exit.inputs()["source"],
        "map": lily_paths.inputs()["pins"],
        "files": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(entry.__file__),
                HERE / "lily_walkout.mjs",
                HERE / "lily_crossing.mjs",
                HERE / "lily_depart.mjs",
                HERE / "grid_geometry.mjs",
                Path(grid.__file__),
            )
        },
    }


def audit(mode, key, route):
    # Independently count full paths. 3 steps to the south threshold,
    # one south, four diagonal, ten west and six north. Reset each turn.
    axis = [0] * 4 + [1] * 4 + [0] * 16
    i = 0
    out = []
    while i < len(axis):
        top = max(
            j
            for j in range(i + 1, len(axis) + 1)
            if j - i + (sum(axis[i:j]) // 2 if mode == "alternating" else 0) <= 6
        )
        out.append(
            5 * (top - i + (sum(axis[i:top]) // 2 if mode == "alternating" else 0))
        )
        i = top
    legs = {
        "room": [15],
        "down": [30],
        "grounds": out,
        "glass": [15, 15, 10],
        "below": [30],
        "pool": [5],
        "out": [5],
        "up": [30],
        "back": [15, 15, 10],
    }
    grid.consistent(
        route == {"legs": legs, "reach": 6 * (2 + len(out)), "meet": 42, "escort": 36},
        "T11 movement or extra action",
    )


def check(q, policy, source):
    require(
        all(type(x) is int and x >= 0 for x in q.values())
        and q["cured"] == int(source["fourth"])
        and q["offered"] == (q["identified"] if policy == "clue" else q["cured"])
        and q["arrived"] == q["offered"] >= q["canReach"]
        and q["noSpell"] <= q["weak"] <= q["arrived"]
        and q["noSpell"] == q["arrived"] - q["canReach"]
        and q["open"] == q["met"] == q["secure"] >= q["midnight"]
        and q["secure"] <= q["offered"],
        "unearned transfer",
    )
    require(
        q["failed"] <= q["noSpell"]
        and q["failed"] + q["secure"] <= q["offered"]
        and q["wind"] <= q["mind"] <= q["tries"]
        and q["wind"] <= q["secure"]
        and q["helped"] <= q["tries"]
        and q["local"] <= q["weak"]
        and (policy == "escort" or not q["local"])
        and (
            policy == "boost"
            or not any(q[t] for t in ("given", "used", "wind", "mind"))
        ),
        "unknown cost",
    )
    require(
        6 * q["secure"] <= q["doorTime"] <= q["seconds"] and q["tries"] >= q["secure"],
        "missing passage",
    )
    for m in VISITS:
        require(
            q["freed" + str(m)]
            <= q["found" + str(m)]
            <= q["door" + str(m)]
            <= q["open"],
            "timing reversal",
        )
    for k in ("door", "found", "freed"):
        a = [q[k + str(m)] for m in VISITS]
        require(a == sorted(a), "nonmonotone opportunity")
    require(not q["freed1"] and not q["found1"], "instant crossing")


def load_blocks(work):
    records = {}
    for p in sorted(work.glob("*.part")):
        q = json.loads(p.read_bytes())
        mode = q["mode"]
        for block in q["results"]:
            key = block["i"], block["batch"]
            require(
                block["mode"] == mode and key not in records.setdefault(mode, {}),
                "duplicated scene",
            )
            records[mode][key] = (q["route"], block)
    required = set(product(range(570), (1, 2)))
    require(
        set(records) == set(grid.MODES)
        and all(set(x) == required for x in records.values()),
        "missing proof",
    )
    verdict = grid.choose(
        {m: {k: row for k, (row, _) in h.items()} for m, h in records.items()}, audit
    )
    return records, verdict


def matched(work):
    records, decision = load_blocks(work)
    roster = lily_roles.identities()[0]
    old = {
        (e["mode"], e["identity"], e["variant"], int(e["batch"]), e["style"]): e
        for e in data(lily_roles.PUBLIC / "dispatch.csv.gz")
        if e["style"] in STYLES
    }
    results = {}
    for mode, seen in records.items():
        for (i, w), (route, block) in sorted(seen.items()):
            who = roster[i]
            actor = who["identity"], who["variant"]
            require(
                block["id"] == [*actor, who["role"]]
                and tuple(block["summary"]) == tuple(block["rows"]) == STYLES,
                "different person",
            )
            for style in STYLES:
                earlier = old[mode, *actor, w, style]
                original = block["summary"][style]
                require(
                    set(original) == set(lily_roles.ADMISSION + lily_roles.RESULT)
                    and all(
                        int(earlier[lily_roles.column(k)]) == count
                        for k, count in original.items()
                    ),
                    "earlier episode changed",
                )
                rows = block["rows"][style]
                require(tuple(rows) == PLANS, "missing strategy")
                for p, q in rows.items():
                    check(q, p, earlier)
                    demand = rows["steady"]
                    require(
                        all(
                            q[h] == demand[h]
                            for h in ("cured", "identified", "waited", "casualty")
                        )
                        and (p != "clue" or q["secure"] <= demand["secure"]),
                        "crossed observations",
                    )
                    results[mode, *actor, w, style, p] = q
                    results.setdefault((mode, *actor, 0, style, p), Counter()).update(q)
    return old, results, decision


def unit_costs():
    t = mission_registry.current(5, "spa")
    people = [
        lily_goals.Receipt(i, ended=1, sheltered=(2 if i != "Sylvarie" else None))
        for i in lily_goals.PEOPLE
    ]
    same = lily_goals.paired(t, lily_goals.read(people, 2))
    cost = {p: int((amount.high - amount.low) * 48) for p, amount in same.items()}
    require(cost == {"lost": 3, "equal": 9}, "incorrect cure or safety price")
    return cost


def tables(work):
    old, cases, decision = matched(work)
    prices = unit_costs()
    records = []
    examples = []
    history = data(lily_pairs.PUBLIC / "history.csv")
    require(len(history) == 2509, "keep history")
    scores = {}
    for (mode, k, v, b, style, plan), q in sorted(cases.items()):
        previous = old[mode, k, v, b, style]
        n = int(previous["n"])
        item = dict(
            mode=mode,
            identity=k,
            variant=v,
            batch=b,
            entry=style,
            policy=plan,
            n=n,
            entered=int(previous["entered"]),
            main=mode == decision["primary"] and plan == "steady",
            **q,
            rankEligible=False,
        )
        scores[mode, k, v, b, style, plan] = {}
        for policy, unit in prices.items():
            full = int(previous[policy])
            count = q["cured"]
            # Only Sylvarie's safety is unsettled in this isolated read.
            # Other missing branches are explicitly outside the comparison.
            low = full - (count - q["secure"]) * unit
            require(0 <= low <= full <= 48 * n, "invalid credit")
            scores[mode, k, v, b, style, plan][policy] = (
                F(low, 48 * n),
                F(full, 48 * n),
            )
            item[policy + "Known"] = low
            item[policy + "Conditional"] = full
            if policy == "equal":
                for mark in VISITS:
                    item["units" + str(mark)] = (
                        full - (count - q["freed" + str(mark)]) * unit
                    )
        records.append(item)
    for row in records:
        key = (
            row["mode"],
            row["identity"],
            row["variant"],
            row["batch"],
            row["entry"],
            row["policy"],
        )
        other = key[0], *REF, *key[3:]
        for p in prices:
            x, y = scores[key][p]
            ref, maximum = scores[other][p]
            row[p + "Observed"] = x - ref
            row[p + "Low"] = x - maximum
            row[p + "High"] = y - ref
            if key[1:3] == REF:
                row[p + "Low"] = row[p + "High"] = F(0)
    people = [
        (q["identity"], q["variant"], q["role"])
        for q in lily_roles.identities()[0]
        if q["identity"] != "Ref"
    ]
    for mode, style, plan, policy in product(
        grid.MODES, STYLES, ("boost", "escort", "clue"), prices
    ):
        scope = f"5/passage/{mode}/{style}/{plan}/{policy}"
        counts = Counter()
        for name, var, kind in people:
            vals = [
                scores[mode, *who, 0, style, p][policy]
                for who in ((name, var), REF)
                for p in ("steady", plan)
            ]
            z = ledger.flow(
                scope, name, var, kind, policy, "Ref", vals, lambda pair: pair
            )
            z["crossed"] = (vals[0][0] - vals[2][0]) * (vals[1][0] - vals[3][0]) < 0
            counts[z["known"]] += 1
            examples.append(z)
        history.append(
            dict(scope=scope, n=len(people), **{t: counts[t] for t in ledger.LABELS})
        )
    return decision, {"passage": records, "changes": examples, "history": history}


SIZES = {"passage.csv.gz": 27360, "changes.csv.gz": 13656, "history.csv": 2533}


def save_all(work, out):
    require(
        not out.exists()
        and not any(x.resolve().is_relative_to(ROOT.resolve()) for x in (work, out)),
        "new external folder",
    )
    m = inputs()
    decision, groups = tables(work)
    m.update(decision)
    out.mkdir()
    m["tables"] = [save(out, k, v, compress=k != "history") for k, v in groups.items()]
    require({k: n for k, n, h in m["tables"]} == SIZES, "missing positions")
    (out / "evidence.json").write_bytes(encode(m))
    print(decision, SIZES)


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    keys = m.pop("tables")
    faults = m.pop("quarantined")
    primary = m.pop("primary")
    require(
        m == inputs()
        and set(faults) <= {"square"}
        and primary == ("alternating" if faults else "square"),
        "unverified inputs",
    )
    require(len(keys) == 3 and {k: n for k, n, h in keys} == SIZES, "unverified groups")
    for k, n, h in keys:
        require(
            sha((PUBLIC / k).read_bytes()) == h and len(data(PUBLIC / k)) == n,
            "unverified table",
        )
    return primary


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(verify())
    else:
        people, volume, doses, start, work, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        entry.run(people, volume, doses, start, n)
        cross(start, work, n)
        save_all(work, out)
