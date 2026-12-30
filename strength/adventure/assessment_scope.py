"""Current assessment targets and level-specific weights, independent of any rating output."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import (
    ability_outcomes,
    carrier_costs,
    carrier_outcomes,
    continuation_audit,
    continuation_review,
    stages_report,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import mission_registry as current
    from . import sanctuary_branch as annex
else:
    import mission_registry as current
    import sanctuary_branch as annex
PUBLIC = ROOT / "docs/work-notes/new-targets-20261226"
IDENTITY = current.review_scope.PUBLIC / "bank.csv"


def build():
    slots = current.targets()
    old = {(int(v["level"]), v["key"]): v for v in data(IDENTITY)}
    require(slots.keys() == old.keys(), "changed task list")
    scope = []
    weights = defaultdict(Counter)
    members = defaultdict(set)
    for key, t in sorted(slots.items()):
        v = old[key]
        require(
            v["source"] == t.book
            and int(v["tier"]) == t.tier
            and v["rankEligible"] == "0"
            and int(v["total"]) == sum(int(v[k]) for k in ("base", "subclass", "fixed"))
            and F(v["assigned"]) == t.weight,
            "wrong membership",
        )
        if t.kind == "registered":
            target = dict(t.parts)
            require(
                t.value(dict.fromkeys(target, None)) == current.Span(0, 1)
                and t.value(dict.fromkeys(target, True)) == current.Span.point(1)
                and t.value(dict.fromkeys(target, False)) == current.Span.point(0),
                "incomplete goal",
            )
        else:
            require(v["kind"] == "candidate", "lost reference")
        count = int(v["total"])
        row = weights[t.tier, t.kind]
        row.update(
            slots=1, coordinates=count, share=t.weight, points=current.budget(*key)
        )
        members[t.tier, t.kind].add(t.level)
        # Keep the indexed units for per-person reevaluation, compress only
        # the human summary of a large exchange like the 1,000 passengers.
        shapes = defaultdict(Counter)
        for name, value in t.parts:
            group = name.split("/")[0]
            shapes[group].update(count=1, price=value)
        labels = " / ".join(
            f"{k} × {c['count']} = {c['price']}" for k, c in shapes.items()
        )
        if t.choices:
            labels = " | ".join(
                ("主评 " if policy == t.primary else "对照 ")
                + policy
                + " "
                + ", ".join(f"{k} {price}" for k, price in parts)
                for policy, parts in sorted(t.choices, key=lambda p: p[0] != t.primary)
            )
        scope.append(
            {
                "tier": t.tier,
                "level": t.level,
                "day": t.key,
                "chapter": t.book,
                "chain": t.chain,
                "setup": t.start,
                "goal": t.goal,
                "conditions": t.scope,
                "state": t.kind,
                "procedure": t.proof,
                "parts": t.units,
                "unitWeights": labels,
                "exposure": t.weight,
                "extent": current.budget(*key),
                "routes": count,
                "entry": t.source,
                "sourceDigest": t.source_digest,
                "definition": t.signature,
                "rankEligible": False,
            }
        )
    require(
        sum(x["routes"] for x in scope) == 29479
        and len({t["definition"] for t in scope}) == 53,
        "mixed source or coverage",
    )
    summary = []
    for tier in range(1, 5):
        active = Counter()
        for kind in ("registered", "pilot", "comparison", "pending"):
            q = weights[tier, kind]
            active.update(q)
            summary.append(
                {
                    "tier": tier,
                    "kind": kind,
                    "levels": " ".join(map(str, sorted(members[tier, kind]))),
                    "count": q["slots"],
                    "routes": q["coordinates"],
                    "share": q["share"],
                    "dayPoints": q["points"],
                    "rankEligible": False,
                }
            )
        require(active["share"] == 1 and active["points"] == 50, "changed stage")
    return scope, summary


def goal_steps():
    # Confirm current lookup keeps the old per-part denominators, including
    # all 1,000 main travelers and the distinct individual rescue slots.
    for (level, k), target in current.targets().items():
        if target.choices:
            current.lily_goals.self_check(target)
            # Record one unit per fact, never an additional day per pricing.
            for name, price in target.parts:
                yield level, k, name, price
            continue
        if not target.parts:
            continue
        if k in ("pangil", "hollow"):
            # The second increment is observable only after its prerequisite.
            later, prior = (
                ("saved", "cleared") if k == "pangil" else ("defeated", "ends")
            )
            for part, weight in target.parts:
                trial = dict.fromkeys(dict(target.parts), False)
                if part == later:
                    trial[prior] = True
                offset = target.value(trial)
                trial[part] = True
                require(
                    target.value(trial) == offset + current.Span.point(weight),
                    "inflated outcome",
                )
                trial[part] = None
                require(
                    target.value(trial) == offset + current.Span(0, weight),
                    "open outcome",
                )
                yield level, k, part, weight
            continue
        seen = set()
        marks = dict.fromkeys((p for p, z in target.parts), False)
        for part, weight in target.parts:
            require(part not in seen, "repeated part")
            seen.add(part)
            marks[part] = True
            require(target.value(marks) == current.Span.point(weight), "inflated unit")
            marks[part] = None
            require(
                target.value(marks) == current.Span(0, weight),
                "unbounded single outcome",
            )
            marks[part] = False
            yield level, k, part, weight


def verify_patrol():
    target = current.current(13, "pyarados")
    names = stages_report.play.book.TRAIL
    require(
        tuple(dict(target.parts)) == (*names, "alliance-and-stone"), "changed persons"
    )
    sums = defaultdict(Counter)
    cache = {}
    for j, case, x, y in continuation_audit.inputs():
        slot = case[1].index(0)
        for family, entry in zip(("original", "farmer"), (x, y), strict=True):
            require(entry[:2] == [case[0], slot], "different deployment")
            for style, title, _, _, groups in entry[2]:
                for g, body, _, _, trials, _ in groups:
                    seq = [[body[0], *v] for _, v, _ in trials] or [body]
                    living, dead = body[0][:2]
                    for ending in seq:
                        witnessed = ability_outcomes.proof(ending, slot)
                        require(
                            len(seq) == (8 if witnessed["arrived"] else 1)
                            and bool(ending[3]) == bool(witnessed["finish"]),
                            "missing credit",
                        )
                        key = living, dead, bool(ending[3])
                        if key not in cache:
                            values = {
                                v: True
                                if living >> n & 1
                                else False
                                if dead >> n & 1
                                else None
                                for n, v in enumerate(names)
                            }
                            values["alliance-and-stone"] = True if ending[3] else None
                            cache[key] = target.value(values)
                        bounds = cache[key]
                        require(
                            bounds.low * 12 == witnessed["lower"]
                            and bounds.high * 12 == witnessed["upper"],
                            "wrong award",
                        )
                        area = sums[family, style, title, g]
                        area.update(
                            observed=1,
                            units=8 // len(seq),
                            low=witnessed["lower"] * (8 // len(seq)),
                            high=witnessed["upper"] * (8 // len(seq)),
                            finish=int(bool(ending[3])),
                        )
    for row in data(continuation_review.PUBLIC / "branches.csv"):
        if row["batch"] != "all":
            continue
        q = sums.pop(tuple(row[k] for k in ("origin", "style", "name", "grid")))
        require(
            q["units"] == 572 * 8
            and [q[k] for k in ("observed", "low", "high", "finish")]
            == [int(row[v]) for v in ("observations", "lower", "original", "finish")],
            "different crew",
        )
        yield {
            "day": target.key,
            "grid": row["grid"],
            "frame": row["origin"],
            "style": row["style"],
            "identity": row["name"],
            "starts": 572,
            "receipts": q["observed"],
            "achieved": q["finish"],
            "lower": F(q["low"], 12 * q["units"]),
            "upper": F(q["high"], 12 * q["units"]),
            "rankEligible": False,
        }
    require(not sums, "unpaired result")


def verify_giant():
    target = current.current(13, "colossus")
    source = carrier_costs.PUBLIC
    control = carrier_outcomes.PUBLIC
    configs = {
        True: target.value({"delivery": True}),
        False: target.value({"delivery": None}),
    }
    # Match the identities of those who crossed with the actual delivery.
    by = defaultdict(Counter)
    with (
        lzma.open(control / carrier_outcomes.TAPE) as tape,
        lzma.open(source / carrier_costs.TAPE) as later,
    ):
        for (seed, slot, members), (start, proof, trials), c in zip(
            map(json.loads, tape),
            map(json.loads, later),
            carrier_costs.audit.test.roster(),
            strict=True,
        ):
            require(
                c[0] == seed == start
                and c[1].index(0) == slot
                and carrier_costs.digest([seed, slot, members]) == proof,
                "wrong opening",
            )
            extra = {
                (who, g, i, row[0]): row
                for who, g, i, entries in trials
                for row in entries
            }
            require(len(extra) == sum(len(q[-1]) for q in trials), "repeated extension")
            for name, _, _, _, boards in members:
                for g, out in boards:
                    for i, (piece, _actions) in enumerate(out):
                        _, body, people, _ = piece
                        for h, (job, marks) in enumerate(people):
                            require(
                                job == carrier_outcomes.OLD.JOBS[h]
                                and bool(marks[4]) == bool(body[h][4]),
                                "no witness at the gate",
                            )
                            previous = bool(marks[4])
                            outcome = extra.pop((name, g, i, job), None)
                            additional = bool(outcome and outcome[5])
                            if additional:
                                post = outcome[5]
                                require(
                                    not previous
                                    and post[8]["delivered"]
                                    and post[9][4]
                                    and post[9][4] & (1 << post[5])
                                    and post[9][4] & (1 << post[6]),
                                    "did not take both pieces through",
                                )
                            value = configs[previous or additional]
                            q = by[name, g, job, i]
                            q.update(
                                n=1,
                                accepted=int(previous or additional),
                                low=int(value.low),
                                high=int(value.high),
                            )
            require(not extra, "missing result")
    for row in data(source / "totals.csv"):
        if row["batch"] != "all":
            continue
        q = by.pop(
            (
                row["name"],
                row["grid"],
                row["task"],
                carrier_costs.PLANS.index(row["plan"]),
            )
        )
        require(
            q["n"] == 572 and q["accepted"] == q["low"] == int(row["finish"]),
            "receipt mismatch",
        )
        yield {
            "day": target.key,
            "grid": row["grid"],
            "frame": row["task"],
            "style": row["plan"],
            "identity": row["name"],
            "starts": 572,
            "receipts": q["n"],
            "achieved": q["accepted"],
            "lower": F(q["low"], q["n"]),
            "upper": F(q["high"], q["n"]),
            "rankEligible": False,
        }
    require(not by, "other class")


def tables():
    plans, weights = build()
    goals = Counter((n, k) for n, k, _, _ in goal_steps())
    require(
        set(goals) == {(n, k) for (n, k), x in current.targets().items() if x.units},
        "missing scoring tests",
    )
    rows = [*verify_patrol(), *verify_giant()]
    return {
        "selection": plans,
        "summary": weights,
        "verification": rows,
        "decisions": annex.receipt_tests(),
        "earlier": annex.scope(),
        "limits": annex.limits(),
    }


def meta():
    files = [
        IDENTITY,
        annex.PRIOR / "audit.json",
        continuation_review.PUBLIC / "evidence.json",
        carrier_costs.PUBLIC / "evidence.json",
        carrier_outcomes.PUBLIC / "evidence.json",
    ]
    return {
        "rankEligible": False,
        "source": annex.checked(),
        "inputs": [sha(f.read_bytes()) for f in files],
        "scripts": {
            Path(m.__file__).stem: sha(Path(m.__file__).read_bytes())
            for m in (
                current,
                annex,
                sys.modules[__name__],
                current.review_scope,
                current.continuity_start,
                current.lily_goals,
                current.chapter_endings,
                current.chapter_endings.mine,
                current.chapter_endings.gates,
                current.current_bank,
                current.day_ranges,
            )
        },
        "conditions": {
            n: sha((current.review_scope.HERE / n).read_bytes())
            for n in (
                "ending_sources.json",
                "review_goals.mjs",
                "card_contracts.mjs",
                "current_contracts.mjs",
                "fire_rescue.mjs",
                "breach_contract.mjs",
                "passage_targets.json",
            )
        },
    }


def run(folder=PUBLIC, write=False):
    if write:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        folder.mkdir()
        ticks = [save(folder, k, t) for k, t in tables().items()]
        (folder / "evidence.json").write_bytes(
            encode(meta() | {"tables": ticks}) + b"\n"
        )
        return ticks
    body = json.loads((folder / "evidence.json").read_bytes())
    manifest = body.pop("tables")
    require(encode(meta()) == encode(body), "input version changed")
    for (k, values), (name, n, h) in zip(tables().items(), manifest, strict=True):
        require(
            name == k + ".csv"
            and len(values) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(v) for k, v in t.items()} for t in values],
            "wrong schedule",
        )
    return {n: l for n, l, h in manifest}


if __name__ == "__main__":
    print(run(Path(sys.argv[1]), True) if len(sys.argv) > 1 else run())
