"""Rebuild the level audit and a sensitivity panel. The bank has no publication path."""

import csv
import gzip
import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
from statistics import mean

from strength.adventure import chain_catalog, companion_levels
from strength.adventure.career_report import admitted, fighter, trial
from strength.adventure.day_bank import Day, Plan, levels
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest
from strength.storage import ROOT

HERE = Path(__file__).parent
NOTES = ROOT / "docs/work-notes"
SOURCE = NOTES / "tier-adventure-days/cards.json"
PRIOR = NOTES / "career-options-20261218"
COHORT = NOTES / "routine-preparation-20261218"
EXTRA = HERE / "candidate_days.json"
# Frozen Sick is catalogued under Darrington Press. Review this one item
# separately; do not implicitly change the earlier WotC-only search.
PILOT = {
    2: ("frozen",),
    3: ("codex",),
    4: ("rhyme", "salvage", "hollow"),
    5: ("spa",),
    6: ("axe",),
    7: ("miners", "gold"),
    8: ("shard", "memories"),
    9: ("express",),
    10: ("pangil",),
    11: ("festival",),
    12: ("nightsea", "pages"),
    13: ("dynasty", "pyarados"),
    14: ("mark",),
    15: ("scroll",),
    16: ("spire",),
    17: ("apparatus",),
    18: ("trapdoor",),
    19: ("guardians",),
    20: ("throne",),
}


def verify_extra():
    catalog = {x["id"]: x for x in chain_catalog.document("adventures.json")["adventure"]}
    rows = json.loads(EXTRA.read_bytes())
    keys = set()
    for r in rows:
        key = r["id"]
        lv = r["level"]
        book = r["book"]
        chapter = r["chapter"]
        require(
            key not in keys and all(r[k].strip() for k in ("goal", "pressure", "failure", "label")),
            "ambiguous scope",
        )
        keys.add(key)
        require(
            type(lv) is int and 1 <= lv <= 20 and type(chapter) is int and chapter >= 0, "invalid chapter"
        )
        require(
            catalog[book].get("author")
            == ("Darrington Press" if key == "frozen" and book == "FS" else "Wizards RPG Team"),
            "publisher changed",
        )
        file = "adventure/adventure-" + book.lower() + ".json"
        parent = "/adventureData/0/data/" + str(chapter)
        require(chain_catalog.read(file, parent)["name"] == r["title"], "changed adventure")
        ref, code = r["levelSource"]
        v = chain_catalog.read(file, ref)
        require(
            ref.startswith(parent + "/") and isinstance(v, str) and sha(v.encode()) == code,
            "level text changed",
        )
        import re

        require(
            re.search(r"\b(?:level " + str(lv) + r"|" + str(lv) + r"(?:st|nd|rd|th)[- ]level)\b", v, re.I),
            "no chapter level",
        )
        seen = set()
        for loc, sig in r["events"]:
            require(
                loc.startswith(parent + "/entries/")
                and loc not in seen
                and digest(chain_catalog.read(file, loc)) == sig,
                "unverified event",
            )
            seen.add(loc)
        require(len(seen) >= 2, "not enough links")
    return rows


def candidates():
    extras = verify_extra()
    new_ids = {x["id"] for x in extras}
    rows = chain_catalog.catalog() + extras
    by_key = {r["id"]: r for r in rows}
    require(len(rows) == len(by_key), "colliding case keys")
    anchors = companion_levels.anchors()
    fields = {
        (e["path"].split("adventure-")[-1].split(".json")[0], int(e["pointer"].split("/")[4])): name
        for name, v in anchors.items()
        if name in companion_levels.EXERCISES
        for e in v
        if e["levels"]
    }
    proposed = {k: lv for lv, ks in PILOT.items() for k in ks}
    require(
        len(proposed) == sum(map(len, PILOT.values())) and proposed.keys() <= by_key.keys(), "bad selection"
    )
    out = []
    for k, r in by_key.items():
        book = r["book"].lower()
        field = fields.get((book, r["chapter"]))
        flag = r.get("overlap", "")
        if field:
            flag = "另查独立场景是否重复计入同一成果。原局部题为 " + field + "。"
        if k in proposed:
            require(
                proposed[k] == r["level"] and r.get("stage") not in ("反例", "待定") and not field,
                "inadmissible preview",
            )
        out.append(
            dict(
                level=r["level"],
                key=k,
                book=r["book"],
                chapter=r["title"],
                goal=r["goal"],
                test=r["pressure"],
                limit=r.get("failure", r.get("caution")),
                carry=r.get("carry", ""),
                overlap=flag,
                use="模拟题量" if k in proposed else "仅保留线索",
                source=r["levelSource"][0],
                new=k in new_ids,
            )
        )
    return sorted(out, key=lambda v: (v["level"], v["key"]))


