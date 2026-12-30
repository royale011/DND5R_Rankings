"""Two readings of one rescue history. Missing approaches never enter a formal score."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import (
    assessment_scope,
    mission_registry,
)
from strength.adventure import benefit_review as ledger
from strength.adventure import lily_census as roster
from strength.adventure import lily_goals as steps
from strength.adventure import lily_window as observe
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-awards-20261226"
TIMES = (60, 180, 300, 600)
CONDITIONS = tuple((s, n) for s in observe.LEADS for n in TIMES)
REF = ("Ref", "")
UNITS = 48


def inputs():
    observe.audit()
    target = mission_registry.current(5, "spa")
    require(
        target.kind == "pilot"
        and target.weight == F(1, 18)
        and target.primary == steps.PRIMARY
        and target.parts == steps.MAIN_PARTS,
        "unassigned or overweight",
    )
    return {
        "rankEligible": False,
        "goal": target.signature,
        "generation": roster.audit()["index"],
        "inputs": {
            x.name: sha(x.read_bytes())
            for x in [
                HERE / "lily_awards.mjs",
                Path(__file__),
                Path(steps.__file__),
                Path(mission_registry.__file__),
                HERE / "lily_window.mjs",
            ]
        },
        "prior": [
            sha((p / "evidence.json").read_bytes())
            for p in (observe.PUBLIC, roster.PUBLIC, assessment_scope.PUBLIC)
        ],
    }


def value(mask, protected):
    """A drawn mask says who benefited. It is not a clue given to the player."""
    require(
        type(mask) is int and 0 <= mask < 16 and type(protected) is bool,
        "invalid beneficiary mask",
    )
    people = [
        steps.Receipt(k, ended=1, sheltered=2 if protected else None)
        if mask & (1 << i)
        else steps.Receipt(k)
        for i, k in enumerate(steps.PEOPLE)
    ]
    views = steps.paired(mission_registry.current(5, "spa"), steps.read(people, 2))
    raw = {key: v.low * UNITS for key, v in views.items()}
    require(
        all(v.denominator == 1 for v in raw.values())
        and all(v.high == 1 for v in views.values()),
        "unresolved outcomes lost",
    )
    return {k: int(v) for k, v in raw.items()}


def prepare(people, run, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(
            not p.resolve().is_relative_to(ROOT.resolve()) for p in (people, run, out)
        ),
        "external rollouts",
    )
    cards = roster.hands.lily_people.load(people)
    require(roster.signature(run, cards) == roster.audit(), "wrong volume")
    out.mkdir()
    hook = observe.instrument(out / "clock")
    jobs = [
        Job(
            str(i),
            [
                "node",
                str(HERE / "lily_awards.mjs"),
                str(run),
                str(people / "party.json"),
                str(hook),
                str(out / f"{i}.json"),
                str(i),
                str(n),
            ],
            timeout=2400,
        )
        for i in range(n)
    ]
    for v in run_jobs(jobs, n):
        require(
            not v.error and not v.timed_out and v.exitcode == 0,
            v.key + " " + v.stderr.decode()[-440:],
        )


def materialize(work):
    counts = data(roster.PUBLIC / "routes.csv.gz")
    prior = {
        (v["identity"], v["variant"], int(v["wave"])): v
        for v in counts
        if v["stage"] == "confirmation" and int(v["wave"])
    }
    original = {
        (v["identity"], v["approach"], int(v["seconds"]), v["part"], int(v["wave"])): v
        for v in data(observe.PUBLIC / "opportunity.csv.gz")
    }
    bound = defaultdict(Counter)
    raw = []
    seen = set()
    by_id = {}
    for file in sorted(work.glob("*.json")):
        for packet in json.loads(file.read_bytes()):
            k, variant, role = packet["key"]
            b = packet["batch"]
            index = packet["i"]
            require(
                by_id.setdefault(index, (k, variant)) == (k, variant)
                and (k, variant, b) not in seen,
                "repeated career",
            )
            seen.add((k, variant, b))
            source = prior[k, variant, b]
            require(
                source["role"] == role
                and packet["entered"] == int(source["entered"])
                and packet["flight"] == int(source["departed"])
                and packet["awake"] <= packet["flight"],
                "changed approach",
            )
            settled = packet["secured"]
            stable = sum(settled.values())
            require(
                stable == int(source["started"])
                and stable + packet["awake"] + packet["missing"] == 4576,
                "dropped branch",
            )
            require(
                set(packet["open"]) == {name + str(at) for name, at in CONDITIONS}
                or (not packet["open"] and not packet["awake"]),
                "missing observation",
            )
            for name, sec in CONDITIONS:
                active = packet["open"].get(name + str(sec), {})
                require(
                    sum(active.values()) == packet["awake"],
                    "arrival changed across cutoffs",
                )
                for group, masks in (("safe", settled), ("pending", active)):
                    for mask, num in masks.items():
                        require(
                            mask in ("0", "1", "3", "7", "15")
                            and type(num) is int
                            and num > 0,
                            "unexpected portrait order",
                        )
                        raw.append(
                            {
                                "identity": k,
                                "variant": variant,
                                "wave": b,
                                "setup": name,
                                "seconds": sec,
                                "group": group,
                                "mask": int(mask),
                                "count": num,
                                "rankEligible": False,
                            }
                        )
                        for wave in (0, b):
                            bound[k, variant, wave, name, sec, group][int(mask)] += num
    require(seen == prior.keys() and set(by_id) == set(range(570)), "coverage mismatch")
    raw.sort(
        key=lambda v: (
            v["identity"],
            v["variant"],
            v["wave"],
            v["setup"],
            v["seconds"],
            v["group"],
            v["mask"],
        )
    )
    oracle = {
        (g, mask): value(mask, g == "safe")
        for g in ("safe", "pending")
        for mask in range(16)
    }
    prices = {}
    for (name, var, wave, setup, seconds, group), distribution in bound.items():
        for policy, _ in steps.PLANS:
            v = sum(
                amount * oracle[group, mask][policy]
                for mask, amount in distribution.items()
            )
            if group == "safe":
                require(
                    v
                    == 4
                    * sum(
                        int(prior[name, var, b][policy])
                        for b in ([wave] if wave else (1, 2))
                    ),
                    "changed confirmed points",
                )
            if name in observe.route.CONFIRM:
                o = original[name, setup, seconds, policy, wave]
                expected = (
                    int(o["removed"]) if group == "pending" else int(o["confirmed"]) * 4
                )
                require(expected == v, "different witness or timing")
            prices[name, var, wave, setup, seconds, group, policy] = v
    return prior, bound, prices, raw


def compute(work):
    prior, bound, prices, raw = materialize(work)
    rows = []
    motions = []
    for name, var in sorted({(k, v) for k, v, b in prior}):
        for wave in (0, 1, 2):
            n = 9152 if not wave else 4576
            for setup, at in CONDITIONS:
                for policy, _ in steps.PLANS:
                    pairs = []
                    row = {
                        "identity": name,
                        "variant": var,
                        "role": prior[name, var, 1]["role"],
                        "wave": wave,
                        "setup": setup,
                        "seconds": at,
                        "allocation": policy,
                        "n": n,
                    }
                    for suffix, actor in (("", (name, var)), ("Ref", REF)):
                        a, v = actor
                        key = a, v, wave, setup, at
                        sealed, watch = (
                            sum(bound[*key, g].values()) for g in ("safe", "pending")
                        )
                        known, part = (
                            prices.get((*key, g, policy), 0)
                            for g in ("safe", "pending")
                        )
                        require(
                            0 <= known <= sealed * UNITS
                            and 0 <= part <= watch * (UNITS // 4),
                            "out of bounds",
                        )
                        for k, x in (
                            ("cleared", sealed),
                            ("open", watch),
                            ("missing", n - sealed - watch),
                            ("securedUnits", known),
                            ("cureUnits", part),
                            ("knownUnits", known + part),
                            ("awaitingSafety", part * 3),
                        ):
                            row[k + suffix] = x
                        pairs.append((known, known + part))
                    den = n * UNITS
                    row["observedNet"] = float(F(pairs[0][1] - pairs[1][1], den))
                    # This range concerns only the already verified removals.
                    # It intentionally excludes other unresolved investigations.
                    row["ifNoFurtherTreatmentMin"] = (
                        float(
                            F(pairs[0][1] - pairs[1][1] - row["awaitingSafetyRef"], den)
                        )
                        if (name, var) != REF
                        else 0.0
                    )
                    row["ifNoFurtherTreatmentMax"] = (
                        float(F(pairs[0][1] - pairs[1][1] + row["awaitingSafety"], den))
                        if (name, var) != REF
                        else 0.0
                    )
                    rows.append(dict(row, rankEligible=False))
                    if not wave and (name, var) != REF:
                        motions.append(
                            ledger.flow(
                                f"5/relief/{setup}/{at}/{policy}",
                                name,
                                var,
                                row["role"],
                                policy,
                                "Ref",
                                tuple(F(z, den) for pair in pairs for z in pair),
                                lambda x: (x, x),
                            )
                        )
    history = data(roster.PUBLIC / "history.csv")
    require(len(history) == 2090, "lost earlier comparison")
    for key in sorted({t["scope"] for t in motions}):
        counts = Counter(t["known"] for t in motions if t["scope"] == key)
        require(sum(counts.values()) == 569, "changed sample")
        history.append(dict(scope=key, n=569, **{k: counts[k] for k in ledger.LABELS}))
    return {"units": rows, "beneficiaries": raw, "changes": motions, "history": history}


def publish(work, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, out)),
        "use new external output",
    )
    meta = inputs()
    tables = compute(work)
    out.mkdir()
    meta["tables"] = [
        save(out, k, x, compress=k != "history") for k, x in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print([(k, len(v)) for k, v in tables.items()])


def audit():
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = meta.pop("tables")
    require(meta == inputs(), "wrong input")
    for (f, n, h), (name, total) in zip(
        tabs,
        (
            ("units.csv.gz", 27360),
            ("beneficiaries.csv.gz", None),
            ("changes.csv.gz", 9104),
            ("history.csv", 2106),
        ),
        strict=True,
    ):
        require(
            f == name
            and n == len(data(PUBLIC / f))
            and (total is None or n == total)
            and h == sha((PUBLIC / f).read_bytes()),
            "provenance",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        audit()
    else:
        people, run, work, out = map(Path, sys.argv[1:5])
        prepare(people, run, work, int(sys.argv[5]))
        publish(work, out)
