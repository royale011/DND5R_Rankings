"""Conserve every start and its family mass across the three observations."""

import gzip
import json
import os
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from bell_ledger import reconcile
from history_forms import BASE, LIFE

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

root = Path(os.environ["PHASE"])


def data(path):
    return json.loads((root / path).read_bytes())


def rows(path, j):
    return json.loads(gzip.decompress((root / path / f"{j}.gz").read_bytes()))


def bits(vals):
    return {k: str(v) for k, v in sorted(vals.items())}


def visit(z):
    mid = z["window"]
    e = z["report"]
    moves = mid["turns"]
    knocked = any(
        len(a) == 8
        and a[1] == "Neverember"
        and a[2] in ("orb", "blade")
        and isinstance(a[3], str)
        and a[6] == 0
        for a in moves
    )
    onset = any(
        a["kind"] == "injury" and a["hp"] == 0 and a["before"] > 0 for a in z["seen"]
    )
    helped = any(a[2] == "restored" and a[4] == 0 < a[6] for a in moves)
    spoke = any(a["kind"] == "review-at-turn" for a in z["seen"])
    went = any(a[4] == "grand" for a in mid["spells"])
    other = any(a[4] == "wish" for a in mid["spells"])
    return dict(
        balconyKO=knocked,
        balconySaved=helped,
        everKO=knocked or onset,
        held=(False if z["id"] == "Ref" else bool(z["final"]["Bard"]["di"])),
        observedNewTurn=spoke,
        opportunity=bool(mid.get("window")),
        greater=went,
        companionWish=other,
        entered=e["entered"],
        ended=e["won"],
        noParty=e["stop"] == "no-acting-party",
        horizon=e["stop"] == "round-budget",
        notCleared=e["stop"] == "balcony-unresolved",
    )


def summarize():
    labels = ["chapter-proof", "chapter-react", "chapter-window"]
    account = data("permissions.json")["cards"]
    weights = {
        ("Ref" if i["name"] == "Ref" else i["id"]): (i["name"], F(i["portion"]))
        for i in account
    }
    baseline = {k: data(k + "-audit.json") for k in labels}
    present = defaultdict(Counter)
    paired = defaultdict(Counter)
    cert = defaultdict(list)
    samples = defaultdict(set)
    total = Counter()
    for j in range(144):
        block = [rows(k, j) for k in labels]
        points = defaultdict(Counter)
        for old, report, last in zip(*block, strict=True):
            key = last["id"]
            role, portion = weights[key]
            delay = last["tags"]["behind"]
            code = role, delay
            require(
                all(
                    i["tags"] == last["tags"]
                    and i["report"]["q"]["seed"] == last["report"]["q"]["seed"]
                    and i["id"] == key
                    for i in (old, report)
                ),
                "identity changed",
            )
            require(report["window"] == last["window"], "premature change")
            for label, z in zip(labels, (old, report, last), strict=True):
                cert[label].append([j, (role, delay, key), digest(z)])
            final = visit(last)
            k = last["report"]
            require(
                sum(final[f] for f in ("ended", "noParty", "notCleared", "horizon"))
                == 1,
                "unknown disposition",
            )
            terms = points[code]
            terms["mass"] += portion
            for field, flag in final.items():
                terms[field] += int(flag) * portion
            for lab, z in [("prior", old), ("report", report)]:
                earlier = z["report"]["won"]
                terms[lab + "End"] += int(earlier) * portion
                terms[lab + "Gain"] += int(k["won"] and not earlier) * portion
                terms[lab + "Loss"] += int(not k["won"] and earlier) * portion
                if earlier != k["won"]:
                    samples[lab].add(j)
            total["window"] += 1
            total["restoredVsReport"] += int(k["won"] and not report["report"]["won"])
            total["lostVsReport"] += int(not k["won"] and report["report"]["won"])
            if report["report"]["won"] != k["won"]:
                require(final["observedNewTurn"], "change before evidence")
            if not final["observedNewTurn"]:
                require(last == report, "unrelated change")
            else:
                n = next(
                    i
                    for i, r in enumerate(last["seen"])
                    if r["kind"] == "review-at-turn"
                )
                require(report["seen"][:n] == last["seen"][:n], "changed prefix")
            stats = reconcile(last)
            require(stats["knownRepeat"] == 0, "repeated before a turn")
            terms["openingsWithPreserve"] += portion * int(stats["preserveActions"] > 0)
            terms["openingsWithGain"] += portion * int(stats["preserveGain"] > 0)
            terms["openingsWithRecovery"] += portion * int(
                stats["preserveRecoveries"] > 0
            )
            for f, t in stats.items():
                terms[f] += portion * t
        for k, s in points.items():
            require(s["mass"] == 1, "missing profile")
            for wave in ("all", 1 + j // 72):
                present[k + (wave,)].update(s)
        for d in (0, 1):
            x = points[LIFE, d]
            for label, y in [
                ("reference", points["Ref", 0]),
                ("cleric", points[BASE, d]),
                ("cooling", points[LIFE, 1]),
            ]:
                if d == 1 and label == "cooling":
                    continue
                for f in ("entered", "ended", "balconyKO", "everKO"):
                    a = paired[d, label, f]
                    gap = x[f] - y[f]
                    a["ahead"] += max(F(), gap)
                    a["behind"] += max(F(), -gap)
                    a["difference"] += gap
                    a["differentOpenings"] += int(bool(gap))
                    if gap:
                        samples[str(d) + label + f].add(j)
    for label, z in baseline.items():
        require(digest(cert[label]) == z["trace"], "unmatched replay evidence")
    result = dict(
        eligible=False,
        observations=total,
        sources={v: c["trace"] for v, c in baseline.items()},
        paired=[[*k, bits(v)] for k, v in paired.items()],
        totals=[[*k, bits(v)] for k, v in present.items()],
        examples={k: sorted(s) for k, s in samples.items()},
    )
    for (k, delay, w), v in present.items():
        if w == "all":
            print(
                k,
                delay,
                *(
                    float(v[t])
                    for t in (
                        "entered",
                        "ended",
                        "priorGain",
                        "priorLoss",
                        "reportGain",
                        "reportLoss",
                        "greater",
                        "held",
                        "observedNewTurn",
                        "preserveChosen",
                        "preserveGain",
                    )
                ),
            )
    (root / "cases-paired.json").write_bytes(encode(result))
    print(digest(result), total)


if __name__ == "__main__":
    summarize()
