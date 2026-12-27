"""Paired outcomes of switching compendiums, with the original denominator."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import axe_return as axe
from strength.adventure import benefit_review as changes
from strength.adventure import monster_editions as compendium
from strength.adventure import pangil_exit as dragon
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/edition-changes-20261227"


def score(t):
    n = int(t["n"])
    require(n > 0, "denominator")
    if "conditional" in t:
        return F(int(t["conditional"]), n), F(1)
    gain = int(t["cleared"]) + 3 * int(t["settled"])
    possible = 4 * (int(t["settled"]) + int(t["unknown"])) + int(t["lostAfter"])
    require(0 <= gain <= possible <= 4 * n, "bad rescue range")
    return F(gain, 8 * n), F(possible, 8 * n)


def pairs():
    # The same actor can appear in several diagnostic panels. They do
    # not gain career weight or any additional independent observations.
    axes = {}
    roots = {}
    for t in data(axe.PUBLIC / "contact.csv"):
        key = t["mode"], t["batch"], t["stage"], t["focus"], t["version"]
        require(key not in axes, "repeated opener")
        axes[key] = t
    for ed, suffix in (("MM", "-2014"), ("XMM", "")):
        for t in data(dragon.PUBLIC / ("flight" + suffix + ".csv")):
            key = t["mode"], t["batch"], t["case"], t["policy"], t["replaced"], ed
            require(key not in roots, "repeated flight")
            roots[key] = t
    require(len(axes) == 432 and len(roots) == 3600, "incomplete inputs")
    for m, b, stage, hero, ed in sorted(axes):
        if hero == "Ref" or ed != "MM":
            continue
        group = [
            axes[m, b, stage, name, v] for name in (hero, "Ref") for v in ("MM", "XMM")
        ]
        yield "axe", m, b, stage, "deliver", axe.six.KEY, hero, group
    for m, b, plan, policy, role, ed in sorted(roots):
        if role == "none" or ed != "MM":
            continue
        group = [
            roots[m, b, plan, policy, name, v]
            for name in ("none", role)
            for v in ("MM", "XMM")
        ]
        yield "pangil", m, b, plan, policy, role, "", group


def tables():
    prior = data(dragon.SOURCE.PUBLIC / "history.csv")
    seen = {r["scope"] for r in prior}
    require(len(prior) == len(seen) == 2109, "missing history")
    totals = defaultdict(Counter)
    rows = []
    for day, m, b, stage, policy, actor, pick, group in pairs():
        require(
            all(
                int(t["n"]) == (1024 if b == "2" else 512)
                and t["rankEligible"] == "False"
                for t in group
            ),
            "not comparable",
        )
        scope = f"{day}/MM-to-XMM/{m}/{stage}/{policy}"
        effect = changes.flow(scope, actor, pick, stage, policy, "Ref", group, score)
        before = effect["own"] - effect["control"]
        after = effect["after"] - effect["later"]
        rows.append(
            {
                **effect,
                "batch": b,
                "beforeGap": before,
                "afterGap": after,
                "reversed": before * after < 0,
            }
        )
        if b == "2":
            totals[scope][effect["known"]] += 1
    for key, counts in sorted(totals.items()):
        require(key not in seen, "duplicate record")
        prior.append(
            {
                "scope": key,
                "n": sum(counts.values()),
                **{k: counts[k] for k in changes.LABELS},
            }
        )
    require(len(rows) == 1602 and len(totals) == 138, "missing comparisons")
    return {"pairs": rows, "history": prior}


def build(out=None):
    compendium.build()
    axe.build()
    dragon.build()
    files = (
        compendium.PUBLIC / "evidence.json",
        axe.PUBLIC / "evidence.json",
        dragon.PUBLIC / "evidence.json",
        dragon.SOURCE.PUBLIC / "evidence.json",
    )
    proof = {
        "sources": {f.parent.name: sha(f.read_bytes()) for f in files},
        "program": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }
    tab = tables()
    if out is None:
        stored = json.loads((PUBLIC / "evidence.json").read_bytes())
        checks = stored.pop("files")
        require(stored == proof, "source changed")
        for (key, values), (f, n, h) in zip(tab.items(), checks, strict=True):
            require(
                f == key + (".csv.gz" if key == "pairs" else ".csv")
                and n == len(values)
                and h == sha((PUBLIC / f).read_bytes())
                and data(PUBLIC / f)
                == [{k: str(v) for k, v in q.items()} for q in values],
                "changed pair",
            )
        return
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "outside"
    )
    out.mkdir()
    proof["files"] = [save(out, k, v, compress=k == "pairs") for k, v in tab.items()]
    (out / "evidence.json").write_bytes(encode(proof))
    print(proof["files"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
