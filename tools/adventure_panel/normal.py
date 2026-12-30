"""Use the 143 frozen class-weighted members only. No ranked output."""

import json
import lzma
import math
import sys
from fractions import Fraction as F
from pathlib import Path

import paired as p
import project as pj
import relative as rr

from strength import holdout as h
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.bands import band, band_at
from strength.contracts import TEAMS, Term
from strength.percentiles import Reference, approved, class_weights
from strength.scoring import Replayed, Scores


def collect(root, stage):
    recipe, plan = rr.plan(stage)
    require(
        len(plan) == 130 * len(rr.levels(stage))
        and len(recipe) == 143 * len(rr.levels(stage)),
        "incomplete panel",
    )
    jobs = json.loads((root / "jobs.json").read_bytes())
    require([(co, k, l) for i, k, co, l, s in jobs] == plan, "missing inputs")
    evidence = []
    for i, k, co, l, stamp in jobs:
        proof = p.read(root / f"out/{i}.gz")
        require(
            (
                proof["co"],
                proof["key"],
                proof["level"],
                proof["source"],
                proof["rankEligible"],
            )
            == (co, k, l, stamp, False),
            "unexpected bank row",
        )
        evidence.append(proof)
    return evidence


def prices(entries, panel, stage):
    expected = rr.plan(stage)[1]
    require(
        [(v["co"], v["key"], v["level"]) for v in entries] == expected,
        "reference is not complete",
    )
    under = p.indexed(panel["entries"])
    arms = {
        k: {a: F(w) for a, w in record.items()} for k, record in panel["shares"].items()
    }
    new = {}
    for (key, lv, d, t, s), v in under.items():
        if lv in rr.levels(stage):
            new[0, key, lv, d, t, p.SEEDS.index(s)] = float(p.sums(v, arms[key])[2])
    for m in entries:
        co, name, lv = m["co"], m["key"], m["level"]
        seeds = h.CONFIRMS["publisher" if co else "official"]
        wt = {a: F(str(w)) for a, w, s, v in m["total"]}
        require(
            sum(wt.values()) == 1
            and set(wt) <= {"base", "paid"}
            and len(wt) == len(m["total"]),
            "bad preparation mass",
        )
        for a, w, s, v in m["total"]:
            require(
                [r[:3] for r in v]
                == [
                    [d, t, b]
                    for d in range(5 * stage - 5, 5 * stage)
                    for t in TEAMS
                    for b in seeds
                ]
                and all(0 <= r[3] <= 1 + 1e-10 for r in v),
                "missing paired trials",
            )
        for i, (d, t, s, *_) in enumerate(m["total"][0][-1]):
            index = co, name, lv, d, t, seeds.index(s)
            require(index not in new, "duplicated result")
            new[index] = math.fsum(
                r[i][3] * float(wt[a]) for a, w, src, r in m["total"]
            )
    return new


def references(evidence, panel, account, stage):
    book, _ = approved()
    classes = {v["identity"]: v["class"] for v in book["official_subclasses"]}
    matrix = Scores(account, include_keys=set(classes))
    old = matrix.evaluate()
    require(
        all(
            old[v["identity"], stage].primary.continuous == v["scores"][stage - 1]
            for v in book["official_subclasses"]
        ),
        "reference snapshot drift",
    )
    replacements = prices(evidence, panel, stage)
    route = rr.plan(stage)[0]
    site = {
        (k, l): share
        for k, s, l, c, _, a, share in h.read(h.INPUT / "scope.json")["shelves"]
        if k in classes and s == "same" and l in rr.levels(stage)
    }
    require(
        set(site) == set(route) and not any(site.values()),
        "scenario mixtures require a joint rerun",
    )
    replay = Replayed()
    for (name, lv), slots in route.items():
        require(
            sum(w for c, k, w in slots) == 1 and sum(w for c, k, w in slots if c) == 0,
            "publisher family not cancelled",
        )
        for j, t in enumerate(TEAMS):
            revised = []
            for term in matrix.level_terms(name, lv, "standard", t):
                if term.group != "days":
                    continue
                di = int(term.term_id.split(".")[1])
                prior = []
                now = []
                for rep in (0, 1):
                    pos = (di - (stage - 1) * 5) * 4 + 2 * j + rep
                    corpus = h.physical(lv)

                    def value(c, k, corpus=corpus, pos=pos):
                        return corpus[h.key(c, k, "standard")][0][pos][0]

                    prior.append(
                        math.fsum(
                            w * (value(co, key) - value(co, "Ref"))
                            for co, key, w in slots
                        )
                    )
                    # The external parent correction uses the very same replacement.
                    # Subtract the official reference only after cancelling the two
                    # external readings for the subclass and its matching base class.
                    now.append(
                        math.fsum(
                            w * replacements[co, key, lv, di, t, rep]
                            for co, key, w in slots
                        )
                        - replacements[0, "Ref", lv, di, t, rep]
                    )
                require(
                    abs(term.raw_seat_pp - 50 * sum(prior)) < 2e-8
                    and term.default_weight == 0.1,
                    "old reference not recovered",
                )
                revised.append(
                    Term(term.term_id, "days", 50 * sum(now), term.default_weight)
                )
            require(len(revised) == 5, "missing signed term")
            common, other = (
                [r for r in matrix.level_terms(name, lv, z, t) if r.group == "days"]
                for z in ("standard", "setting")
            )
            require(common == other, "scenario mixture is not a copy")
            for z in ("standard", "setting"):
                replay.terms[name, lv, z, t, "days"] = tuple(revised)
    updated = matrix.evaluate(replayed=replay)
    require(
        all(values.primary.environment == "standard" for values in updated.values()),
        "unknown environment",
    )
    scored = {k: updated[k, stage].primary.continuous for k in classes}
    ref = Reference.make(scored, class_weights(classes), highest_is_100=True)
    start = {k: old[k, stage].primary.continuous for k in classes}
    rows = {}
    for k in sorted(classes):
        a, b = start[k], scored[k]
        rows[k] = outcome(k, a, b, ref, stage)
    return rows, ref


def outcome(k, a, b, ref, stage):
    before = band(stage, a)
    fixed = band(stage, b)
    pct = ref.percentile(b)
    relative = band_at(stage, b, pct)
    return {
        "身份": k,
        "阶段": stage,
        "旧分": pj.dec(a),
        "变化": pj.dec(b - a),
        "旧档": before,
        "固定界线对照": fixed,
        "同步移动对照": relative,
        "同步位置": pj.dec(pct),
        "固定跨线": before != fixed,
        "同步跨线": before != relative,
        "rankEligible": False,
    }


def save(folder, account, roots):
    panel = json.loads(lzma.decompress((folder / "results.json.xz").read_bytes()))
    out = []
    bank = {}
    for stage, root in enumerate(roots, 1):
        evidence = collect(root, stage)
        values, _ = references(evidence, panel, account, stage)
        for group in [list(values), list(rr.SUBJECTS)]:
            rows = [values[k] for k in group]
            print(
                stage,
                len(rows),
                sum(r["固定跨线"] for r in rows),
                sum(r["同步跨线"] for r in rows),
                flush=True,
            )
        out.extend(values.values())
        bank[stage] = evidence
    require(len(out) == 572, "incomplete reference")
    (folder / "reference.csv").write_bytes(pj.csv_bytes(out))
    (folder / "reference.json.xz").write_bytes(
        lzma.compress(encode({"entries": bank, "rankEligible": False}), preset=4)
    )


if __name__ == "__main__":
    save(Path(sys.argv[1]), Path(sys.argv[2]), list(map(Path, sys.argv[3:])))
