"""Trace corrected learn/book decisions over actual progression. No inferred slots or scores."""

import argparse
import csv
import json
from pathlib import Path

from . import college_spells as college
from . import course_party as crew
from . import inputs
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .source_access import stamp
from .validation import digest, encode

PUBLISHED = ROOT / "docs/work-notes/adventure-policy-evidence/harbor-20261214"
EYE, DOOR = "Arcane Eye", "Dimension Door"


def inspect(key, level):
    first = inputs.produce(key, level)
    updated = college.produce(key, level)
    require(
        stamp(inputs.produce(key, level)) == stamp(first), "legacy cache contamination"
    )
    evidence = updated["college"]
    lane = college.grants(key, level)
    require(
        evidence["grants"] == lane and not evidence["rankEligible"],
        "different projection",
    )
    require(
        len(first["profiles"]) == len(updated["profiles"]),
        "candidate allocation changed",
    )
    results = []
    for i, (previous, new) in enumerate(
        zip(first["profiles"], updated["profiles"], strict=True)
    ):
        require(previous["weight"] == new["weight"], "weight changed")
        for j, (a, b) in enumerate(
            zip(previous["alternatives"], new["alternatives"], strict=True)
        ):
            require(
                all(
                    a.get(k) == b.get(k)
                    for k in (
                        "level",
                        "cls",
                        "short",
                        "hp",
                        "stat",
                        "slots",
                        "skills",
                        "gear",
                        "mode",
                        "prepCapacity",
                        "free",
                        "arcanum",
                    )
                ),
                "unrelated feature or payment changed",
            )
            added = set(lane["cantrip"] + lane["always"] + lane["learned"])
            require(added <= set(b["known"]), "omitted learned spell")
            if lane["book"]:
                require(
                    set(lane["book"]) <= set(b["longBook"]) | set(b["releasable"]),
                    "lost a book entry",
                )
                if level >= 5:
                    require(
                        set(lane["book"]) <= set(b["shortBook"]) | set(b["releasable"]),
                        "lost a study choice",
                    )
                require(
                    not (
                        set(lane["book"])
                        & (
                            set(b["known"])
                            - set(b["releasable"])
                            - set(b["free"])
                            - set(b.get("mastery", []))
                        )
                    ),
                    "automatic preparation from book",
                )
            if "Quandrix" in key and level >= 7 and EYE in b["known"]:
                require(
                    EYE in b["releasable"] or EYE in b["free"], "unpaid Lorehold spell"
                )
            before, after = (set(x["known"]) for x in (a, b))
            results.append(
                {
                    "family": i,
                    "alternative": j,
                    "weight": new["weight"],
                    "before": stamp(a),
                    "after": stamp(b),
                    "remove": sorted(before - after),
                    "add": sorted(after - before),
                    "bookAdd": sorted(set(b["longBook"]) - set(a["longBook"])),
                    "eye": EYE in after,
                    "door": DOOR in after,
                    "short": EYE in b["shortBook"],
                    "slots": sum(b["slots"][3:]),
                }
            )
    return {
        "identity": key,
        "level": level,
        "prior": stamp(first),
        "candidate": stamp(updated),
        "choices": digest(evidence["choices"]),
        "grants": lane,
        "profiles": results,
    }


