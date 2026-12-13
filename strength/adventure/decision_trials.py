"""Same obstacle across levels for diagnosis only. Never write a ranking or infer XP."""

from __future__ import annotations

import argparse
import csv
import io
import json
import multiprocessing
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from . import chain_checks as chain, chain_catalog, decision_policy as policy
from . import field_challenges as checks, field_experiments as field, field_report
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode
from . import validation, live_pilot, field_profiles

# Each task is a distinct conditional observation. Never sum tasks or team environments.
TASKS = {"guardExtra": 7, "bothDisabled": 7, "watchers": 8, "carving": 8}
MENUS = (("Persuasion",), ("Perception",), ("Arcana",), ("Intimidation", "Persuasion"), ("Investigation",))
NAMES = tuple(sorted(set().union(*MENUS)))
TIERS = (range(1, 5), range(5, 11), range(11, 17), range(17, 21))
HABITS = ("quick", "compare")
PRACTICE = ("fresh", "practised")
PROFILES = tuple((x, y) for y in PRACTICE for x in HABITS)
EVIDENCE = ROOT / "docs/work-notes/adventure-policy-evidence/missions-20261213"


def fingerprint(actor):
    return tuple(checks.Check(*actor["skills"][k]) for k in NAMES)


def roll(plan):
    return plan.check, plan.aide is not None


@lru_cache(4096)
def evaluate(party, habit, history):
    """Judge only after committing to a role. One opportunity per permitted check."""
    require((habit, history) in PROFILES, "unregistered habit")
    team = dict(zip(NAMES, zip(*party, strict=True), strict=True))

    def choose(keys):
        return policy.choose(
            tuple((key, team[key]) for key in keys),
            compare=habit == "compare",
            practised=history == "practised",
        )

    speaker, spot, arcana, watcher, search = map(choose, MENUS)
    witness = tuple((p.seat, p.skill, p.aide) for p in (speaker, spot, arcana, watcher, search))
    outcomes = (
        chain.guard(roll(speaker), 0)["extra"],
        chain.wards(roll(spot), roll(arcana))["bothDisabled"],
        chain.chance(roll(watcher), 14),
        chain.chance(roll(search), 16),
    )
    return outcomes, witness


def routes(rows, meta, witnesses=None):
    sources = {(r["key"], r["variant"], r["f"], r["a"]): r for r in rows if r["key"] != "Ref"}
    require(len(sources) == len(rows) - 1 and sum(r["key"] == "Ref" for r in rows) == 1, "non-unique samples")
    seen = set()
    piles = defaultdict(list)
    for tag, ref, peer, supports in field.arrangements(rows):
        seen.add(tag)
        require([list(pair) for pair in supports] == meta["reference"][tag]["slots"], "changed support")
        team = "mixed" if tag == "mixed" else "bard"
        support = (
            F(1)
            if team == "mixed"
            else sum(F(str(sources["Bard", "same", f, a]["weight"])) for f, a in supports)
        )
        others = tuple(map(fingerprint, (*ref["helpers"], peer["actor"])))
        baseline = (fingerprint(ref["actor"]), *others)
        refs = [evaluate(baseline, *p)[0] for p in PROFILES]
        if witnesses is not None:
            witnesses.append(
                (
                    tag,
                    "Ref",
                    "same",
                    0,
                    0,
                    support,
                    *(encode(evaluate(baseline, *p)[1]).decode() for p in PROFILES),
                )
            )
        for (key, variant, _, a), r in sources.items():
            require(a == 0, "unsupported alternative")
            actual = (fingerprint(r["actor"]), *others)
            w = F(str(r["weight"])) if r["weight"] is not None else F(1)
            roles = [evaluate(actual, *p) for p in PROFILES]
            if witnesses is not None:
                witnesses.append(
                    (
                        tag,
                        key,
                        variant,
                        r["f"],
                        a,
                        support * w,
                        *(encode(witness).decode() for _, witness in roles),
                    )
                )
            values = tuple(
                x
                for (obs, _), control in zip(roles, refs, strict=True)
                for pair in zip(obs, control, strict=True)
                for x in pair
            )
            piles[key, variant, team].append((support * w, values))
    require(seen == set(meta["reference"]), "lost supporting card")
    for key, samples in sorted(piles.items()):
        agg = field_report.weighted(samples)
        for i, task in enumerate(TASKS):
            paired = tuple(
                agg[j * 2 * len(TASKS) + i * 2 : j * 2 * len(TASKS) + i * 2 + 2] for j in range(len(PROFILES))
            )
            yield (*key, task), paired


def reference(level):
    path = EVIDENCE / f"L{level:02}.csv"
    raw = path.read_bytes()
    meta = json.loads((EVIDENCE / "chains.json").read_bytes())
    require(
        meta["actorSource"] == sha(chain.RECEIPTS.read_bytes())
        and meta["levels"][str(level)]["sha256"] == sha(raw),
        "changed comparison table",
    )
    checks = {}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if r["outcome"] not in TASKS:
            continue
        key = (r["key"], r["variant"], r["team"], r["outcome"])
        require(TASKS[key[-1]] == level and key not in checks, "wrong level or duplicate observation")
        require(
            r["owner"] == "team" and F(r["actual"]) - F(r["reference"]) == F(r["primary"]),
            "wrong attribution",
        )
        checks[key] = F(r["actual"]), F(r["reference"])
    return checks


