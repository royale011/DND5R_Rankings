"""A single subject's openings from local books. No earlier decisions or outcomes."""

import hashlib
import json
import os
import re
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import (
    day_ranges,
    inputs,
    mission_registry,
    rotation_scoring,
    source_access,
    volunteer_confirm,
)
from strength.adventure.access_evidence import PublicSources
from strength.adventure.validation import digest, encode
from strength.contracts import ENVIRONMENTS, GROUP_WEIGHTS
from strength.storage import ROOT

sources = PublicSources()
p = Path(os.environ["LC"])
sub = os.environ["LKEY"]
idx = Path(os.environ["ACCOUNT"])
src = ROOT / "5etools-src/data/class/class-cleric.json"
book = json.loads(src.read_bytes())
base = next(c for c in book["class"] if c["source"] == "XPHB")
pool = base["classTableGroups"][0]["rows"]
slot = base["classTableGroups"][1]["rowsSpellProgression"]
assert base["preparedSpellsChange"] == "restLong"
features = [
    (i, x)
    for i, x in enumerate(book["subclassFeature"])
    if x.get("subclassSource") == "XPHB" and x.get("subclassShortName") == "Life"
]
domain = next(
    x["entries"][1]["rows"] for _, x in features if x["name"] == "Life Domain Spells"
)
choices = {int(l): re.findall(r"\{@spell ([^|}]+)\|XPHB\}", row) for l, row in domain}
storage = p / "spellcards"
storage.mkdir(exist_ok=True)
N = Counter()
summary = {}


def run():
    for level in range(1, 21):
        for who in ["Cleric", sub] if level >= 3 else ["Cleric"]:
            stem = storage / (
                "%02d-%s.json" % (level, who.split("/")[1] if "/" in who else who)
            )
            if not stem.exists():
                a = source_access.build(who, level, index=idx)
                before = inputs.produce(who, level)
                r = dict(
                    access=a,
                    cards=before["profiles"],
                    input=source_access.stamp(before),
                )
                stem.write_text(
                    json.dumps(
                        r, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                    ),
                    encoding="utf-8",
                )
            r = json.loads(stem.read_bytes())
            a = r["access"]
            assert (
                a["identity"] == who
                and a["level"] == level
                and a["input_sha256"] == r["input"]
            )
            for ref in a["sources"]:
                _, live = sources.at(ref["path"], ref["pointer"])
                assert ref == live, (ref, live)
            required = {
                n
                for l, names in choices.items()
                if l <= level and who == sub
                for n in names
            }
            weights = []
            details = []
            for profile, card in zip(a["profiles"], r["cards"], strict=True):
                mass = F(str(profile["weight"]))
                weights.append(mass)
                assert profile["weight"] == card["weight"] and mass > 0
                for i, (v, b) in enumerate(
                    zip(profile["alternatives"], card["alternatives"], strict=True)
                ):
                    assert source_access.stamp(b) == v["profile_sha256"]
                    assert (
                        b["cls"] == "Cleric"
                        and b["level"] == level
                        and (b["short"] == "Life") == (who == sub)
                    )
                    assert (
                        b["slots"] == slot[level - 1]
                        and b["hitDieFaces"] == 8
                        and b["hitDieCount"] == level
                    )
                    plan = v["planner"]
                    o = v["occupancy"]
                    seen = set(plan["alwaysPrepared"])
                    N["alternatives"] += 1
                    N["gaps"] += len(v["gaps"])
                    N["missingGifts"] += len(required - seen)
                    N["releasedGifts"] += len(
                        required & set(plan["profile"]["releasable"])
                    )
                    N["missingPrepared"] += int(o["unrepresented"] or 0)
                    N["vacancies"] += int(o["confirmedVacancies"] or 0)
                    reg = base["preparedSpellsProgression"][level - 1]
                    assert reg == o["rulePreparationLimit"] == pool[level - 1][2]
                    details.append(
                        dict(
                            family=v["family"],
                            alt=i,
                            mass=str(mass),
                            known=plan["profile"]["known"],
                            released=plan["profile"]["releasable"],
                            count=reg,
                            always=sorted(seen),
                            missing=sorted(required - seen),
                            gaps=v["gaps"],
                            empty=o["unrepresented"],
                            vacancy=o["confirmedVacancies"],
                            hp=b["hp"],
                            prime=b["prime"],
                            ac=b["ac"],
                            dc=b["dc"],
                            saves=b["save"],
                            source=v["profile_sha256"],
                        )
                    )
            assert abs(1 - sum(weights)) < F(1, 10**10)
            summary[who, level] = dict(
                channels=pool[level - 1][0],
                slots=slot[level - 1],
                profiles=len(weights),
                weight=str(sum(weights)),
                details=details,
                source=digest(r),
            )
            N["positions"] += len(weights)
        print(level, len(weights), N, flush=True)
    import settings

    exposures = {
        k: [settings.fraction(k, i) for i in range(1, 21)] for k in (sub, "Cleric")
    }
    print("exposure", exposures, flush=True)
    cases = volunteer_confirm.fresh()
    rotation_scoring.Rotation(
        tuple(
            tuple(rotation_scoring.Start(*x) for x in cases[k : k + 286])
            for k in (0, 286)
        )
    )
    assert len(cases) == 572
    jobs = []
    for (l, k), w in day_ranges.days(20):
        goal = mission_registry.current(l, k)
        assert goal.level == l and goal.key == k and goal.parts
        variant = summary[sub if l >= 3 else "Cleric", l]
        jobs.append(
            dict(
                level=l,
                task=k,
                share=str(w),
                book=goal.book,
                scope=goal.scope,
                kind=goal.kind,
                start=goal.start,
                goal=goal.goal,
                parts={k: str(v) for k, v in goal.parts},
                rule=goal.signature,
                profiles=variant["profiles"],
                opened=digest(cases),
                protocol="paired",
                eligibility="requires real endpoint pair",
            )
        )
    assert len(jobs) == 53
    public = dict(
        subject=sub,
        source=hashlib.sha256(src.read_bytes()).hexdigest(),
        classTable=choices,
        versions=exposures,
        counts=N,
        records=[(who, l, q) for (who, l), q in summary.items()],
        tasks=jobs,
        environments=ENVIRONMENTS,
        weights=GROUP_WEIGHTS,
    )
    (p / "roster.json").write_bytes(encode(public))
    print(
        "source profile positions",
        sum(t["profiles"] for t in jobs),
        sum(t["profiles"] for t in jobs if t["level"] >= 3),
    )


if __name__ == "__main__":
    run()
