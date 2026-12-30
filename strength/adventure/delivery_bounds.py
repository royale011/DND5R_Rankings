"""Store conditional returns without treating every other unconfirmed handoff as lost."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import (
    assignment_entry,
    origin_results,
    rod_shares,
    style_report,
)
from strength.adventure import blast_review as blast
from strength.adventure import repeated_scoring as score
from strength.adventure import rotation_scoring as rotation
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/conditional-return-20261226"
OPEN = "unresolved"
VERIFIED = "ground-verified"
NONE = "no-access-evidence"
CONDITIONS = ("prior", "lit")
GROUPS = style_report.GROUPS
ROLES = style_report.read.ROLES
PACKS = rod_shares.ENVS
MEASURES = rod_shares.REVIEWS


def value(case, policy, receipt):
    """Different assumptions have separate cells. No implicit default or assigned frequency."""
    initial, taken, outcome, delivered, followup = case
    require(
        policy in CONDITIONS
        and followup in (VERIFIED, OPEN, NONE)
        and all(type(x) is int and x in (0, 1) for x in case[:4])
        and delivered <= outcome <= taken <= initial
        and (followup == NONE or taken and not delivered),
        "mixed episodes",
    )
    grant = policy == "lit" and followup == VERIFIED
    seen = max(outcome, int(grant))
    done = max(delivered, int(grant))
    # The upper bound remains broad until the separate continuation has been closed.
    return tuple(
        score.Leaf(receipt + "/" + k, amount, F(1))
        for k, amount in zip(
            MEASURES, rod_shares.part(F(taken), F(seen), F(done), 1), strict=True
        )
    )


def starts():
    ordered = tuple(rotation.Start(*z) for z in blast.run.rod.trial.cases())
    rotation.Rotation((ordered[:286], ordered[286:]))
    with (
        lzma.open(style_report.PUBLIC / style_report.read.TAPE) as primary,
        lzma.open(origin_results.PUBLIC / origin_results.TAPE) as extra,
        lzma.open(blast.PUBLIC / blast.TAPE) as final,
    ):
        for j, (start, a, b, c) in enumerate(
            zip(ordered, primary, extra, final, strict=True)
        ):
            seed, activity = json.loads(c)
            require(seed == start.seed, "new opening")
            already = {}
            for label, role, tag, g, arms in activity:
                for mode, pin, mask, entry, post, (falls, dropped), solo in arms:
                    k = label, role, tag, g, mode
                    require(k not in already, "duplicated outcome")
                    status = NONE
                    if post is not None:
                        require(
                            solo is None
                            and post[8]["delivered"] == 1
                            and post[9][4]
                            and post[5] in post[7]
                            and post[6] in post[7],
                            "missing actual gate access",
                        )
                        status = VERIFIED
                    else:
                        _, p, q, loose, crew = entry
                        upper = max(crew[p][6][2], (loose or crew[q][6])[2]) == 85
                        if upper:
                            status = OPEN
                    already[k] = (pin, status)
            for label, source in zip(PACKS, (a, b), strict=True):
                repeated, seat, panels = json.loads(source)
                require(
                    seed == repeated and start.order.index(0) == seat, "mixed roster"
                )
                for role, name, _, _, trials in panels:
                    for g, _, paths, _, _, seals in trials:
                        for mode, pin, observed in zip(
                            ("same", "fast"),
                            seals,
                            assignment_entry.outcomes(paths),
                            strict=True,
                        ):
                            k = label, role, name, g, mode
                            prev, state = already.pop(k, (pin[1], NONE))
                            require(prev == pin[1], "different state")
                            flags = tuple(
                                observed[x]
                                for x in ("engine", "acquired", "pieceOut", "delivered")
                            )
                            yield j, start, k, (*flags, state)
            require(not already, "extra continuation")


def study():
    tally = defaultdict(Counter)
    design = score.Design(())
    for j, start, k, record in starts():
        key = "/".join([str(start.seed), *k])
        for which in CONDITIONS:
            receipts = value(record, which, key)
            delta = int(which == "lit" and record[-1] == VERIFIED)
            t = Counter(
                n=1,
                upper=int(record[-1] == OPEN),
                confirmed=record[3] + delta,
                help=delta,
                open=1 - record[3] - delta,
            )
            for target, leaf in zip(MEASURES, receipts, strict=True):
                lo, hi = design.collapse(leaf)
                require(
                    not leaf.rank_eligible and (record[-1] != OPEN or lo < hi),
                    "not closed",
                )
                t[target] = lo
                t[target + "Max"] = hi
            for part in ("all", "a" if j < 286 else "b"):
                tally[*k, part, which].update(t)
    return tally


def compute():
    t = study()
    old = {
        (x["input"], x["name"], x["grid"], x["exit"], x["batch"], x["style"]): x
        for x in data(rod_shares.PUBLIC / "seats.csv")
        if x["method"] == "prior" and x["style"] != "mean"
    }
    records = []
    for k, prior in sorted(old.items()):
        title, tag, g, m, batch, style = k
        who = title if style == "archer" else "original"
        for cond in CONDITIONS:
            ref = t["original", "reserve", "off", g, m, batch, cond]
            result = t[who, style, tag, g, m, batch, cond]
            n = result["n"]
            require(
                ref["n"] == n == (572 if batch == "all" else 286)
                and result["confirmed"] + result["open"] == n
                and result["upper"] <= result["open"],
                "omitted ending",
            )
            row = {
                "input": title,
                "name": tag,
                "grid": g,
                "exit": m,
                "batch": batch,
                "style": style,
                "condition": cond,
                "starts": n,
                "confirmed": result["confirmed"],
                "added": result["help"],
                "open": result["open"],
                "upperRoom": result["upper"],
                "reserveConfirmed": ref["confirmed"],
                "reserveAdded": ref["help"],
                "reserveOpen": ref["open"],
                "reserveUpperRoom": ref["upper"],
            }
            for item in MEASURES:
                a, b = result[item] / n, ref[item] / n
                low = a - ref[item + "Max"] / n
                high = result[item + "Max"] / n - b
                require(low <= a - b <= high, "invalid endpoints")
                row[item + "Known"] = a - b
                row[item + "Low"] = low
                row[item + "High"] = high
                no = t[who, style, tag, g, m, batch, "prior"][item]
                reserve = t["original", "reserve", "off", g, m, batch, "prior"][item]
                row[item + "TwoTasks"] = F(prior[item]) + (
                    (result[item] - no) - (ref[item] - reserve)
                ) / (2 * n)
            row.update(rankEligible=False)
            records.append(row)
    integrity = {
        (x["input"], x["name"], x["grid"], x["exit"]): F(x["conditional"])
        for x in data(blast.PUBLIC / "sensitivity.csv")
    }
    checks = defaultdict(list)
    for x in records:
        if x["condition"] == "lit" and x["batch"] == "all":
            checks[tuple(x[k] for k in ("input", "name", "grid", "exit"))].append(
                x["removalTwoTasks"]
            )
    require(
        set(integrity) == set(checks)
        and all(len(v) == 2 and sum(v) / 2 == integrity[k] for k, v in checks.items()),
        "mismatched gate",
    )
    return records


def meta():
    return {
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
        "earlier": [
            sha((d.PUBLIC / "evidence.json").read_bytes())
            for d in (blast, rod_shares, style_report, origin_results)
        ],
    }


def publish(folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    folder.mkdir()
    record = save(folder, "intervals", compute())
    (folder / "evidence.json").write_bytes(encode(meta() | {"table": record}) + b"\n")


def verify(folder=PUBLIC):
    basis = json.loads((folder / "evidence.json").read_bytes())
    name, n, h = basis.pop("table")
    require(
        basis == meta()
        and name == "intervals.csv"
        and sha((folder / name).read_bytes()) == h,
        "changed evidence",
    )
    values = compute()
    require(
        n == len(values)
        and data(folder / name) == [{k: str(v) for k, v in x.items()} for x in values],
        "wrong bounds",
    )
    return n


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        publish(Path(sys.argv[2]))
    else:
        print(verify(*map(Path, sys.argv[1:])))
