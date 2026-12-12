"""Count witnessed ordinary selections on original XPHB Wizard subclass sheets.

The signed prior result is never edited. A name is the unit of evidence on
one profile, not proof of a currently legal action. Three input joins are
checked independently of the newly reconstructed journals.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import field_origins, field_receipts, inputs, origin_rollup, school_growth
from .live_pilot import ROOT, encode, sha, write
from .school_growth import require
from .source_census import stamp
from .validation import digest

PRIOR = ROOT / "docs/work-notes/adventure-policy-evidence/roles-20261212/audit.json"
ACTORS = ROOT / "docs/work-notes/adventure-policy-evidence/teams-20261213/proof.json"


def audited_names(course, census, purchases):
    """Reproduce the old denominator before debating any individual name."""
    require(
        sha(PRIOR.read_bytes()) == "a769d09d9544a7b126c5a9f8bd9bcf5169469a90c32c1f5b40cb754896fb7806",
        "review different name census",
    )
    previous = json.loads(PRIOR.read_bytes())
    actual = field_receipts.summarize(census, course, purchases)
    require(encode(previous) == encode(actual), "different coverage baseline")
    existing = defaultdict(set)
    baseline = json.loads((course / "known/report.json").read_bytes())["baseline"]
    for kind in ("feat", "pact"):
        options, _ = origin_rollup.secondary(course / kind, kind, baseline)
        for key, entry in options.items():
            existing[key].update(entry["found"])
    for level in school_growth.LEVELS:
        data = (purchases / f"{level}.json").read_bytes()
        require(sha(data) == previous["proof"]["files"][str(level)], "changed purchase audit")
        for r in field_receipts.verified(json.loads(data), level):
            existing[r["key"], level, r["f"], r["a"]].update(r["found"])
    residual = {}
    groups = json.loads((course / "known/plan.json").read_bytes())["groups"]
    for group in groups.values():
        for req in group:
            record = json.loads((course / "known/cases" / (stamp(req) + ".json")).read_bytes())
            for r in record["details"]:
                key = req["identity"], req["level"], r["family"], r["alternative"]
                unbound = set(r["original"]) - set(r["located"]) - existing[key]
                if unbound:
                    require(key not in residual, "duplicated input")
                    residual[key] = (record["proof"]["input_sha256"], r["profile"], unbound)
    require(
        len(residual) == previous["totals"]["stillOpen"]
        and Counter(spell for _, _, names in residual.values() for spell in names) == previous["remaining"],
        "different unresolved names",
    )
    return residual


def snapshot(card, raw, profile, book, eligible):
    import prepare

    state = school_growth.opening(card, raw, profile, book, eligible)

    require(
        card.window == prepare.inputs.WINDOWS[0] and card.stock == prepare.inputs.PRIMARY[0],
        "different setting or prior knowledge",
    )
    return {
        "journal": digest(book),
        "sheet": card.sheet,
        "variant": card.variant,
        "mode": card.mode,
        "investment": card.invest,
        "branch": card.branch,
        **state,
    }


def resolve(row, histories, old):
    key = row["key"], row["level"], row["f"], row["a"]
    require(histories, "no original history")
    prior = old.get(key)
    if prior:
        require((row["source"], row["digest"]) == prior[:2], "foreign option")
        names = prior[2]
    else:
        names = set()
    for path in histories:
        ordinary = set(path["ordinary"])
        fixed = set(path["alwaysFromFeat"]) | set(path["fixedByClass"])
        require(
            not ordinary & fixed
            and set(path["mastery"]) <= fixed
            and set(path["byFeat"]) <= set(path["overlap"]) <= fixed
            and len(ordinary) == len(path["ordinary"]) == path["capacity"] - path["unused"]
            and len(set(path["overlap"])) == path["unused"]
            and not set(path["possibleInBook"]) & (ordinary | fixed),
            "inconsistent position evidence",
        )
    ordinary = set.intersection(*(set(v["ordinary"]) for v in histories))
    mastery = set.intersection(*(set(v["mastery"]) for v in histories))
    require(
        not ordinary & mastery and ordinary | mastery <= set(row["profile"]["known"]), "foreign known spell"
    )
    newly = names & (ordinary | mastery)
    return {
        "identity": row["key"],
        "level": row["level"],
        "family": row["f"],
        "alternative": row["a"],
        "input": row["source"],
        "profile": row["digest"],
        "historical": sorted(names),
        "located": sorted(newly),
        "byMastery": sorted(newly & mastery),
        "unresolved": sorted(names - newly),
        "histories": histories,
    }


def scan(cards):
    parent = json.loads(ACTORS.read_bytes())
    expected = {r["level"]: r["sha256"] for r in parent["levels"]}
    require(
        set(expected) == set(school_growth.LEVELS) and parent["rankingEligible"] is False,
        "different actor manifest",
    )
    for level in school_growth.LEVELS:
        blob = (cards / str(level) / "cards.jsonl").read_bytes()
        require(sha(blob) == expected[level], "wrong level options")
        yield level, list(map(json.loads, blob.splitlines()))


def counts(rows, old):
    seen = set()
    review = defaultdict(Counter)
    new, still, total = Counter(), Counter(), Counter()
    high = Counter()
    occupied = []
    for r in rows:
        k = r["identity"], r["level"], r["family"], r["alternative"]
        require(k not in seen, "duplicate recognition")
        seen.add(k)
        historical = set(r["historical"])
        if historical:
            require(k in old and old[k] == (r["input"], r["profile"], historical), "changed prior positions")
        else:
            require(k not in old, "missing historical names")
        found = set(r["located"])
        require(found <= historical and set(r["unresolved"]) == historical - found, "wrong set difference")
        new.update(found)
        require(set(r["byMastery"]) <= found, "foreign mastery")
        high.update(r["byMastery"])
        if r["unresolved"]:
            still.update(r["unresolved"])
        changes = Counter(
            options=1,
            histories=len(r["histories"]),
            prior=len(historical),
            located=len(found),
            unresolved=len(historical - found),
            cleared=int(bool(found) and found == historical),
        )
        review[k[0]].update(changes)
        total.update(changes)
        require(
            len({(tuple(h["ordinary"]), tuple(h["overlap"]), tuple(h["byFeat"])) for h in r["histories"]})
            == 1,
            "ambiguous ordinary list",
        )
        if any(h["unused"] for h in r["histories"]):
            common = set.intersection(*(set(h["possibleInBook"]) for h in r["histories"]))
            occupied.append(
                {
                    "identity": k[0],
                    "level": k[1],
                    "family": k[2],
                    "alternative": k[3],
                    "ordinary": len(r["histories"][0]["ordinary"]),
                    "overlap": r["histories"][0]["overlap"],
                    "byFeat": r["histories"][0]["byFeat"],
                    "unused": min(h["unused"] for h in r["histories"]),
                    "inBook": sorted(common),
                }
            )
    require(all(k in seen for k in old if k[0] in review), "missing previous option")
    remaining = Counter(x for k, (_, _, names) in old.items() if k not in seen for x in names)
    remaining.update(still)
    require(
        sum(remaining.values()) + sum(new.values()) == sum(len(names) for _, _, names in old.values()),
        "overlap between study and prior denominator",
    )
    return {
        "slotCount": sum(o["unused"] for o in occupied),
        "overlappingOptions": len(occupied),
        "overlappingSpells": Counter(n for o in occupied for n in o["overlap"]),
        "classes": review,
        "covered": total,
        "ordinaryNames": new - high,
        "masteryNames": high,
        "otherLanes": still,
        "remainingNames": sum(remaining.values()),
        "remainingOptions": len(old) - total["cleared"],
        "vacancies": occupied,
    }


def rollup(rows):
    """One row per identity and level, counting submitted options, not their weights."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "职业或子职",
            "等级",
            "不同配置",
            "生成记录",
            "新确认名称记录",
            "重复占用的配置",
            "普通准备空位合计",
            "火球术",
            "力场墙",
            "解除魔法",
            "通晓语言",
            "敲击术在书中且另有普通空位",
            "项目身份",
        ]
    )
    names = json.loads((ROOT / "data/strength/formal-publication.json").read_bytes())["verified_files"]
    groups = defaultdict(list)
    for r in rows:
        groups[r["identity"], r["level"]].append(r)
    for (key, level), options in sorted(groups.items()):
        slots = [r["histories"][0] for r in options]
        common = [set.intersection(*(set(h["possibleInBook"]) for h in r["histories"])) for r in options]
        overlap = Counter(n for s in slots for n in s["overlap"])
        require(
            set(overlap) <= {"Fireball", "Wall of Force", "Dispel Magic", "Comprehend Languages"},
            "review new overlap category",
        )
        writer.writerow(
            [
                names[key].removeprefix("Rankings/").removesuffix(".md").removesuffix("/README"),
                level,
                len(options),
                sum(len(r["histories"]) for r in options),
                sum(len(r["located"]) for r in options),
                sum(bool(s["unused"]) for s in slots),
                sum(s["unused"] for s in slots),
                overlap["Fireball"],
                overlap["Wall of Force"],
                overlap["Dispel Magic"],
                overlap["Comprehend Languages"],
                sum("Knock" in nameset for nameset in common),
                key,
            ]
        )
    return output.getvalue().encode("utf-8-sig")