def schedule(tier, proposed, *, extend=False):
    cards = json.loads(SOURCE.read_bytes())["cards"]
    anchors = companion_levels.anchors()
    pool = []
    for l in levels(tier):
        for item in cards:
            k = str(item["tier"]) + item["id"]
            kind = companion_levels.category(k, l)
            if kind not in ("chapter", "open-17", "scaled"):
                continue
            require(
                item["tier"] == tier and (kind != "scaled" or (l, k) == (2, "1B")), "misassigned variant"
            )
            # Separate 4E chapters, same publication. Identical level-23 dungeon
            # mission in 4D stays one named chain even when retested at 18–20.
            (ref,) = [r for r in anchors[k] if l in r["levels"]]
            require(
                ref["path"].lower().endswith("adventure-" + item["book"].lower() + ".json"), "wrong book"
            )
            chain = k + "-" + str(l) if k == "4E" else k
            pool.append(Day(l, k, item["book"].lower(), chain, (chain,), status="reference"))
        if extend:
            for c in proposed:
                if c["level"] == l and c["use"] == "模拟题量":
                    pool.append(Day(l, c["key"], c["book"].lower(), c["key"], (c["key"],)))
    return Plan(tier, levels(tier), tuple(pool))


def panel(*, spare=True):
    result = defaultdict(dict)
    labels = {
        (trial.MAIN + ("/spare" if spare else "")) if r.identity == fighter.SOURCE else r.key: r.identity
        + (" / " + r.variant if r.variant != "default" else "")
        for r in admitted().values()
    }
    require(len(labels) == 10, "named roster changed")
    labels.update({k + "/support/spare": "Battle Master / " + k for k in ("archer", "single", "twin")})
    names = PRIOR / "paired.csv.gz"
    require(
        sha(names.read_bytes()) == json.loads((PRIOR / "report.json").read_bytes())["files"][names.name],
        "named panel drift",
    )
    with gzip.open(names, "rt", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["name"] not in labels or int(r["level"]) < 17:
                continue
            cell = result["routes", labels[r["name"]], r["team"], int(r["batch"])]
            for d in "ABCDE":
                pair = (int(r["level"]), "4" + d)
                require(pair not in cell, "duplicate route")
                cell[pair] = float(r[d])
    source = COHORT / "observations.json.gz"
    require(
        sha(source.read_bytes()) == json.loads((COHORT / "report.json").read_bytes())["inputs"][source.name],
        "wizard panel drift",
    )
    with gzip.open(source) as f:
        data = json.load(f)
    for g in data["groups"]:
        for r in g["openings"]:
            lv = r["level"]
            if lv < 17:
                continue
            observations = g["results"][r["choices"]["repack"]["profileHash"]]
            for i, (own, _) in enumerate(observations):
                ref = data["references"][str(lv)][i]
                cell = result["wizard", r["identity"], ("mixed", "bard")[i % 4 // 2], 1 + i % 2]
                pair = lv, "4" + "ABCDE"[i // 4]
                cell[pair] = cell.get(pair, 0) + 100 * r["share"] * (own - ref)
    require(
        len(result) == (len(labels) + 9) * 4 and all(len(z) == 20 for z in result.values()), "incomplete T4"
    )
    return result


def matched_references():
    # Both studies have separate rolls. Never apply one group's substitute
    # outcomes to a different seed, level, task or party.
    path = NOTES / "module-context-20261218"
    prior = path / "panel.json.gz"
    require(
        sha(prior.read_bytes()) == json.loads((path / "report.json").read_bytes())["raw"][prior.name],
        "reference panel drift",
    )
    refs = {}
    with gzip.open(prior) as f:
        for row in json.load(f):
            if row["l"] < 17 or row["seed"] not in trial.SEEDS:
                continue
            key = (
                "routes",
                row["l"],
                "4" + "ABCDE"[row["task"] % 5],
                row["team"],
                1 + trial.SEEDS.index(row["seed"]),
            )
            require(
                row["task"] // 5 == 3 and refs.setdefault(key, row["ref"]) == row["ref"],
                "changed build control",
            )
    with gzip.open(COHORT / "observations.json.gz") as f:
        control = json.load(f)["references"]
    for level in range(17, 21):
        for j, x in enumerate(control[str(level)]):
            refs["wizard", level, "4" + "ABCDE"[j // 4], ("mixed", "bard")[j % 4 // 2], 1 + j % 2] = x
    require(len(refs) == 160 and all(0 <= x <= 1 + 1e-8 for x in refs.values()), "incomplete controls")
    return refs


def compare(plan, *, spare=True):
    w = plan.allocation()
    old = panel(spare=spare)
    refs = matched_references()
    rows = []
    flips = []
    names = sorted(set(k[:2] for k in old))
    for cohort, name in names:
        for team, batch in [("both", 0), ("both", 1), ("both", 2), ("mixed", 0), ("bard", 0)]:
            cells = [
                v
                for (c, n, m, b), v in old.items()
                if c == cohort and n == name and (m == team or team == "both") and (not batch or b == batch)
            ]
            values = {k: mean(x[k] for x in cells) for k in cells[0]}
            a = mean(values.values())
            b = mean(values[k] for k in w)
            c = float(plan.scenario({k: values[k] for k in w}, diagnostic=True))
            reference = {
                k: 100
                * mean(
                    refs[cohort, *k, m, b]
                    for m in ("mixed", "bard")
                    for b in (1, 2)
                    if (team == "both" or m == team) and (not batch or b == batch)
                )
                for k in values
            }
            require(
                all(-1e-8 <= v + reference[k] <= 100 + 1e-8 for k, v in values.items()),
                "mismatched completion",
            )
            re_old = mean(reference.values())
            re_tasks = mean(reference[k] for k in w)
            re_level = sum(reference[k] * float(v) for k, v in w.items())
            gross = c + re_level - a - re_old
            rows.append(
                dict(
                    cohort=cohort,
                    name=name,
                    team=team,
                    batch=batch,
                    old=a,
                    byTask=b,
                    byLevel=c,
                    selection=b - a,
                    aggregation=c - b,
                    delta=c - a,
                    weightedDayOnly=(c - a) / 2,
                    oldParty=a + re_old,
                    oldReference=re_old,
                    byTaskParty=b + re_tasks,
                    byTaskReference=re_tasks,
                    byLevelParty=c + re_level,
                    byLevelReference=re_level,
                    partyChange=gross,
                    referenceChange=re_level - re_old,
                    opposite=(c - a) * gross < 0 and min(abs(c - a), abs(gross)) > 1e-8,
                )
            )

    def rev(x, y):
        return abs(x) > 1e-8 and abs(y) > 1e-8 and x * y < 0

    for key in sorted({(x["cohort"], x["team"], x["batch"]) for x in rows}):
        for a, b in combinations([x for x in rows if (x["cohort"], x["team"], x["batch"]) == key], 2):
            oldgap, gap, avg = (a[k] - b[k] for k in ("old", "byTask", "byLevel"))
            flips.append(
                dict(
                    cohort=key[0],
                    team=key[1],
                    batch=key[2],
                    left=a["name"],
                    right=b["name"],
                    old=oldgap,
                    byTask=gap,
                    byLevel=avg,
                    selection=rev(oldgap, gap),
                    aggregation=rev(gap, avg),
                    net=rev(oldgap, avg),
                )
            )
    return rows, flips


def review(out):
    require(not out.is_relative_to(ROOT), "external work path")
    out.mkdir()
    extra = candidates()
    counts = []
    cases = []
    plans = []
    for t in range(1, 5):
        for preview in (False, True):
            p = schedule(t, extra, extend=preview)
            w = p.allocation()
            bybook = p.book_mass()
            for lv in p.levels:
                subset = [r for r in p.cases if r.level == lv]
                counts.append(
                    dict(
                        tier=t,
                        preview=preview,
                        level=lv,
                        days=len(subset),
                        tasks=" / ".join(x.key for x in subset),
                        perTask=str(w[lv, subset[0].key]) if subset else "",
                        levelShare=str(F(1, len(p.levels))),
                    )
                )
            for r in p.cases:
                cases.append(
                    dict(
                        tier=t,
                        preview=preview,
                        level=r.level,
                        id=r.key,
                        source=r.book,
                        chain=r.chain,
                        share=str(w[r.level, r.key]),
                        overall=str(w[r.level, r.key] / 2),
                        status=r.status,
                    )
                )
            plans.append(
                dict(
                    tier=t,
                    preview=preview,
                    slots=len(w),
                    dayKeys=len(set(x.key for x in p.cases)),
                    chains=len(set(x.chain for x in p.cases)),
                    missing=p.gaps,
                    unallocated=str(1 - sum(w.values())),
                    byBook={k: str(v) for k, v in sorted(bybook.items())},
                )
            )
    plan = schedule(4, extra)
    # As in the previous career review, both archers start with 40 arrows.
    # Also preserve the original manuscript test with one quiver, never both
    # versions of this same build as additional ranked identities.
    rows, flips = compare(plan)
    control, control_flips = compare(plan, spare=False)
    target = fighter.SOURCE
    require(len([r for r in rows if r["name"] == target]) == 5, "missing archer")
    require(
        [r for r in rows if r["name"] != target] == [r for r in control if r["name"] != target],
        "unrelated ammunition changes",
    )

    def emit(n, xs):
        with (out / n).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(xs[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(xs)

    emit("candidates.csv", extra)
    emit("levels.csv", counts)
    emit("allocation.csv", cases)
    emit("impact.csv", rows)
    emit("comparison.csv", flips)
    emit("quiver.csv", [r for r in control if r["name"] == target])
    emit("quiver-pairs.csv", [r for r in control_flips if target in (r["left"], r["right"])])
    files = [
        SOURCE,
        HERE / "companion_levels.json",
        chain_catalog.SHORTLIST,
        EXTRA,
        HERE / "day_bank.py",
        Path(__file__),
        PRIOR / "paired.csv.gz",
        NOTES / "module-context-20261218/panel.json.gz",
        COHORT / "observations.json.gz",
    ]
    report = dict(
        rankEligible=False,
        dayWeight="1/2",
        cases=len(extra),
        plans=plans,
        hashes={str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in files},
        results={p.name: sha(p.read_bytes()) for p in sorted(out.glob("*.csv"))},
    )
    (out / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return report


if __name__ == "__main__":
    print(review(Path(sys.argv[1]).resolve())["plans"])
