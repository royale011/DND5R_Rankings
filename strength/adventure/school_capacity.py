"""Compare the original opening with a lawful choice of Knock on its own sheet."""

import argparse
import csv
import io
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import school_receipts as audit
from .live_pilot import ROOT, sha, write
from .school_growth import LEVELS, require
from .validation import digest

ARCHIVE = ROOT / "docs/work-notes/adventure-policy-evidence/school-books-20261213"
TARGET = "Knock"


def opportunities(option, profile, journals):
    """No look-ahead: the controller does not learn any encounter from these diagnostics."""
    lv = option["level"]
    p = profile["profile"]
    require(
        (profile["level"], profile["key"], profile["f"], profile["a"], profile["source"], profile["digest"])
        == (
            lv,
            option["identity"],
            option["family"],
            option["alternative"],
            option["input"],
            option["profile"],
        ),
        "wrong parent card",
    )
    seen = set()
    for history in option["histories"]:
        book = journals[history["journal"]]
        require(
            (book["identity"], book["sheet"]) == (profile["key"], history["sheet"]),
            "different growth history",
        )
        owned = {n for r in book["journal"] if r["level"] <= lv for n in r["class"] + r["school"]}
        always = set(history["fixedByClass"]) | set(history["alwaysFromFeat"])
        chosen = set(p["releasable"]) - always
        free = book["capacity"][lv - 1] - len(chosen)
        require(
            free == history["unused"]
            and chosen == set(history["ordinary"])
            and chosen <= owned
            and set(history["possibleInBook"]) == (owned - chosen - always if free else set()),
            "different ordinary ledger",
        )
        ready = TARGET in p["known"]
        chosen_next = TARGET in owned - chosen - always
        require(
            ready == (TARGET in chosen | always)
            and (TARGET in p["longBook"]) == chosen_next
            and (TARGET in p["shortBook"]) == (chosen_next and lv >= 5),
            "wrong represented availability",
        )
        # A current empty position is not permission to fill it on a short rest.
        # Memorize Spell requires replacing one existing ordinary preparation.
        seen.add((free, ready, chosen_next and free > 0, chosen_next and bool(chosen) and lv >= 5))
    require(len(seen) == 1, "cannot merge conflicting histories")
    return seen.pop()


def aggregate(rows):
    require(rows and all(w > 0 for w, _ in rows), "invalid option weight")
    total = sum(w for w, _ in rows)
    require(abs(total - 1) < F(1, 10**8), "missing profile weight")
    return tuple(
        sum(w * v for w, v in zip((x[0] for x in rows), col, strict=True)) / total
        for col in zip(
            *[(n > 0, n, prepared, spare, swap) for _, (n, prepared, spare, swap) in rows], strict=True
        )
    )


def render(cards, archive=ARCHIVE):
    report = json.loads((archive / "report.json").read_bytes())
    books = json.loads((archive / "books.json").read_bytes())
    rows = list(map(json.loads, (archive / "options.jsonl").read_bytes().splitlines()))
    require(
        report["rankingEligible"] is False
        and report["paymentAuthority"] is False
        and digest(books) == report["journals"]
        and digest(rows) == report["records"]
        and sha(audit.ACTORS.read_bytes()) == report["actors"],
        "different edition",
    )
    journals = {r["sha256"]: r["path"] for r in books["books"]}
    require(
        len(journals) == len(books["books"]) and all(digest(v) == k for k, v in journals.items()),
        "journal drift",
    )
    pending = {(r["level"], r["identity"], r["family"], r["alternative"]): r for r in rows}
    require(len(pending) == len(rows) == report["covered"]["options"], "duplicate selection")
    groups = defaultdict(list)
    for level, profiles in audit.scan(cards):
        for p in profiles:
            if p["key"] not in report["classes"]:
                continue
            address = level, p["key"], p["f"], p["a"]
            require(address in pending and p["a"] == 0, "unmatched option or unweighted alternative")
            measures = opportunities(pending.pop(address), p, journals)
            groups[p["key"], level].append((F(str(p["weight"])), measures))
    require(
        not pending and set(groups) == {(k, i) for k in report["classes"] for i in LEVELS}, "missing group"
    )
    names = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())["verified_files"]
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "职业或子职",
            "等级",
            "配置数",
            "有普通空位的配置权重",
            "加权平均空位",
            "已备敲击术",
            "可用普通空位预选敲击术",
            "可在短休替换一道换入敲击术",
            "项目身份",
        ]
    )
    for (who, level), values in sorted(groups.items()):
        has, free, prepared, spare, swap = aggregate(values)
        writer.writerow(
            [
                names[who].removeprefix("Rankings/").removesuffix(".md").removesuffix("/README"),
                level,
                len(values),
                str(has),
                str(free),
                str(prepared),
                str(spare),
                str(swap),
                who,
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cards", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = render(args.cards)
    if args.out:
        write(args.out, data)
    else:
        require((ARCHIVE / "capacity.csv").read_bytes() == data, "changed capacity table")
        print(sha(data))
