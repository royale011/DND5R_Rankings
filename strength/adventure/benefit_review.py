"""Append matched changes to the last ledger. Keep reference types and unresolved endpoints visible."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.validation import encode

BASE = ROOT / "docs/work-notes"
PUBLIC = BASE / "paired-changes-20261226"
FILES = {
    "past": "stages-20261225/history.csv",
    "mine": "mine-groups-20261226/routes.csv.gz",
    "rogue": "rogue-confirm-20261226/observed.csv",
    "fort": "second-road-20261226/seats.csv",
    "early": "friendly-20261225/summary.csv",
    "exit": "conditional-return-20261226/intervals.csv",
    "original": "style-check-20261226/outcomes.csv",
    "farmer": "common-origin-20261226/outcomes.csv",
}


def history():
    old = data(BASE / FILES["past"])
    require(
        len(old) == len({r["scope"] for r in old}) == 1227
        and all(int(r["n"]) == sum(int(r[k]) for k in LABELS) for r in old),
        "incomplete earlier ledger",
    )
    return old


def contrast(before, after, baseline, later):
    # Each endpoint is a confirmed value and a separate possible ceiling.
    a, b, c, d = [(F(v), F(u)) for v, u in (before, after, baseline, later)]
    require(all(0 <= v <= u for v, u in (a, b, c, d)), "invalid amount")
    left, right = b[0] - a[0], d[0] - c[0]
    checked = classify((left, left), (right, right))
    bounds = classify((b[0] - a[1], b[1] - a[0]), (d[0] - c[1], d[1] - c[0]))
    require(bounds == "open" or bounds == checked, "false precision")
    return {
        "own": a[0],
        "after": b[0],
        "control": c[0],
        "later": d[0],
        "change": left,
        "referenceChange": right,
        "netChange": left - right,
        "known": checked,
        "bounds": bounds,
        "rankEligible": False,
    }


def flow(scope, name, variant, panel, metric, ref, data_, read):
    a, b, c, d = map(read, data_)
    return {
        "scope": scope,
        "identity": name,
        "variant": variant,
        "profile": panel,
        "measure": metric,
        "comparison": ref,
        **contrast(a, b, c, d),
    }


def mine():
    table = data(BASE / FILES["mine"])
    ref = {
        (z["mode"], z["case"], z["team"]): z
        for z in table
        if z["role"] == "replacement"
    }
    require(len(table) == 20376 and len(ref) == 36, "wrong roster")
    for z in table:
        if z["role"] == "replacement":
            continue
        key = z["mode"], z["case"], z["team"]
        q = ref[key]
        for before, after, label in (
            ("take", "pass", "change"),
            ("direct", "early", "proofChange"),
            ("pass", "follow", "recoveredPage"),
            ("early", "verified", "support"),
        ):
            # Conditional probabilities in the declared window, not the final
            # fate of the mission if a further investigation remains possible.
            k = "/".join(("7", "gold", *key, before, after))
            test = flow(
                k,
                z["identity"],
                z["variant"],
                z["profile"],
                "pick" if before in ("take", "pass") else "detained",
                "Ref",
                (z[before], z[after], q[before], q[after]),
                lambda v: (v, v),
            )
            require(
                test["known"] == z[label]
                and test["known"] == test["bounds"]
                and test["netChange"] == F(z[after + "Net"]) - F(z[before + "Net"]),
                "wrong window or control",
            )
            yield test


def unique(source, keys, keep=lambda x: True):
    out = {}
    for r in data(BASE / FILES[source]):
        if keep(r):
            k = tuple(r[v] for v in keys.split())
            require(k not in out, "duplicate comparison")
            out[k] = r
    return out


def event(r):
    size = int(r["denominator"])
    return F(int(r["lower"]), size), F(int(r["upper"]), size)


def weapons():
    for label in ("original", "farmer"):
        index = unique(
            label,
            "grid job style name",
            lambda z: (
                z["batch"] == "all"
                and z["repeat"] == ("8" if z["job"] == "road" else "1")
            ),
        )
        require(len(index) == 78, "different setup")
        for g, phase, style, name in index:
            if style != "archer" or name == "fighter":
                continue
            # A regular Fighter rather than a non-class replacement.
            four = [
                index[g, phase, m, k]
                for k in (name, "fighter")
                for m in ("archer", "front")
            ]
            yield flow(
                f"13/fighter/{label}/{g}/{phase}",
                name,
                "",
                "",
                "task",
                "Fighter",
                four,
                event,
            )
    table = unique("rogue", "grid task plan subject", lambda z: z["batch"] == "all")
    require(len(table) == 36, "missing holdout")
    for g, task, plan, name in table:
        if name == "rogue" or plan == "aim":
            continue
        four = [table[g, task, m, k] for k in ("swash", "rogue") for m in ("aim", plan)]
        yield flow(
            f"13/sword/{g}/{task}/{plan}", name, "", "", "task", "Rogue", four, event
        )
        for item in ("selfSafe", "friends", "dead", "open"):

            def read(z, item=item):
                n = F(int(z[item]), int(z["n"]) * (8 if z["task"] == "road" else 1))
                return n, n

            yield flow(
                f"13/sword/{g}/{task}/{plan}/{item}",
                name,
                "",
                "",
                item,
                "Rogue",
                four,
                read,
            )


def other():
    w = unique("early", "mode rule feature", lambda z: z["block"] == "all")
    require(len(w) == 32, "same 32 approaches")
    for g, rule, subject in w:
        if rule == "spare" or subject == "plain":
            continue
        before = "spare" if rule == "risk" else "risk"
        obs = [w[g, m, k] for k in (subject, "plain") for m in (before, rule)]
        yield flow(
            f"2E/casting/{g}/{before}/{rule}",
            subject,
            "",
            "",
            "delivery",
            "plain",
            obs,
            lambda z: (F(int(z["full"]), int(z["n"])), 1),
        )
    f = unique("fort", "grid arm index")
    require(len(f) == 246, "missing return")
    for g, tag, i in f:
        if tag == "once" or i == "0":
            continue
        obs = [f[g, t, k] for k in (i, "0") for t in ("once", tag)]
        require(
            all(int(v["original"]) == 572 for v in obs)
            and obs[0]["identity"] == obs[1]["identity"],
            "mixed cohort",
        )
        yield flow(
            f"13/return/{g}/once/{tag}",
            obs[0]["identity"],
            i,
            "",
            "additional",
            "Ref",
            obs,
            lambda z: (F(int(z["handoff"]), 8 * 572), 1),
        )
    c = unique(
        "exit", "input style grid exit condition name", lambda r: r["batch"] == "all"
    )
    require(len(c) == 192, "incomplete return")
    for kit, style, g, job, condition, name in c:
        if condition != "lit" or kit == "farmer" and style == "front":
            continue
        a, b = [c[kit, style, g, job, option, name] for option in ("prior", "lit")]
        obs = [
            F(int(r[key]), int(r["starts"]))
            for key in ("confirmed", "reserveConfirmed")
            for r in (a, b)
        ]
        require(
            obs[0] - obs[2] == F(a["deliveryKnown"])
            and obs[1] - obs[3] == F(b["deliveryKnown"]),
            "not with a common reserve",
        )
        yield flow(
            f"13/reentry/{kit}/{style}/{g}/{job}",
            name,
            "",
            "",
            "delivery",
            "Ref",
            obs,
            lambda v: (v, 1),
        )


def compute():
    old = history()
    groups = defaultdict(Counter)
    flags = []
    checks = []
    seen = set()
    for source in (mine, weapons, other):
        for row in source():
            key = row["scope"]
            item = (key, row["identity"], row["variant"])
            require(item not in seen, "double comparison")
            seen.add(item)
            groups[key][row["known"]] += 1
            if row["known"].startswith("opposite"):
                flags.append(row)
            if source != mine:
                checks.append(row)
    current = [
        dict(scope=k, n=sum(counts.values()), **{v: counts[v] for v in LABELS})
        for k, counts in sorted(groups.items())
    ]
    require(
        not ({q["scope"] for q in old} & set(groups))
        and sum(x["opposite-up"] + x["opposite-down"] for x in current) == len(flags),
        "unmatched cases",
    )
    return {"history": old + current, "opposites": flags, "further": checks}


def meta():
    return {
        "code": sha(Path(__file__).read_bytes()),
        "sources": {path: sha((BASE / path).read_bytes()) for path in FILES.values()},
        "rankEligible": False,
    }


def review(out=PUBLIC, write=False):
    if write:
        require(
            not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
            "external",
        )
        out.mkdir()
        tables = [
            save(out, k, rows, compress=k == "opposites")
            for k, rows in compute().items()
        ]
        (out / "evidence.json").write_bytes(encode(meta() | {"tables": tables}) + b"\n")
    info = json.loads((out / "evidence.json").read_bytes())
    receipts = info.pop("tables")
    require(meta() == info, "inputs")
    for (k, records), (p, n, h) in zip(compute().items(), receipts, strict=True):
        require(
            p == k + (".csv.gz" if k == "opposites" else ".csv")
            and len(records) == n
            and sha((out / p).read_bytes()) == h
            and data(out / p)
            == [{a: str(b) for a, b in row.items()} for row in records],
            "changed comparison",
        )
    return {k: n for k, n, _ in receipts}


if __name__ == "__main__":
    print(review(Path(sys.argv[1]), True) if len(sys.argv) > 1 else review())
