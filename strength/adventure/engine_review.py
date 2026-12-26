"""One set of paid stops, six treatments. Average a replacement's opportunities on the same denominator."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import engine_receipts as audit
from strength.adventure import engine_retry as runner
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/engine-recovery-20261226"
TAPE = "pending.jsonl.xz"
STEPS = ("touch", "sample", "exact", "adjacent", "step", "persist", "throughFive")
MEASURES = (
    "n",
    "paid",
    "third",
    "fourth",
    "fifth",
    "suppressed",
    "attempted",
    "additional",
    "harm",
    "pendingAid",
    "reserve",
    "miss",
    "pickup",
    "piece",
    "sent",
    "safe",
    "dead",
    "unknown",
    "through",
    "selfSafe",
    "friends",
)
PLANS = ("natural", "adjacent", "step")


def average(entries):
    require(len(entries) in (1, 20), "each d20 has one vote")
    total = Counter(n=1)
    for k in MEASURES[1:]:
        total[k] = F(sum(x[k] for x in entries), len(entries))
    require(
        total["pickup"] + total["pendingAid"] + total["reserve"] + total["miss"] == 1
        and total["sent"] <= total["piece"] <= total["pickup"]
        and total["safe"] == total["friends"] + total["selfSafe"]
        and total["safe"] + total["dead"] + total["unknown"] == 4 * total["pickup"],
        "unpaid or missing endpoint",
    )
    return total


def read(mode, entry, seat):
    name, _, base, arms, faces, rescues, additional, higher = entry
    require(
        name in runner.MODES
        and [q[0] for q in arms] == list(runner.ORDER)
        and (arms[0][1] == "needs-care") == bool(rescues),
        "missing control",
    )
    a, b = arms
    sequence = [
        [audit.hand(base, a)],
        [audit.hand(base, b)],
        audit.receipt(base, b, faces),
    ]
    observed = []
    current = base
    if rescues:
        for condition, (proof, attempt, dice) in zip(PLANS, rescues, strict=True):
            observed.append(audit.recovery(mode, base, proof, condition))
            require(
                (attempt is None)
                == (condition == "natural" or proof[5] in ("dead", "expiry")),
                "continued while nobody was ready",
            )
            if condition == "natural":
                continue
            current = [proof[6][0] + 1, *proof[6][1:]]
            b, faces = attempt, dice
            sequence.append(audit.receipt(current, b, faces) if b else sequence[2])
    else:
        sequence.extend([sequence[2], sequence[2]])
    if b:
        ends = []
        for q, line in zip(faces or [b], additional, strict=True):
            s = audit.continued(current, q, line)
            last = line[-1] if line else q
            require(last[-1] is None or last[-1][-2] == seat, "wrong participant")
            ends.append(s)
        sequence.append(ends)
    else:
        require(not additional, "unpaid action")
        sequence.append(sequence[-1])
    require(
        all(not x["fourth"] and not x["fifth"] for stage in sequence for x in stage),
        "bypassed third-level limit",
    )
    if higher:
        require(b and b[3] < 0, "higher slot when a third-level slot was used")
        variant, series, more = higher
        prices = audit.receipt(current, variant, series)
        require(
            len(prices) == 20 and all(t["fourth"] + t["fifth"] == 1 for t in prices),
            "invalid higher rank",
        )
        sequence.append(
            [
                audit.continued(current, q, line)
                for q, line in zip(series, more, strict=True)
            ]
        )
    else:
        sequence.append(sequence[-1])
    return list(map(average, sequence)), observed


def collect(folder):
    active = defaultdict(Counter)
    changes = defaultdict(Counter)
    held = defaultdict(set)
    payments = Counter()
    with lzma.open(folder / TAPE) as raw:
        for _, case, wanted in runner.inputs():
            seed, teams = json.loads(next(raw))
            require(case[0] == seed, "different trial")
            for info, expected in zip(teams, wanted, strict=True):
                origin, style, tag, g, rows = info
                require(
                    info[:4] == expected[:4] and [v[0] for v in rows] == expected[-1],
                    "lost ending",
                )
                for item in rows:
                    arm, key, _, options, _, rescues, _, _ = item
                    require([arm, key, 1] in expected[-2], "changed engine room")
                    measured, health = read(g, item, case[1].index(0))
                    for variant, t in zip(STEPS, measured, strict=True):
                        active[origin, style, tag, g, arm, variant].update(t)
                    if options[1][3] >= 0:
                        k = seed, options[1][3], options[1][4]
                        payments[k] += 1
                    for variant, detail in zip(PLANS, health):
                        changes[g, variant].update(detail)
                    if rescues:
                        for ix, iy in ((0, 1), (1, 2)):
                            t = changes[g, PLANS[iy]]
                            delta = health[ix]["death"] - health[iy]["death"]
                            t["prevented"] += delta
                            if delta > 0:
                                held[g, PLANS[iy]].add(seed)
                            t["delayed"] += int(
                                health[ix]["natural"] and health[iy]["wait"]
                            )
        require(not raw.read(1), "unexpected record")
    rows = []
    contrast = []
    total = defaultdict(Counter)
    for (origin, style, tag, g, arm, policy), t in sorted(active.items()):
        reserve = active["original", "reserve", "off", g, arm, policy]
        total[policy].update(t)
        rows.append(
            {
                "input": origin,
                "style": style,
                "name": tag,
                "grid": g,
                "exit": arm,
                "policy": policy,
                **{k: t[k] for k in MEASURES},
                "reserveSent": reserve["sent"],
                "change": t["sent"] - reserve["sent"],
                "openings": 572,
                "rankEligible": False,
            }
        )
    for prior, label in (
        (runner.style_report, "original"),
        (runner.origin_results, "farmer"),
    ):
        samples = data(prior.PUBLIC / "styles.csv")
        by = {
            (v["grid"], v["exit"], v["name"]): F(v["point"])
            for v in samples
            if v["repeat"] == "8" and v["batch"] == "all"
        }
        for (g, m, k), value in by.items():
            for policy in STEPS:
                incA = active[label, "archer", k, g, m, policy]["sent"]
                incB = active["original", "front", k, g, m, policy]["sent"]
                incR = active["original", "reserve", "off", g, m, policy]["sent"]
                delta = (F(incA + incB, 2) - incR) / (2 * 572)
                require(type(delta) is F, "missing arm")
                contrast.append(
                    {
                        "input": label,
                        "grid": g,
                        "exit": m,
                        "name": k,
                        "policy": policy,
                        "archer": incA,
                        "front": incB,
                        "replacement": incR,
                        "before": value,
                        "change": delta,
                        "after": value + delta,
                        "rankEligible": False,
                    }
                )
    health_rows = [
        {
            "grid": g,
            "policy": p,
            **{
                k: v[k]
                for k in (
                    "n",
                    "alone",
                    "accessible",
                    "paidWalk",
                    "walk",
                    "death",
                    "natural",
                    "wait",
                    "hours",
                    "prevented",
                    "delayed",
                )
            },
            "changedSeeds": len(held[g, p]),
            "rankEligible": False,
        }
        for (g, p), v in sorted(changes.items())
    ]
    focus = [
        {"seed": k, "caster": a, "check": b, "used": n, "rankEligible": False}
        for (k, a, b), n in sorted(payments.items())
    ]
    stats = [
        {"policy": p, **{k: total[p][k] for k in MEASURES}, "rankEligible": False}
        for p in STEPS
    ]
    return {
        "arms": rows,
        "triage": health_rows,
        "rolls": focus,
        "cases": stats,
        "change": contrast,
    }


def meta(folder):
    return {
        "rankEligible": False,
        "source": runner.stamp(),
        "reader": sha(Path(__file__).read_bytes()),
        "checks": sha(Path(audit.__file__).read_bytes()),
        "tape": sha((folder / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(runner.stamp()),
        "unverified input",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, v) for k, v in collect(out).items()]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"tables": tables}) + b"\n")


def verify(out=PUBLIC):
    basis = json.loads((out / "evidence.json").read_bytes())
    tables = basis.pop("tables")
    require(encode(meta(out)) == encode(basis), "changed receipt")
    for (key, values), (name, n, h) in zip(collect(out).items(), tables, strict=True):
        require(
            key + ".csv" == name
            and len(values) == n
            and sha((out / name).read_bytes()) == h
            and data(out / name) == [{k: str(v) for k, v in x.items()} for x in values],
            "wrong summary",
        )
    return {k: n for k, n, _ in tables}


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
