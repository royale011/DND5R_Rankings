"""Census of conditional observations. Unplayed branches are not failures or imputed point grades."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_breadth as hands
from strength.adventure import lily_route as trial
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha, tree
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-roster-20261226"
VARIABLES = (
    "entered",
    "all",
    "withdrawAll",
    "lost",
    "equal",
    "withdrawLost",
    "withdrawEqual",
    "afterAll",
    "afterLost",
    "afterEqual",
)
STAGES = (
    ("all", "withdrawAll"),
    ("lost", "withdrawLost"),
    ("equal", "withdrawEqual"),
    ("all", "afterAll"),
    ("lost", "afterLost"),
    ("equal", "afterEqual"),
)
SEATS = (1, 2)
UNITS = 12


def metadata():
    trial.audit()
    return {
        "rankEligible": False,
        "source": sha((trial.PUBLIC / "evidence.json").read_bytes()),
        "flair": hands.current_rules(),
        "roster": trial.room.exact.run(),
        "editions": trial.approach.ENGINES,
        "code": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(hands.__file__),
                HERE / "lily_dispatch.mjs",
                Path(hands.named_profiles.__file__),
                Path(hands.named_scenes.__file__),
            )
        },
    }


def signature(directory, rows):
    observed = json.loads((directory / "ready.json").read_bytes())
    index = json.loads((directory / "engines.json").read_bytes())
    require(
        observed["rankEligible"] is False
        and observed["selection"] == digest(rows)
        and observed["index"] == digest(index)
        and len(index) == 570,
        "roster mismatch",
    )
    require(
        set(observed["program"]) == set(trial.approach.ENGINES)
        and set(observed["inputs"]) == {f"{prog}/{co}" for prog, co in index},
        "unknown edition",
    )
    for pname, h in observed["program"].items():
        require(
            digest(tree(directory / pname / "runtime" / "standard")) == h,
            "modified engine",
        )
    for target, h in observed["inputs"].items():
        require(
            sha((directory / target / "field.json").read_bytes()) == h,
            "modified cohort",
        )
    return observed


def validate(directory, rows, n):
    seen = set()
    reference = {}
    index = json.loads((directory / "engines.json").read_bytes())
    prior = {
        (r["identity"], int(r["wave"])): r
        for r in data(trial.PUBLIC / "approach.csv.gz")
        if r["arm"] == "paired"
    }
    check = {
        (r["identity"], int(r["wave"]), r["part"]): r
        for r in data(trial.PUBLIC / "confirmation.csv")
    }
    for i in range(n):
        chunk = json.loads((directory / f"{i}.json").read_bytes())
        require(
            [x["index"] for x in chunk] == list(range(i, 570, n)), "lost worker output"
        )
        for rec in chunk:
            pos = rec["index"]
            key, variant, role = rec["key"]
            require(
                [key, variant, role] == rows[pos][:3]
                and pos not in seen
                and [rec["program"], rec["chapter"]] == index[pos]
                and len(rec["item"]) == 4,
                "incorrect binding",
            )
            seen.add(pos)
            trials = {}
            for case in rec["item"]:
                b, phase = case["pass"], case["large"]
                require(
                    type(b) is int
                    and b in SEATS
                    and type(phase) is bool
                    and (b, phase) not in trials,
                    "wrong wave",
                )
                count = 286 * (trial.REPEATS if phase else 1)
                subject, ref = case["total"], case["baseline"]
                trial.check(subject, count)
                trial.check(ref, count)
                require(
                    reference.setdefault((b, phase), ref) == ref
                    and (key != "Ref" or subject == ref),
                    "reserve differs across editions",
                )
                require(
                    set(case["variance"]) == set(case["differs"]) == set(VARIABLES),
                    "incomplete pairs",
                )
                for k in VARIABLES:
                    require(
                        0 <= case["differs"][k] <= count and case["variance"][k] >= 0,
                        "unmatched samples",
                    )
                require(
                    subject["usingTools"] <= subject["door"]
                    and subject["tries"] == subject["door"]
                    and subject["withdrawEqual"] % 3 == 0
                    and subject["withdrawLost"]
                    == 8 * subject["withdrawFirst"] + subject["withdrawEqual"] // 3,
                    "mismatched approach",
                )
                if not phase and key in trial.approach.FIVE:
                    require(
                        all(int(prior[key, b][k]) == x for k, x in subject.items()),
                        "earlier route differed: " + key,
                    )
                if phase and key in trial.CONFIRM:
                    for m in trial.TERMS:
                        require(
                            int(check[key, b, m]["value"]) == subject[m],
                            "different independent start",
                        )
                    for m in set(trial.TERMS) & set(VARIABLES):
                        item = check[key, b, m]
                        require(
                            int(item["different"]) == case["differs"][m]
                            and abs(
                                float(item["samplingSE"])
                                - error(case["variance"][m], count, m)
                            )
                            < 1e-12,
                            "noise mismatch",
                        )
                trials[b, phase] = case
            yield (key, variant, role), trials, rec["program"], rec["chapter"]
    require(len(seen) == 570, "missing career")


def scale(k):
    return UNITS if k.lower().endswith(("lost", "equal")) else 1


def error(v, n, k):
    # Independent fixed trios inside each wave. Combine waves retaining
    # their planned equal mass instead of blending away a batch difference.
    return (v / (trial.REPEATS - 1)) ** 0.5 / (n * scale(k))


def totals(cases, wave, phase):
    ticks = [cases[b, phase] for b in (SEATS if not wave else (wave,))]

    def add(k):
        return {name: sum(t[k][name] for t in ticks) for name in ticks[0][k]}

    return (
        add("total"),
        add("baseline"),
        add("variance"),
        add("differs"),
        286 * len(ticks) * (trial.REPEATS if phase else 1),
    )


def tables(directory, people, n):
    roster = hands.lily_people.load(people)
    volume = signature(directory, roster)
    values = sorted(validate(directory, roster, n))
    arms = []
    changes = []
    for (key, var, role), cases, program, chapter in values:
        for phase in (False, True):
            for wave in (1, 2, 0):
                own, ref, variance, different, count = totals(cases, wave, phase)
                row = dict(
                    identity=key,
                    variant=var,
                    role=role,
                    program=program,
                    cohort=chapter,
                    stage="confirmation" if phase else "initial",
                    wave=wave,
                    n=count,
                    **own,
                )
                for k in VARIABLES:
                    den = count * scale(k)
                    row[k + "Reserve"] = ref[k]
                    row[k + "Net"] = float(F(own[k] - ref[k], den))
                    row[k + "SE"] = error(variance[k], count, k) if phase else ""
                    row[k + "Changed"] = different[k]
                arms.append(dict(row, rankEligible=False))
                if wave or key == "Ref" or not phase:
                    continue
                for old, new in STAGES:
                    den = count * scale(old)
                    z = ledger.flow(
                        "5/tower-wide/" + old + "/" + new,
                        key,
                        var,
                        role,
                        old,
                        "Ref",
                        tuple(F(a[t], den) for a in (own, ref) for t in (old, new)),
                        lambda t: (t, t),
                    )
                    changes.append(z)
    history = data(trial.PUBLIC / "history.csv")
    require(len(history) == 2084, "lost history")
    for old, new in STAGES:
        scope = "5/tower-wide/" + old + "/" + new
        labels = Counter(x["known"] for x in changes if x["scope"] == scope)
        require(sum(labels.values()) == 569, "incomplete comparison")
        history.append(
            dict(scope=scope, n=569, **{k: labels[k] for k in ledger.LABELS})
        )
    return volume, {"routes": arms, "changes": changes, "history": history}


def generate(root, people, work, out, n):
    require(
        1 <= n <= 16
        and not work.exists()
        and not out.exists()
        and not any(
            p.resolve().is_relative_to(ROOT.resolve())
            for p in (root, people, work, out)
        ),
        "new external folders",
    )
    meta = metadata()
    hands.issue(root, people, work)
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_dispatch.mjs"),
                str(work),
                str(people / "party.json"),
                str(work / f"{i}.json"),
                str(i),
                str(n),
            ],
            timeout=2400,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(
            not r.error and not r.timed_out and r.exitcode == 0,
            r.key + " " + r.stderr.decode()[-610:],
        )
    volume, rows = tables(work, people, n)
    meta["volume"] = volume
    out.mkdir()
    meta["tables"] = [save(out, k, t, compress=k != "history") for k, t in rows.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print([(k, len(t)) for k, t in rows.items()])


def audit():
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    volume = meta.pop("volume")
    tables = meta.pop("tables")
    require(
        meta == metadata()
        and not volume["rankEligible"]
        and set(volume["program"]) == set(trial.approach.ENGINES),
        "check trials",
    )
    for (k, v, h), (name, count) in zip(
        tables,
        (("routes.csv.gz", 3420), ("changes.csv.gz", 3414), ("history.csv", 2090)),
        strict=True,
    ):
        require(
            k == name
            and v == count == len(data(PUBLIC / k))
            and h == sha((PUBLIC / k).read_bytes()),
            "check table",
        )
    return volume


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        generate(*map(Path, sys.argv[1:5]), int(sys.argv[5]))
