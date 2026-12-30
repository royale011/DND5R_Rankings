"""Report legal-level results without replacing the public edition or collapsing roles to a score."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import field_challenges as checks
from . import field_costs, field_followup, field_origins, field_replay
from . import field_experiments as exp
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write

FOREST = (
    "trackRisk",
    "fixedRisk",
    "curseRisk",
    "forestRaw",
    "fixedRaw",
    "altTeamRaw",
    "forestNoDamage",
    "forestDown",
    "forestStop",
    "rescueAtLeast4",
    "darkSavedBoth",
    "farSavedBoth",
    "litSavedBoth",
    "darkExtra",
)


def skill(label):
    return tuple(label + "_" + v for v in ("person", "best", "help", "any", "altHelp"))


CASES = {
    3: FOREST,
    4: FOREST,
    5: FOREST,
    7: skill("trunk") + skill("vials") + skill("falcons"),
    9: ("doorPersonal", "doorNoGuide", "doorAuto", "doorAlone"),
    10: skill("rafter"),
    11: skill("tripod"),
    12: skill("gift") + skill("thief"),
    17: ("arcanaDamage",),
}


def weighted(values):
    """Mass within one declared family system. No prior across named trajectories or support types."""
    weight = sum(w for w, _ in values)
    require(abs(weight - 1) < F(1, 10**8) and all(w > 0 for w, _ in values), "incomplete paid mass")
    return tuple(
        sum(w * x for w, x in zip((r[0] for r in values), col, strict=True)) / weight
        for col in zip(*(r[1] for r in values), strict=True)
    )


def level_results(path, info):
    level = info["level"]
    names = CASES[level]
    raw = (path / f"{level}.csv").read_bytes()
    require(sha(raw) == info["digest"], "different measured table")
    participants = exp.read_level(path / "native", info)
    originals = {(r["key"], r["variant"], r["f"], r["a"]): r for r in participants if r["key"] != "Ref"}
    support = {}
    for label, ref, peer, slots in exp.arrangements(participants):
        family = "bard" if label != "mixed" else "mixed"
        weights = (
            [F(str(originals["Bard", "same", f, a]["weight"])) for f, a in slots] if family == "bard" else [1]
        )
        support[label] = (family, sum(weights))
    require(set(support) == set(info["reference"]), "missing supporting composition")
    rows = defaultdict(list)
    seen = set()
    for line in csv.DictReader(io.StringIO(raw.decode())):
        index = (line["key"], line["variant"], int(line["f"]), int(line["a"]))
        parent = originals[index]
        tag = line["support"]
        require(
            index[-1] == 0
            and (index, tag) not in seen
            and line["digest"] == parent["digest"]
            and int(line["level"]) == level,
            "split alternative, duplicate, or identity drift",
        )
        seen.add((index, tag))
        env, part = support[tag]
        weight = F(str(parent["weight"])) if parent["weight"] is not None else F(1)
        rows[index[:2] + (env,)].append((weight * part, tuple(F(line[k]) for k in names)))
    require(len(seen) == len(originals) * len(support) == info["pairs"], "incomplete pairs")
    refs = defaultdict(list)
    for tag, (env, part) in support.items():
        before = info["reference"][tag]["reference"]
        refs[env].append((part, tuple(F(before[k]) for k in names)))
    reference = {e: dict(zip(names, weighted(x))) for e, x in refs.items()}
    return reference, {k: dict(zip(names, weighted(v))) for k, v in sorted(rows.items())}


def signs(delta):
    return (delta > 0) - (delta < 0)


def summarize(ref, roles):
    totals = Counter()
    for (_, _, env), m in roles.items():
        b = ref[env]
        totals[env + "/trajectories"] += 1
        for k, v in m.items():
            require(v >= 0 and (k.endswith(("Raw", "Extra", "Damage")) or v <= 1), "out of bounds " + k)
            if v == 1:
                totals[env + "/one/" + k] += 1
            if v == 0:
                totals[env + "/zero/" + k] += 1
            if v == b[k]:
                totals[env + "/tie/" + k] += 1
        if "forestRaw" in m:
            fd = b["fixedRaw"] - m["fixedRaw"]
            after = b["forestRaw"] - m["forestRaw"]
            npc = b["altTeamRaw"] - m["altTeamRaw"]
            totals[env + "/betterPlan"] += int(m["forestRaw"] < m["fixedRaw"])
            totals[env + "/directionChange"] += int(signs(fd) != signs(after))
            totals[env + "/reversed"] += int(fd * after < 0)
            totals[env + "/npcChangedNet"] += int(npc != after)
            totals[env + "/npcReversed"] += int(npc * after < 0)
            totals[env + "/riskAtDistance"] += int(m["darkSavedBoth"] > m["farSavedBoth"])
    return dict(totals)


def export(path, proofs, rolls, book, out):
    report = json.loads((path / "report.json").read_bytes())
    actors = json.loads((path / "native/actors.json").read_bytes())
    require(
        report["inputs"] == sha((path / "native/actors.json").read_bytes())
        and report["producer"] == sha(Path(exp.__file__).read_bytes())
        and report["checks"] == sha(Path(checks.__file__).read_bytes())
        and report["follow"] == sha(Path(field_followup.__file__).read_bytes())
        and report["rules"] == exp.check_sources()
        and report["rankingEligible"] is False,
        "stale comparison",
    )
    exp.field_edition.verify(path / "native" / actors["parent"])
    require(actors["setup"] == sha((path / "native/setup.json").read_bytes()), "world changed")
    require(actors["adapter"] == sha((HERE / "field_party.mjs").read_bytes()), "adapter changed")
    full = report["levels"]
    require(
        [r["level"] for r in full] == list(range(1, 21))
        and all(all(x[k] == v for k, v in y.items()) for x, y in zip(full, actors["levels"], strict=True)),
        "incomplete or changed production roster",
    )
    costs = field_costs.competitor_checks(path / "native", actors, proofs)
    mc = json.loads((rolls / "verified.json").read_bytes())
    require(
        mc["producer"] == sha(Path(field_replay.__file__).read_bytes())
        and mc["source"] == sha((path / "report.json").read_bytes())
        and len(mc["batches"]) == 6,
        "stale roll check",
    )
    for x in mc["batches"]:
        require(
            sha((rolls / f"{x['level']}-{x['batch']}.json").read_bytes()) == x["hash"], "damaged roll records"
        )
    magic = json.loads(book.read_bytes())
    require(
        magic["rules"] == report["rules"]
        and len(magic["cases"]) == 16
        and all(sha((HERE / k).read_bytes()) == v for k, v in magic["programs"].items()),
        "stale live party",
    )
    require(not out.is_relative_to(ROOT) and not out.exists(), "new external output required")
    out.mkdir(parents=True)
    results = {}
    for lv, keys in CASES.items():
        ref, roles = level_results(path, full[lv - 1])
        summary = summarize(ref, roles)
        require(len({r[0] for r in roles}) == full[lv - 1]["subjects"], "missing legal subject")
        stream = io.StringIO(newline="")
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(["identity", "trajectory", "party", *keys])
        for env, values in sorted(ref.items()):
            w.writerow(["Ref", "reference", env, *map(str, values.values())])
        for key, values in roles.items():
            w.writerow([*key, *map(str, values.values())])
        blob = stream.getvalue().encode()
        write(out / f"L{lv:02}.csv", blob)
        results[str(lv)] = dict(sha256=sha(blob), summary=summary)
    write(out / "costs.json", encode(costs))
    write(out / "rolls.json", encode(mc))
    write(out / "books.json", encode(magic))
    write(
        out / "measures.json",
        encode(
            dict(
                edition=report["edition"],
                rankingEligible=False,
                files=results,
                actors=actors,
                programs={
                    m.name: sha(m.read_bytes())
                    for m in [Path(__file__), Path(field_costs.__file__), Path(field_origins.__file__)]
                },
                roster=report["roster"],
                totalPairs=sum(r["pairs"] for r in full),
                atAdventureLevels=sum(r["pairs"] for r in full if r["level"] in CASES),
                paired=report,
            )
        ),
    )
    print("verified", sum(r["pairs"] for r in full), sum(r["pairs"] for r in full if r["level"] in CASES))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("path", "proofs", "rolls", "book", "out"):
        p.add_argument("--" + name, required=True, type=Path)
    export(**{k: v.resolve() for k, v in vars(p.parse_args()).items()})
