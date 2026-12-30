"""Episode-based comparison on a fixed allied approach. Unseen routes are not rated."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_people
from strength.adventure import lily_report as room
from strength.adventure import lily_tower as approach
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha, tree
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-combat-20261226"
ARMS = (
    "paired",
    "claw",
    "seat",
    "window",
    "strike",
    "grab",
    "longer",
    "minute",
    "mundane",
    "stored",
    "bare",
)
CHANGES = (*ARMS[1:], "withdraw", "secondDay")
CHUNK = 10


def inputs():
    room.audit()
    return {
        "rankEligible": False,
        "review": approach.verify(),
        "code": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(approach.__file__),
                HERE / "lily_recheck.mjs",
                HERE / "lily_confirmation.mjs",
                Path(approach.social_roster.__file__),
                Path(approach.burden_sheets.__file__),
                HERE / "lily_engagement.mjs",
            )
        },
        "prior": sha((room.PUBLIC / "evidence.json").read_bytes()),
        "batches": [[51239000, 286], [51240000, 286]],
    }


def check(row, n):
    require(all(type(x) is int and x >= 0 for x in row.values()), "negative count")
    require(
        row["entered"] <= row["door"] <= row["ilmar"] <= n
        and row["entered"] <= row["tries"] <= 10 * n,
        "door",
    )
    require(
        row["departed"] <= row["window"] <= row["attempted"] <= row["entered"]
        and row["held"] <= row["reacted"] <= row["window"]
        and row["departed"] <= row["escapeHP"] <= 26 * row["departed"],
        "escaped is not dead",
    )
    require(
        row["started"] <= row["won"] <= row["local"] <= row["entered"]
        and row["local"] - row["won"] <= row["departed"]
        and row["withLoss"] <= row["dead"],
        "encounter not cleared",
    )
    require(
        row["all"] <= row["first"] <= row["started"]
        and row["all"] <= row["afterAll"] <= row["started"]
        and row["all"] + row["conditionalAll"] == row["withdrawAll"] <= row["local"]
        and row["conditionalAll"] <= row["departed"],
        "different continuation",
    )
    require(
        row["lost"] == 8 * row["first"] + row["recovered"]
        and row["equal"] == 3 * row["recovered"]
        and row["recovered"] <= 4 * row["started"]
        and row["lost"] <= row["afterLost"] <= row["started"] * 12
        and row["equal"] <= row["afterEqual"] <= row["started"] * 12
        and row["all"] + row["stockGain"] == row["fullStock"] + row["stockLoss"],
        "duplicated gain",
    )


def aggregate(root):
    grid = {}
    checks = []
    original = {}
    for b in (1, 2):
        for i in range(CHUNK):
            stamp = f"{b}-{i}"
            cells = json.loads((root / stamp).read_bytes())
            require(
                [k for t, k, a, delta in cells] == list(approach.FIVE[i::CHUNK]),
                "wrong participant",
            )
            for batch, name, arms, branches in cells:
                require(batch == b and tuple(arms) == ARMS, "wrong approach")
                for arm, row in arms.items():
                    check(row, 286)
                    grid[b, name, arm] = row
                    require(
                        row["ilmar"] == arms["paired"]["ilmar"]
                        and row["door"] == arms["paired"]["door"],
                        "changed visit",
                    )
                    if arm not in ("longer", "minute", "stored", "bare"):
                        require(
                            row["entered"] == arms["paired"]["entered"],
                            "changed opportunity",
                        )
                require(
                    arms["paired"]["entered"]
                    <= arms["longer"]["entered"]
                    <= arms["minute"]["entered"],
                    "lost options",
                )
                for branch in branches:
                    if branch["mode"] not in ("lost", "gained"):
                        continue
                    k = name, branch["seed"]
                    require(
                        k not in original
                        and branch["hero"] == name
                        and branch["seed"] == 51238000 + 1000 * b + branch["t"],
                        "duplicate node",
                    )
                    original[k] = (branch["mode"], digest(branch))
            checks += json.loads((root / (stamp + ".retry")).read_bytes())
    require(len(grid) == 2 * len(approach.FIVE) * len(ARMS), "incomplete")
    require(
        Counter((v["hero"], v["seed"], v["batch"]) for v in checks)
        == Counter((k, seed, b) for k, seed in original for b in (1, 2)),
        "unmatched follow-up",
    )
    for item in checks:
        mode, h = original[item["hero"], item["seed"]]
        item["origin"] = h
        require(
            item["n"] == 512
            and item["kept"] == item["both"] + item["worse"]
            and item["renewed"] == item["both"] + item["better"]
            and item["mode"] == mode
            and not item["rankEligible"],
            "invalid paired continuation",
        )
    for name in approach.FIVE:
        for arm in ARMS:
            grid[0, name, arm] = {
                k: v + grid[2, name, arm][k] for k, v in grid[1, name, arm].items()
            }
            check(grid[0, name, arm], 572)
        item = grid[0, name, "paired"]
        require(
            sum(k == name for k, seed in original)
            == item["stockGain"] + item["stockLoss"],
            "missing crossovers",
        )
    results = []
    gap = []
    for (b, name, arm), row in sorted(grid.items()):
        ref = grid[b, "Ref", arm]
        n = 286 if b else 572
        q = dict(wave=b, identity=name, arm=arm, n=n, **row)
        for k, scale in (
            ("all", 1),
            ("lost", 12),
            ("equal", 12),
            ("withdrawAll", 1),
            ("withdrawLost", 12),
            ("withdrawEqual", 12),
            ("afterAll", 1),
        ):
            q[k + "Net"] = float(F(row[k] - ref[k], scale * n))
        # Unhandled scenes are neither failed contracts nor measured intervals.
        q["unsettled"] = n - row["started"]
        q["rankEligible"] = False
        results.append(q)
        if arm != "paired" or name == "Ref" or b:
            continue
        for k in CHANGES:
            alt = {"withdraw": "withdrawAll", "secondDay": "afterAll"}.get(k)
            col = alt or "all"
            a = "paired" if alt else k
            gap.append(
                ledger.flow(
                    "5/tower/" + k,
                    name,
                    "",
                    "selected",
                    "all-confirmed",
                    "Ref",
                    tuple(
                        F(grid[0, p, m][metric], n)
                        for p in (name, "Ref")
                        for m, metric in [("paired", "all"), (a, col)]
                    ),
                    lambda x: (x, x),
                )
            )
    history = data(room.PUBLIC / "history.csv")
    require(len(history) == 2072, "wrong earlier comparison")
    for name in CHANGES:
        scope = "5/tower/" + name
        counts = Counter(v["known"] for v in gap if v["scope"] == scope)
        require(sum(counts.values()) == len(approach.FIVE) - 1, "missing reference")
        history.append(
            dict(
                scope=scope,
                n=len(approach.FIVE) - 1,
                **{k: counts[k] for k in ledger.LABELS},
            )
        )
    return {"approach": results, "follow": checks, "changes": gap, "history": history}


CONFIRM = (
    "Ref",
    "Cleric",
    "Monk/Warrior of Mercy/XPHB",
    "Rogue",
    "Ranger",
    "Paladin",
    "Monk",
)
TERMS = (
    "ilmar",
    "entered",
    "window",
    "departed",
    "started",
    "first",
    "lost",
    "equal",
    "all",
    "afterAll",
    "withdrawFirst",
    "withdrawLost",
    "withdrawEqual",
    "withdrawAll",
)
REPEATS = 16


def contrasts(folder):
    """Within each trio, compare each paired start before aggregating or assessing noise."""
    bins = {}
    for batch in (1, 2):
        for rep in range(REPEATS):
            text = json.loads((folder / f"confirm-{batch}-{rep}").read_bytes())
            require(
                text["b"] == batch
                and text["pass"] == rep
                and tuple(text["sample"]) == CONFIRM
                and tuple(text["endpoints"]) == TERMS,
                "wrong cohort",
            )
            require(len(text["result"]) == 286, "incomplete run")
            for t, (seed, party) in enumerate(text["result"]):
                require(
                    seed == 53000000 + batch * 100000 + rep * 1000 + t
                    and seed not in bins,
                    "wrong or repeated start",
                )
                require(
                    len(party) == len(CONFIRM)
                    and all(
                        len(row) == len(TERMS)
                        and all(
                            type(x) is int
                            and 0
                            <= x
                            <= (12 if k.lower().endswith(("equal", "lost")) else 1)
                            for k, x in zip(TERMS, row, strict=True)
                        )
                        for row in party
                    ),
                    "bad result",
                )
                for row in party:
                    obj = dict(zip(TERMS, row, strict=True))
                    require(
                        obj["all"] <= obj["started"] <= obj["entered"] <= obj["ilmar"]
                        and obj["all"] <= obj["afterAll"] <= obj["started"]
                        and obj["all"] <= obj["withdrawAll"] <= obj["entered"]
                        and obj["equal"] % 3 == obj["withdrawEqual"] % 3 == 0
                        and obj["equal"] + 24 * obj["first"] == 3 * obj["lost"]
                        and obj["withdrawEqual"] + 24 * obj["withdrawFirst"]
                        == 3 * obj["withdrawLost"],
                        "inconsistent evidence",
                    )
                bins[seed] = party

    for batch in (1, 2, 0):
        batches = (batch,) if batch else (1, 2)
        m = REPEATS * len(batches)
        for pos, hero in enumerate(CONFIRM):
            for j, k in enumerate(TERMS):
                rate = 12 if k.lower().endswith(("equal", "lost")) else 1
                total = ref = flips = 0
                variance = 0
                for t in range(286):
                    d = d2 = 0
                    for b in batches:
                        for rep in range(REPEATS):
                            group = bins[53000000 + b * 100000 + rep * 1000 + t]
                            own, other = group[pos][j], group[0][j]
                            total += own
                            ref += other
                            flips += int(own != other)
                            d += own - other
                            d2 += (own - other) ** 2
                    variance += m * d2 - d * d
                n = m * 286
                yield {
                    "wave": batch,
                    "identity": hero,
                    "part": k,
                    "units": rate,
                    "n": n,
                    "value": total,
                    "reference": ref,
                    "different": flips,
                    "delta": float(F(total - ref, n * rate)),
                    "samplingSE": (variance / (m - 1)) ** 0.5 / (n * rate),
                    "rankEligible": False,
                }


def build(src, work, out, workers):
    require(
        1 <= workers <= 16
        and not work.exists()
        and not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (src, work, out)
        ),
        "fresh external volume",
    )
    meta = inputs()
    native = work / "native"
    work.mkdir()
    approach.generate(native, src)
    stamp = json.loads((native / "native.json").read_bytes())
    require(
        stamp["field"] == sha((native / "field.json").read_bytes())
        and stamp["native"] == digest(tree(native / "runtime"))
        and stamp["rankEligible"] is False,
        "incorrect materialization",
    )
    meta["native"] = stamp
    lily_people.load(src)
    tasks = [f"{b}-{i}" for b in (1, 2) for i in range(CHUNK)]

    def job(k, stage):
        b, i = k.split("-")
        p = str(src / "party.json")
        path = str(work / k)
        command = (
            [str(HERE / "lily_recheck.mjs"), p, path, path + ".retry", "512"]
            if stage
            else [
                str(HERE / "lily_engagement.mjs"),
                str(native),
                p,
                path,
                b,
                i,
                str(CHUNK),
            ]
        )
        return Job(k, ["node", *command], timeout=600)

    for stage in (False, True):
        for x in run_jobs([job(k, stage) for k in tasks], workers):
            require(
                not x.timed_out and not x.error and not x.exitcode,
                x.key + " " + x.stderr.decode()[-512:],
            )
    jobs = [
        Job(
            f"confirm-{b}-{k}",
            [
                "node",
                str(HERE / "lily_confirmation.mjs"),
                str(native),
                str(src / "party.json"),
                str(work / f"confirm-{b}-{k}"),
                str(b),
                str(k),
            ],
            timeout=600,
        )
        for b in (1, 2)
        for k in range(REPEATS)
    ]
    for j in run_jobs(jobs, workers):
        require(
            j.exitcode == 0 and not j.error and not j.timed_out,
            j.key + " " + j.stderr.decode()[-360:],
        )
    require(stamp["native"] == digest(tree(native / "runtime")), "modified runtime")
    tabs = aggregate(work)
    tabs["confirmation"] = list(contrasts(work))
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k == "approach") for k, v in tabs.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print([(k, len(v)) for k, v in tabs.items()])


def audit():
    v = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = v.pop("tables")
    engine = v.pop("native")
    require(
        v == inputs()
        and not engine["rankEligible"]
        and engine.items() >= approach.verify().items(),
        "wrong tower inputs",
    )
    for (name, n, h), k in zip(
        tabs,
        (
            "approach.csv.gz",
            "follow.csv",
            "changes.csv",
            "history.csv",
            "confirmation.csv",
        ),
        strict=True,
    ):
        require(
            k == name
            and sha((PUBLIC / k).read_bytes()) == h
            and n == len(data(PUBLIC / k)),
            "invalid report",
        )
    return engine


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        build(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
