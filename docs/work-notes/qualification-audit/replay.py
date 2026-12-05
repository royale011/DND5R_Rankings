"""Read only already measured levels. No new solver calls or publication writes."""

from __future__ import annotations
import os, sys, json, gzip, math, tempfile
from pathlib import Path
from collections import Counter
from contextlib import closing

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
from strength.storage import PUBLIC, checksum, read_only
from strength.contracts import LEVELS, ENVIRONMENTS
from strength.reproduction.reader import Measurements
from strength.reproduction.observations import read
from strength.function.gates import functional, damage_and_joint
from strength.function.core import AXES
from strength.formal_measures import minimum_folder
from strength.repeatability import banks
from strength.scope import public_keys

VERSION = "v2.41.4-strength-602518e4ec911ddb"
RAW = PUBLIC / "inputs/physical-v1"
FLAGS = read(ROOT / "docs/work-notes/tier-adventure-days/cards.json")["cards"]
DUAL = "第二个独立岗位"
CONTROL = {AXES[2], AXES[3]}
CHANGES = [(i, w) for i in range(5) for w in (8, 12, 0)]


def weights(i, w):
    return [w if j == i else (50 - w) / 4 for j in range(5)]


def flags(a, b, p, scale, *, probe=False):
    # Vary the final direct and corroborating margins. Keep the controlled
    # battery, coverage, action budget and minimum success requirements intact.
    if a["predicate"] != b["predicate"]:
        raise ValueError("misaligned qualification evidence")

    def test(x):
        return bool(
            x["prereq"]
            and (
                x["direct"] + 1e-9 >= scale * x["threshold"]
                or x["independent"]
                and x["bridge"] + 1e-9 >= scale * x["secondary_threshold"]
            )
        )

    if scale == 1 and not probe:
        assert test(a) == a["passed"] and test(b) == b["passed"]
    if not p:
        return test(a)
    both = test(a) and test(b)
    if a["predicate"] == DUAL:
        return both

    def mix(k):
        return (1 - p) * a[k] + p * b[k]

    return bool(
        a["prereq"]
        and b["prereq"]
        and (
            mix("direct") + 1e-9 >= scale * a["threshold"]
            or both
            and mix("bridge") + 1e-9 >= scale * a["secondary_threshold"]
        )
    )


def qualification(votes, n, relax=False):
    ok = {k for k, v in votes.items() if v >= (math.ceil(n / 2) if relax else n // 2 + 1)}
    if {"常态伤害", "同回合双重见证"} <= ok and ok & {"三人先攻", "三人豁免", "关键一人豁免"}:
        return 65
    return 60 if ok else 55


def level(m, key, lv, setting):
    zone, p = m._region(key, lv)
    if not setting:
        p = 0.0

    def get(w=None):
        a = functional(m, key, lv, mode=2, day_weights=w)
        b = functional(m, key, lv, zone, mode=2, day_weights=w) if p else a
        return list(zip(a, b, strict=True))

    ab = get()
    dmg = damage_and_joint(m, key, lv, 2, n_rates=m.n_rates)

    def passed(factor):
        return [x["predicate"] for x, y in ab if flags(x, y, p, factor)] + [
            x["predicate"] for x in dmg if x["direct"] is not None and x["direct"] >= x["threshold"] * factor
        ]

    base = passed(1)
    assert all((x["predicate"] in base) == x["passed"] for x in dmg)
    # Only control / counterspell prerequisites and the two-job predicate
    # consume day weights. A solvable second job cannot appear by deleting a
    # card from the set of opportunities. With positive weights it is unchanged.
    may_control = any(
        x["predicate"] in CONTROL and flags(dict(x, prereq=True), dict(y, prereq=True), p, 1, probe=True)
        for x, y in ab
    )
    changed = {}
    for i, w in CHANGES:
        tags = FLAGS[5 * (next(j for j, (lo, hi) in enumerate(LEVELS) if lo <= lv <= hi)) + i]["tags"]
        # Dropping an unrelated card leaves the ratio between control cards unchanged.
        if not (("控反" in tags and may_control) or (w == 0 and "双岗" in tags and DUAL in base)):
            continue
        fresh = [x["predicate"] for x, y in get(weights(i, w)) if flags(x, y, p, 1)]
        fresh += [x["predicate"] for x in dmg if x["passed"]]
        if fresh != base:
            changed[f"{i}:{w}"] = fresh
    return [base, passed(0.8), passed(1.2), changed]


def require_snapshot():
    from tools.ranking_scale import SCORE_VERSION
    if SCORE_VERSION != "score-percentile-v2":
        raise ValueError("Historical audit. Copy the audit folder to an isolated 01bd610 checkout.")


def collect():
    require_snapshot()
    folder = minimum_folder()
    assert folder.name == VERSION and read(RAW / "observations.json")["edition"] == VERSION
    eligible = public_keys(folder)
    data = []
    with tempfile.TemporaryDirectory() as d, Measurements(RAW, Path(d)) as m:
        for named, b in enumerate(banks(folder)):
            with closing(read_only(b.path)) as db:
                proofs = {
                    (s, t, e): json.loads(row)
                    for s, t, e, row in db.execute("select subject,tier,environment,evidence from gate")
                }
            cohort = b.evaluate()
            for (k, t), r in sorted(cohort.items()):
                if not named and r.subject.identity_key not in eligible:
                    continue
                y = r.primary
                original = proofs[r.subject.id, t, ENVIRONMENTS.index(y.environment)]
                actual = original.get("after_votes", original.get("votes"))
                start = LEVELS[t - 1][0]
                lev = [level(m, k, lv, y.environment == "setting") for lv in range(start, start + r.levels)]
                votes = Counter(v for a, *_ in lev for v in a)
                assert votes == actual and qualification(votes, len(lev)) == y.cap_start, (
                    k,
                    t,
                    votes,
                    actual,
                    y.cap_start,
                )
                data.append([k, t, lev])
                if len(data) % 400 == 0:
                    print(len(data), "stages verified", flush=True)
    assert len(data) == 2372
    result = {"edition": VERSION, "observation_sha256": checksum(RAW / "observations.json"), "records": data}
    (HERE / "level-votes.json.gz").write_bytes(
        gzip.compress(json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)
    )
    print("verified", len(data), sum(len(x[2]) for x in data))


if __name__ == "__main__":
    collect()