def run(cards, census, course, purchases, out):
    inputs_on_disk = [p.resolve() for p in (cards, census, course, purchases)]
    out = out.resolve()
    require(
        not out.exists() and not any(out.is_relative_to(p) for p in [ROOT, *inputs_on_disk]),
        "use a fresh external work directory",
    )
    old = audited_names(course, census, purchases)
    rows = []
    with inputs.full_vocabulary() as modules:
        paths, evidence = school_growth.rebuild(modules)
        eligible, evidence["evocation"] = school_growth.adept_ledger(modules)
        keys = {k for k, sheet in paths}
        for level, all_rows in scan(cards):
            groups = defaultdict(list)
            for row in all_rows:
                if row["key"] in keys:
                    groups[row["key"]].append(row)
            require(set(groups) == keys and len(keys) == 9, "incomplete subclass set")
            for identity, options in sorted(groups.items()):
                fresh = field_origins.branches(modules, identity, level, False)
                for row, bodies in field_origins.bind(options, fresh):
                    witnesses = [
                        snapshot(card, raw, row["profile"], paths[identity, card.sheet], eligible)
                        for card, raw in bodies
                    ]
                    require(all(card.lv == level for card, _ in bodies), "wrong Wizard level")
                    rows.append(resolve(row, witnesses, old))
    summary = counts(rows, old)
    programs = {
        Path(v).name: sha(Path(v).read_bytes())
        for v in (
            __file__,
            school_growth.__file__,
            field_receipts.__file__,
            field_origins.__file__,
            origin_rollup.__file__,
            school_growth.feats.__file__,
            school_growth.grants.__file__,
        )
    }
    table = rollup(rows)
    summary.update(
        table=sha(table),
        prior=sha(PRIOR.read_bytes()),
        actors=sha(ACTORS.read_bytes()),
        journals=digest(evidence),
        records=digest(rows),
        programs=programs,
        originalNames=sum(len(v[2]) for v in old.values()),
        originalOptions=len(old),
        paymentAuthority=False,
        rankingEligible=False,
    )
    write(out / "positions.csv", table)
    write(out / "books.json", encode(evidence) + b"\n")
    write(out / "options.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(out / "report.json", encode(summary) + b"\n")
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("cards", "census", "course", "purchases", "out"):
        cli.add_argument("--" + name, type=Path, required=True)
    result = run(**vars(cli.parse_args()))
    print(result["covered"], result["remainingNames"], result["remainingOptions"])
