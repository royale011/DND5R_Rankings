"""Register conditional contrasts against the same party and preserve historical scopes separately."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review, hearing_report, hearing_timeline
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.margin_review import LABELS, classify
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/speakers-20261226"
PASSAGES = [
    [
        "adventure/adventure-hotdq.json",
        "/adventureData/0/data/4/entries/5/entries/3/entries/5",
        "9e7a521031a53b069bb5ac586f80b3752935463bb5cdae62b08727f9d7c05787",
        "individual",
    ],
    [
        "adventure/adventure-jttrc.json",
        "/adventureData/0/data/7/entries/7/entries/1/entries/0",
        "c0345c550b0ca9e5e01aee453b23ac3453b3ab4aab5686a23e59ed80b71a7756",
        "multiple-possible",
    ],
    [
        "adventure/adventure-kftgv.json",
        "/adventureData/0/data/1/entries/6/entries/4/entries/4/entries/2",
        "30c258a139a6a1e1e723c814a2aaa9f5d5f38f7decd4225a160640fc2d49e232",
        "hostile",
    ],
    [
        "adventure/adventure-kftgv.json",
        "/adventureData/0/data/4/entries/8/entries/8/entries/1",
        "1efab9a20dda0dbadc18f4b4a41ec50896e6ea94532cdb6703aac3323ab015bb",
        "group",
    ],
    [
        "adventure/adventure-kftgv.json",
        "/adventureData/0/data/11/entries/8/entries/9/entries/4/entries/5/items/0/entry",
        "0de9276f77885bfbe07d7d8bea21f6c4617976619c577d201f669a2f6ff6fe9e",
        "group",
    ],
    [
        "adventure/adventure-rot.json",
        "/adventureData/0/data/7/entries/4/entries/6/entries/5",
        "bc02b788e2375857d1808166271df527da610d43b06842e2cd274097ffe3a3c1",
        "individual",
    ],
    [
        "adventure/adventure-veor.json",
        "/adventureData/0/data/5/entries/4/entries/5/entries/3",
        "00b5203b1ff8c154f7c23c138b8f20e34298aec6b570aeb096bce3c481338e0a",
        "at-least-one",
    ],
    [
        "adventure/adventure-wdmm.json",
        "/adventureData/0/data/21/entries/5/entries/24/entries/2/entries/8",
        "bf8f5aec37ca08283bea09a558679696a0699e86baae535ed3dc74745c4cddfa",
        "eligible-next",
    ],
]


def words():
    for path, ptr, expected, tag in PASSAGES:
        require(digest(read(path, ptr)) == expected, "change in comparison wording")
        yield {
            "file": path,
            "pointer": ptr,
            "hash": expected,
            "reason": tag,
            "rankEligible": False,
        }


def review():
    seen = set()
    history = data(benefit_review.PUBLIC / "history.csv")
    groups = defaultdict(Counter)
    extra = []
    flags = set()
    for r in data(hearing_report.PUBLIC / "cases.csv.gz"):
        if r["role"] == "replacement":
            continue
        for key in ("use", "more"):
            if (
                key == "use"
                and r["method"] == "checks"
                or key == "more"
                and r["voices"] == "1"
            ):
                continue
            scope = "/".join(("7", "press", r["voices"], r["method"], key))
            require(
                (r["identity"], r["variant"], scope) not in seen and r[key] in LABELS,
                "duplicate or unclassified",
            )
            groups[scope][r[key]] += 1
            seen.add((r["identity"], r["variant"], scope))
            if r[key].startswith("opposite"):
                flags.add(
                    (r["identity"], r["variant"], r["voices"], r["method"], key, r[key])
                )
    earlier = data(hearing_report.PUBLIC / "opposite.csv.gz")
    require(
        len(earlier) == len(flags)
        and flags
        == {
            tuple(
                z[k]
                for k in (
                    "identity",
                    "variant",
                    "voices",
                    "method",
                    "test",
                    "direction",
                )
            )
            for z in earlier
        },
        "missing reversal",
    )
    ledger = data(hearing_timeline.PUBLIC / "results.csv.gz")
    base = {
        (r["stage"], r["plan"], r["profile"], r["stock"], r["simbon"]): r
        for r in ledger
    }
    require(len(base) == len(ledger), "duplicated exposure")
    profiles = Counter(
        r["profile"]
        for r in data(hearing_timeline.PUBLIC / "profiles.csv")
        if r["role"] != "replacement"
    )
    for (s, plan, idx, stock, support), entry in base.items():
        for change, prev in (
            ("resource", (s, plan, idx, "0", support)),
            ("prince", (s, plan, idx, stock, "0")),
        ):
            if (
                change == "resource"
                and (stock == "0" or s == "0" and support == "1")
                or change == "prince"
                and support == "0"
            ):
                continue
            old = base[prev]
            tag = f"7/evidence/{s}/{plan}/{stock}/{support}/{change}"
            before, after, ref, last = map(
                F, (old["detained"], entry["detained"], old["ref"], entry["ref"])
            )
            a, b = after - before, last - ref
            status = classify((a, a), (b, b))
            count = profiles[idx]
            if not count:
                continue
            groups[tag][status] += count
            if status.startswith("opposite"):
                extra.append(
                    {
                        "scope": tag,
                        "profile": idx,
                        "routes": count,
                        "before": before,
                        "after": after,
                        "reference": ref,
                        "later": last,
                        "difference": a - b,
                        "direction": status,
                        "rankEligible": False,
                    }
                )
    active = [
        dict(scope=s, n=sum(c.values()), **{k: c[k] for k in LABELS})
        for s, c in sorted(groups.items())
    ]
    require(
        all(r["n"] == 565 for r in active)
        and len({r["scope"] for r in history + active}) == len(history) + len(active)
        and sum(r["opposite-up"] + r["opposite-down"] for r in active)
        == len(flags) + sum(r["routes"] for r in extra),
        "incomplete history",
    )
    return {"wording": list(words()), "history": history + active, "checks": extra}


def signature():
    return {
        "inputs": {
            str(p.relative_to(ROOT)): sha(p.read_bytes())
            for p in (
                Path(benefit_review.PUBLIC) / "history.csv",
                hearing_report.PUBLIC / "cases.csv.gz",
                hearing_report.PUBLIC / "opposite.csv.gz",
                hearing_timeline.PUBLIC / "results.csv.gz",
                hearing_timeline.PUBLIC / "profiles.csv",
            )
        },
        "program": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }


def verify(folder=PUBLIC, create=False):
    tables = review()
    if create:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        folder.mkdir()
        receipts = [
            save(folder, k, v, compress=k == "checks") for k, v in tables.items()
        ]
        (folder / "evidence.json").write_bytes(
            encode(signature() | {"tables": receipts}) + b"\n"
        )
    doc = json.loads((folder / "evidence.json").read_bytes())
    receipts = doc.pop("tables")
    require(doc == signature(), "scope")
    for (k, v), (n, total, h) in zip(tables.items(), receipts, strict=True):
        require(
            n == k + (".csv.gz" if k == "checks" else ".csv")
            and len(v) == total
            and sha((folder / n).read_bytes()) == h
            and data(folder / n)
            == [{key: str(x) for key, x in row.items()} for row in v],
            "mismatched",
        )
    return {k: len(v) for k, v in tables.items()}


if __name__ == "__main__":
    print(verify(Path(sys.argv[1]), True) if len(sys.argv) > 1 else verify())
