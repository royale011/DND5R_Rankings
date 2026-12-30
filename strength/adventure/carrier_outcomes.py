"""Cross-check the four declared policies on independent trios and paired reserves."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import carrier_control as test
    from . import carrier_yield as study
else:
    import carrier_control as test
    import carrier_yield as study
OLD = study.prior
PUBLIC = ROOT / "docs/work-notes/rope-check-20261226"
TAPE = "roster.jsonl.xz"
PLANS = ("base", "give", "hold", "share")
MATCHES = (
    ("base", "give"),
    ("hold", "share"),
    ("base", "hold"),
    ("give", "share"),
    ("base", "share"),
)
SCORES = (
    "finish",
    "safe",
    "dead",
    "unknown",
    "me",
    "friends",
    "tests",
    "blast",
    "escaped",
)
FILES = ("totals", "matched", "history", "directions")


def dominates(a, b):
    return (
        a["finish"] >= b["finish"]
        and a["safe"] >= b["safe"]
        and a["dead"] <= b["dead"]
        and any(a[x] != b[x] for x in ("finish", "safe", "dead"))
    )


def contribution(v, tag, n):
    if tag == "finish":
        return F(v[tag], n), F(1)
    return F(v["safe"], 4 * n), F(v["safe"] + v["unknown"], 4 * n)


def score(variants, seed, slot, job):
    # Keep the base record pristine for each colliding option, including
    # the rope that is already at the lip and the identity of its first user.
    require(len(variants) == 4, "missing strategy")
    baseline = variants[0][0]
    outcomes = {}
    for i, (name, (policy, release)) in enumerate(zip(PLANS, test.RULES, strict=True)):
        piece, notes = variants[i]
        before = variants[i - int(release)][0]
        require(not notes or release, "unearned action")
        origin = OLD.endpoint(job, seed, slot, baseline, before, "matched", policy, {})
        action = study.branch(before, (piece, notes), seed, slot, policy, job)
        require(
            not release or all(origin[x] == action["prior_" + x] for x in SCORES),
            "changed before switching",
        )
        require(
            action["safe"] + action["dead"] + action["unknown"] == 4
            and action["me"] + action["friends"] == action["safe"],
            "unsettled identities",
        )
        outcomes[name] = Counter(
            {
                k: action[k]
                for k in (
                    *SCORES,
                    "start",
                    "chance",
                    "success",
                    "passed",
                    "try",
                    "newUsers",
                )
            }
        )
        # Both policies start with the same witnessed pickup. The grip ledger
        # begins later, so it does not itself contain the acquisition flag.
        outcomes[name]["acquired"] = origin["acquired"]
        outcomes[name]["planned"] = origin["changed"]
    return outcomes


def change(a, b):
    return Counter(
        won=int(b["finish"] > a["finish"]),
        lost=int(a["finish"] > b["finish"]),
        riskWin=int(b["finish"] > a["finish"] and b["dead"] > a["dead"]),
        trade=int(b["finish"] > a["finish"] and b["safe"] < a["safe"]),
        more=int(b["safe"] > a["safe"]),
        less=int(b["safe"] < a["safe"]),
        helped=int(dominates(b, a)),
        hurt=int(dominates(a, b)),
        betterDeath=int(b["dead"] < a["dead"]),
        worseDeath=int(b["dead"] > a["dead"]),
    )


def collect(folder):
    sums = defaultdict(Counter)
    checks = defaultdict(Counter)
    cards = {}
    with lzma.open(folder / TAPE) as archive:
        for j, (raw, case) in enumerate(zip(archive, test.roster(), strict=True)):
            seed, seat, seats = json.loads(raw)
            require(
                case[0] == seed
                and seat == case[1].index(0)
                and [v[0] for v in seats] == list(test.NAMES),
                "mismatched team",
            )
            for name, i, h, packs, groups in seats:
                require(
                    cards.setdefault(name, i) == i
                    and len(packs) == 4
                    and [v[0] for v in groups] == list(OLD.GRIDS),
                    "missing loadout",
                )
                for grid, variants in groups:
                    for job in OLD.JOBS:
                        attempts = score(variants, seed, seat, job)
                        for batch in ("all", "a" if j < 286 else "b"):
                            key = name, grid, job, batch
                            for plan, summary in attempts.items():
                                sums[*key, plan].update(summary)
                            for old, new in MATCHES:
                                checks[*key, old, new].update(
                                    change(attempts[old], attempts[new])
                                )
    require(
        len(cards) == len(set(cards.values())) == 14 and cards["Ref"] == 0,
        "wrong indices",
    )
    return sums, checks


def tables(folder, initial):
    sums, checks = collect(folder)
    metrics = []
    movements = []
    groups = defaultdict(Counter)
    pairs = []
    for key in product(test.NAMES, OLD.GRIDS, OLD.JOBS, ("a", "b", "all")):
        name, grid, job, batch = key
        n = 572 if batch == "all" else 286
        records = {plan: sums[*key, plan] for plan in PLANS}
        refs = {plan: sums["Ref", *key[1:], plan] for plan in PLANS}
        info = {
            "name": name,
            "grid": grid,
            "task": job,
            "batch": batch,
            "n": n,
            "rankEligible": False,
        }
        for plan, v in records.items():
            require(
                v["start"] == n
                and 4 * n == v["safe"] + v["dead"] + v["unknown"]
                and v["safe"] == v["me"] + v["friends"]
                and v["finish"] <= v["acquired"]
                and v["success"] <= v["chance"] <= v["acquired"]
                and (plan in ("hold", "share") or not v["planned"]),
                "nonconserving outcome",
            )
            front = not any(dominates(t, v) for t in records.values())
            metrics.append(
                {
                    **info,
                    "plan": plan,
                    **dict(v),
                    "front": int(front),
                    "net": F(v["finish"] - refs[plan]["finish"], n),
                }
            )
        for old, new in MATCHES:
            pre, nxt = records[old], records[new]
            r0, r1 = refs[old], refs[new]
            delta = checks[*key, old, new]
            require(
                delta["won"] - delta["lost"] == nxt["finish"] - pre["finish"]
                and 0 <= delta["riskWin"] <= delta["won"]
                and delta["hurt"] + delta["helped"] <= n,
                "lost cases",
            )
            movements.append(
                {
                    **info,
                    "before": old,
                    "after": new,
                    **dict(delta),
                    **{k: nxt[k] - pre[k] for k in SCORES},
                    "reference": r1["finish"] - r0["finish"],
                    "difference": nxt["finish"]
                    - pre["finish"]
                    - r1["finish"]
                    + r0["finish"],
                    "dominates": int(dominates(nxt, pre)),
                }
            )
            if name == "Ref":
                continue
            for metric in ("finish", "safe"):
                scope = f"13/independent/{grid}/{job}/{batch}/{old}-{new}/{metric}"
                z = ledger.flow(
                    scope,
                    name,
                    "base",
                    old + "-" + new,
                    metric,
                    "Ref",
                    (pre, nxt, r0, r1),
                    lambda row, metric=metric, n=n: contribution(row, metric, n),
                )
                groups[scope][z["known"]] += 1
                pairs.append(z)
    earlier = data(initial / "history.csv")
    require(
        len(earlier) == 1770
        and len(groups) == 120
        and len(pairs) == 1560
        and not set(groups) & {t["scope"] for t in earlier},
        "missing earlier comparisons",
    )
    history = earlier + [
        dict(scope=k, n=sum(t.values()), **{p: t[p] for p in ledger.LABELS})
        for k, t in sorted(groups.items())
    ]
    return metrics, movements, history, pairs


def meta(folder, initial):
    return {
        "rankEligible": False,
        "code": sha(Path(__file__).read_bytes()),
        "runner": test.stamp(),
        "previous": sha((initial / "evidence.json").read_bytes()),
        "source": sha((folder / TAPE).read_bytes()),
    }


def produce(src, out, initial):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(test.stamp()),
        "inputs",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as file:
        for j in range(572):
            file.write((src / f"{j}.json").read_bytes() + b"\n")
    manifest = [
        save(out, k, t) for k, t in zip(FILES, tables(out, initial), strict=True)
    ]
    (out / "evidence.json").write_bytes(
        encode(meta(out, initial) | {"files": manifest}) + b"\n"
    )
    print(manifest)


def verify(folder=PUBLIC, initial=study.PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    manifest = info.pop("files")
    require(encode(meta(folder, initial)) == encode(info), "different version")
    for (file, n, h), key, v in zip(
        manifest, FILES, tables(folder, initial), strict=True
    ):
        require(
            file == key + ".csv"
            and n == len(v)
            and h == sha((folder / file).read_bytes())
            and data(folder / file) == [{k: str(z) for k, z in t.items()} for t in v],
            "changed output",
        )
    return [v[1] for v in manifest]


if __name__ == "__main__":
    if len(sys.argv) == 4:
        produce(*map(Path, sys.argv[1:]))
    else:
        print(verify())