def table(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def summarize(r):
    aq, bq, ac, bc = r
    before, after = aq - bq, ac - bc
    return dict(
        n=1,
        partyUp=int(ac > aq),
        partyDown=int(ac < aq),
        sameParty=int(ac == aq),
        refUp=int(bc > bq),
        refDown=int(bc < bq),
        netUp=int(after > before),
        netDown=int(after < before),
        signChange=int(before * after < 0),
        netDownWithPartyUp=int(ac > aq and after < before),
        onlyRefChanged=int(ac == aq and bc != bq),
    )


def level_file(native, folder, info):
    level = info["level"]
    cards = field.read_level(native, info)
    expected = reference(level) if level in (7, 8) else {}
    counts = defaultdict(Counter)
    header = ["key", "variant", "team", "outcome", "matched"] + [
        f"{p}-{h}-{arm}" for h, p in PROFILES for arm in ("actor", "ref")
    ]
    lines = [header]
    witnesses = [("team", "key", "variant", "family", "alternative", "weight", *header[5::2])]
    for key, profiles in routes(cards, info, witnesses):
        group = key[2:]
        matched = level == TASKS[key[-1]]
        if matched:
            require(profiles[3] == expected.pop(key), "same-level reproduction failed")
        lines.append((*key, int(matched), *(x for pair in profiles for x in pair)))
        for i, history in enumerate(PRACTICE):
            counts["/".join((*group, history))].update(summarize((*profiles[i * 2], *profiles[i * 2 + 1])))
        for i, habit in enumerate(HABITS):
            counts["/".join((*group, habit))].update(summarize((*profiles[i], *profiles[2 + i])))
    require(
        not expected
        and (len(lines) - 1)
        == len({(x["key"], x["variant"]) for x in cards if x["key"] != "Ref"}) * 2 * len(TASKS),
        "missing pair",
    )
    allocations = table(witnesses)
    write(folder / f"roles{level:02}.csv", allocations)
    raw = table(lines)
    write(folder / f"L{level:02}.csv", raw)
    return dict(
        level=level,
        subjects=info["subjects"],
        options=info["options"],
        routes=(len(lines) - 1) // (2 * len(TASKS)),
        native=info["native"],
        roles=sha(allocations),
        sha256=sha(raw),
        counts=counts,
    )


def across(folder, metadata):
    """A sensitivity check on one repeated obstacle. Equal levels within each tier."""
    by_key = defaultdict(dict)
    for m in metadata:
        level = m["level"]
        raw = (folder / f"L{level:02}.csv").read_bytes()
        require(sha(raw) == m["sha256"], "changed level observations")
        for r in csv.reader(io.StringIO(raw.decode("utf-8-sig"))):
            if r[0] == "key":
                continue
            key = tuple(r[:4])
            require(level not in by_key[key], "duplicate route")
            values = list(map(F, r[5:]))
            by_key[key][level] = tuple(a - b for a, b in zip(values[::2], values[1::2], strict=True))
    counts = defaultdict(Counter)
    rows = [("key", "variant", "team", "outcome", "practice", "0000", "0001", "0011", "0111", "1111")]
    incomplete = {}
    for key, levels in sorted(by_key.items()):
        for i, practice in enumerate(PRACTICE):
            group = counts["/".join((*key[2:], practice))]
            if set(levels) != set(range(1, 21)):
                group["incomplete"] += 1
                incomplete[key[:2]] = sorted(set(range(1, 21)) - levels.keys())
                continue
            means = tuple(
                tuple(sum(levels[l][2 * i + j] for l in tier) / (4 * len(tier)) for j in range(2))
                for tier in TIERS
            )
            edges = policy.boundaries(means)
            lo, hi = min(edges), max(edges)
            group["full"] += 1
            group["changed"] += int(lo != hi)
            group["reversal"] += int(lo < 0 < hi)
            group["touchesZero"] += int(lo != hi and lo * hi == 0)
            rows.append((*key, practice, *edges))
    raw = table(rows)
    write(folder / "bounds.csv", raw)
    return {"sha256": sha(raw), "counts": counts, "incomplete": [[*k, v] for k, v in incomplete.items()]}


def build(native, folder, workers):
    require(not folder.exists() and not folder.is_relative_to(ROOT), "use a new external folder")
    chain_catalog.source_facts()
    proof = json.loads(chain.RECEIPTS.read_bytes())
    require(
        proof["rankingEligible"] is False and [r["level"] for r in proof["levels"]] == list(range(1, 21)),
        "incomplete source",
    )
    folder.mkdir(parents=True)
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        jobs = [pool.submit(level_file, native, folder, info) for info in proof["levels"]]
        levels = [j.result() for j in jobs]
    report = dict(
        rankingEligible=False,
        scope="four matched task components at levels 7 and 8 plus repeated cross-level controls",
        code={
            Path(m.__file__).name: sha(Path(m.__file__).read_bytes())
            for m in (
                policy,
                chain,
                chain_catalog,
                field,
                checks,
                field_report,
                validation,
                live_pilot,
                field_profiles,
            )
        },
        driver=sha(Path(__file__).read_bytes()),
        source=sha(chain.RECEIPTS.read_bytes()),
        controls={
            name: sha((EVIDENCE / name).read_bytes()) for name in ("chains.json", "L07.csv", "L08.csv")
        },
        ruleAnchors=sha(chain_catalog.PINS.read_bytes()),
        levels=levels,
        bounds=across(folder, levels),
    )
    write(folder / "decision.json", encode(report))
    print(digest(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("native", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    build(args.native.resolve(), args.out.resolve(), args.workers)