def scan(cards):
    rows, missing = crew.selection(cards)
    all_cards = list(
        map(json.loads, (cards / "10/cards.jsonl").read_bytes().splitlines())
    )
    entries = [x for x in all_cards if x["key"] != "Ref"]
    publication = json.loads(
        (ROOT / "data/strength/formal-publication.json").read_bytes()
    )["verified_files"]
    old = ROOT / "docs/work-notes/published-coverage/identities.csv"
    with old.open(encoding="utf-8-sig") as src:
        caps = {r["身份"]: int(r["截止级"]) for r in csv.DictReader(src)}
    unavailable = sorted(set(publication) - {x["key"] for x in entries})
    require(
        len(publication) == 574
        and len(unavailable) == 4
        and all(caps[k] == 5 for k in unavailable),
        "changed admissible levels",
    )
    proof = [inspect(k, lv) for k in sorted(college.TARGETS) for lv in range(3, 21)]
    updated = {
        (v["identity"], item["family"], item["alternative"]): item
        for v in proof
        if v["level"] == 10
        for item in v["profiles"]
    }
    admitted = {r["key"] for r in rows.values()}
    exposure = []
    for entry in entries:
        key = entry["key"]
        p = entry["profile"]
        index = key, entry["f"], entry["a"]
        original = {
            "eye": EYE in p["known"],
            "door": DOOR in p["known"],
            "short": EYE in p["shortBook"],
            "slots": sum(p["slots"][3:]),
        }
        fixed = updated.pop(index, None)
        if fixed:
            require(
                fixed["before"] == entry["digest"]
                and fixed["weight"] == entry["weight"],
                "different original opening",
            )
        chosen = fixed or original
        exposure.append(
            [
                key,
                entry["variant"],
                entry["f"],
                entry["a"],
                int(key in admitted),
                int(fixed is not None),
                int(original["eye"]),
                int(chosen["eye"]),
                int(chosen["short"]),
                int(chosen["door"]),
                chosen["slots"],
            ]
        )
    require(
        not updated and len(exposure) == len(rows) + len(missing), "incomplete screen"
    )
    return proof, exposure, unavailable


COLUMNS = [
    "key",
    "variant",
    "family",
    "alternative",
    "inEngine",
    "corrected",
    "oldEye",
    "eye",
    "shortListEye",
    "door",
    "slotsAtLeast4",
]


def summarize(proof, rows, unavailable):
    require(
        [(x["identity"], x["level"]) for x in proof]
        == [(k, n) for k in sorted(college.TARGETS) for n in range(3, 21)],
        "wrong progression",
    )
    require(
        all(x["grants"] == college.grants(x["identity"], x["level"]) for x in proof),
        "unverified grants",
    )
    require(
        len(rows) == len({tuple(r[:4]) for r in rows}) == 3424
        and len({r[0] for r in rows}) == 570
        and len({tuple(r[:2]) for r in rows}) == 571,
        "incomplete screen",
    )
    wait = [r for r in rows if not r[4]]
    old = [r for r in wait if r[6] and r[9]]
    both = [r for r in wait if r[7] and r[9]]
    enough = [r for r in both if r[10] >= 3]

    def count(block):
        return {"selections": len(block), "identities": len({r[0] for r in block})}

    return {
        "rankEligible": False,
        "source": college.HASH,
        "originalLevel10": crew.CARDS,
        "remaining": count(wait),
        "before": count(old),
        "after": count(both),
        "withThreeSlots": count(enough),
        "newBooks": count([r for r in wait if r[8] and r[9] and not r[7]]),
        "unavailable": unavailable,
        "rows": digest(rows),
        "grants": digest(proof),
        "programs": {
            f: sha((HERE / f).read_bytes())
            for f in ("college_spells.py", "college_audit.py")
        },
        "checkedLevels": len(proof),
        "touched": sum(x["before"] != x["after"] for r in proof for x in r["profiles"]),
    }


def generate(cards, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "external output required",
    )
    values, exposure, skipped = scan(cards)
    result = summarize(values, exposure, skipped)
    write(out / "college.jsonl", b"".join(encode(x) + b"\n" for x in values))
    write(out / "screen.csv", table([COLUMNS, *exposure]))
    write(out / "screen.json", encode(result))
    return result


def verify(folder=PUBLISHED):
    result = json.loads((folder / "screen.json").read_bytes())
    data = list(map(json.loads, (folder / "college.jsonl").read_bytes().splitlines()))
    with (folder / "screen.csv").open(encoding="utf-8-sig") as text:
        sheet = csv.reader(text)
        require(next(sheet) == COLUMNS, "wrong sheet")
        rows = [[*r[:2], *map(int, r[2:])] for r in sheet]
    require(
        result == summarize(data, rows, result["unavailable"]),
        "changed source receipts",
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    print(generate(*a.generate) if a.generate else verify())
