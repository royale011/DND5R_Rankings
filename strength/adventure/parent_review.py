"""Fail closed outside the exact parent action trace and the four selected skills."""

import gzip
import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import patrol_parent as pilot
from strength.adventure import review_budget as budget
from strength.adventure import road_prune, skill_parent
from strength.adventure import volunteer_rescue_check as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/parent-test-20261227"
DAYS = ("full", "support", "swap", "breadth", "minimum", "alternate")


def freeze(src, dst):
    records = [
        [k[0], json.loads((src / (str(k[0]) + ".json")).read_bytes())]
        for k in pilot.patrol.model.fresh()
    ]
    proof = json.loads((src / "proof.json").read_bytes())
    require(
        proof["topic"] == "probe"
        and proof["cores"] == 16
        and len(proof["items"]) == 16,
        "use all lanes on the original machine",
    )
    for i, row in enumerate(proof["items"]):
        require(
            digest(
                [[k, digest([r[:-1] for r in items])] for k, items in records[i::16]]
            )
            == row["result"],
            "altered trace",
        )
    (dst / "trials.json.gz").write_bytes(
        gzip.compress(encode(records), mtime=0, compresslevel=7)
    )


def replay(tape):
    values = defaultdict(Counter)
    indices = {
        t["identity"]: int(t["index"])
        for t in data(ROOT / "docs/work-notes/volunteers-20261225/parties.csv")
    }
    inputs = json.loads(gzip.decompress(tape))
    require(
        len(inputs) == 572
        and digest(pilot.scope())
        == "819573b3487b3be5e34c0e073757c0f6c77f6d7422be1e99eed33fbe3454275c",
        "unreviewed run",
    )
    require(
        sha((prior.PUBLIC / prior.TAPE).read_bytes())
        == json.loads((prior.PUBLIC / "evidence.json").read_bytes())["tape"],
        "cohort changed",
    )
    with lzma.open(prior.PUBLIC / prior.TAPE) as old:
        for case, (seed, rows), original in zip(
            pilot.patrol.model.fresh(), inputs, old, strict=True
        ):
            k, signed, *_ = json.loads(original)
            require(
                k == case[0] == seed
                and len(rows) == 6
                and {(t[0], t[1]) for t in rows}
                == {
                    (role, mode)
                    for role in pilot.SELECTED
                    for mode in ("square", "alternating")
                },
                "not paired",
            )
            for role, mode, label, seen, same, base, full, fast, clock in rows:

                def saved(name, offset=int(mode == "square"), records=signed):
                    return digest(records[indices[name] * 2 + offset][2])

                require(
                    type(same) is bool
                    and label == pilot.rule(role, same, seen)
                    and base == saved(pilot.SELECTED[role])
                    and full == fast == saved(role),
                    "different slot or result",
                )
                require(
                    label != pilot.EMPTY or fast == base,
                    "claimed hit without the same entire record",
                )
                require(
                    len(clock) == 3
                    and all(type(n) is int and n >= 0 for n in clock)
                    and clock[-1],
                    "missing timing",
                )
                totals = values[role, mode]
                totals.update(
                    n=1,
                    hit=int(label == pilot.EMPTY),
                    equal=int(base == full),
                    parent=clock[0],
                    reuse=clock[1],
                    fresh=clock[2],
                    hitCost=clock[2] if label == pilot.EMPTY else 0,
                )
                totals[label] += 1
    rows = []
    for (key, mode), v in sorted(values.items()):
        require(v["n"] == 572, "no truncated rotation")
        rows.append(
            {
                "subclass": key,
                "grid": mode,
                "n": v["n"],
                "sameOutcome": v["equal"],
                "hit": v["hit"],
                "heldBack": v["equal"] - v["hit"],
                **{
                    k: v[k]
                    for k in (
                        "card",
                        "custody",
                        "heal",
                        "initiative",
                        "slay",
                        "defence",
                    )
                },
                "matchedWorkPct": round(100 * v["hitCost"] / v["fresh"], 3),
                "parentCpu": v["parent"] / 1e6,
                "withCacheCpu": v["reuse"] / 1e6,
                "freshCpu": v["fresh"] / 1e6,
                "savedCpuPct": round(100 * (1 - v["reuse"] / v["fresh"]), 3),
                "rankEligible": False,
            }
        )
    return rows


def ten_minutes():
    records = data(budget.PUBLIC / "subclass.csv")
    rows = []
    for v in records:
        if v["set"] not in DAYS:
            continue
        amount = float(v["mean"]) * 60
        rows.append(
            {
                "cohort": v["class"],
                "bank": v["set"],
                "pc": v["pc"],
                "pace": v["pace"],
                "minutes": round(amount, 3),
                "multiple": round(amount / 10, 3),
                "mustSavePct": round(100 * (1 - 10 / amount), 4),
                "rankEligible": False,
            }
        )
    return rows


def make(src, out):
    roster = data(src / "skills.csv")
    require(
        len(roster) == 439
        and {v["identity"] for v in roster} == budget.decks().keys()
        and all(
            v["rankEligible"] == "False"
            and 0 <= F(v["inherited"]) <= 1
            and 0 <= int(v["reused"]) <= int(v["forms"])
            for v in roster
        ),
        "unaudited skills",
    )
    projection = data(src / "delegation.csv")
    for own, record in zip(roster, projection, strict=True):
        require(
            record["identity"] == own["identity"]
            and record["rankEligible"] == "False"
            and record["series"] == own["series"]
            and own["sameDistribution"] == record["sameMenu"]
            and int(record["dominated"]) + int(record["remaining"])
            == (0 if record["sameMenu"] == "True" else 286),
            "different assignment",
        )
    witness = road_prune.verify(
        json.loads((src / "menu.json").read_bytes()),
        json.loads((budget.PUBLIC / "events.json").read_bytes()),
    )
    results = replay((src / "trials.json.gz").read_bytes())
    files = [
        src / "skills.csv",
        src / "trials.json.gz",
        HERE / "skill_parent.py",
        HERE / "road_prune.py",
        HERE / "scout_pruning.py",
        src / "menu.json",
        src / "delegation.csv",
        budget.PUBLIC / "events.json",
        HERE / "patrol_parent.py",
        Path(__file__),
        budget.PUBLIC / "subclass.csv",
        prior.PUBLIC / "evidence.json",
        skill_parent.scout.PUBLIC / "roles.csv.gz",
    ]
    proof = {
        "rankEligible": False,
        "source": {p.name: sha(p.read_bytes()) for p in files},
        "runtime": pilot.scope(),
        "menu": witness,
        "panels": [save(out, "guard", results), save(out, "goal", ten_minutes())],
    }
    (out / "evidence.json").write_bytes(encode(proof))
    return proof


HERE = Path(__file__).parent


def verify():
    with TemporaryDirectory() as temp:
        where = Path(temp)
        record = make(PUBLIC, where)
        for dest in where.iterdir():
            require(
                dest.read_bytes() == (PUBLIC / dest.name).read_bytes(),
                "changed summary",
            )
        return record


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(verify()["panels"])
    else:
        controls, skills, comparison, trial, out = map(Path, sys.argv[1:])
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "fresh external output",
        )
        out.mkdir()
        freeze(controls, out)
        (out / "delegation.csv").write_bytes(
            (comparison / "delegation.csv").read_bytes()
        )
        (out / "menu.json").write_bytes((trial / "timing.json").read_bytes())
        (out / "skills.csv").write_bytes((skills / "skills.csv").read_bytes())
        print(make(out, out)["panels"])
