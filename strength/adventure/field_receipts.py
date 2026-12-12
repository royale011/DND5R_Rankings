"""Set-wise join to the signed original gaps. A purchase does not pay for casting."""

import argparse
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from . import field_origins, origin_rollup
from .field_profiles import require
from .live_pilot import ROOT, encode, sha, write
from .source_census import stamp


@lru_cache(maxsize=32)
def _document(path, digest):
    real = (ROOT / path).resolve()
    require(real.is_relative_to(ROOT / "5etools-src/data/class"), "not a public class print")
    raw = real.read_bytes()
    require(sha(raw) == digest, "changed feature source")
    return json.loads(raw)


def _resolve(ref):
    require(type(ref) is dict and ref.get("visibility") == "public", "missing public reference")
    doc = _document(ref["path"], ref["sha256"])
    for part in ref["pointer"].split("/")[1:]:
        doc = doc[int(part)] if isinstance(doc, list) else doc[part]
    return doc


def _earliest(row, proof, rank, level):
    origin = _resolve(row["base"])
    feat = _resolve(proof["opportunityRef"])
    magic = _resolve(proof["prerequisiteRef"])
    owner = origin["name"]
    at = proof["acquiredAt"]
    require(
        owner == row["key"].split("/")[0]
        and feat["name"] == "Ability Score Improvement"
        and feat["level"] == at
        and magic["name"] in ("Spellcasting", "Pact Magic")
        and magic["level"] <= at
        and all(x["className"] == owner and x["source"] == origin["source"] for x in (magic, feat)),
        "foreign feature, level or class",
    )
    tables = origin["classTableGroups"]
    if owner == "Warlock":
        (table,) = [q["rows"] for q in tables if q["colLabels"][-1] == "Slot Level"]
        unlock = next(
            (i for i in range(at, level + 1) if table[i - 1][-1] >= rank and table[i - 1][-2] > 0), None
        )
    else:
        (table,) = [q["rowsSpellProgression"] for q in tables if "rowsSpellProgression" in q]
        unlock = next((i for i in range(at, level + 1) if any(table[i - 1][rank - 1 :])), None)
    slot = proof["acquisitionSlotRowRef"]
    require(
        slot["path"] == row["base"]["path"]
        and slot["pointer"].endswith("/" + str(at - 1))
        and _resolve(slot) == table[at - 1],
        "wrong actual slot row",
    )
    return unlock


def verified(rows, level):
    require(
        rows["level"] == level
        and rows["edition"] == field_origins.EDITION
        and rows["rankingEligible"] is False
        and rows["paymentAuthority"] is False,
        "unbound publication receipt",
    )
    for r in rows["rows"]:
        require(r["level"] == level, "mismatched selection level")
        if "gap" in r:
            continue
        for name, item in r["found"].items():
            source = rows["prints"][name]
            origin = item["origin"]
            require(
                origin == source["origin"]
                and source["sourceRef"]["visibility"] == "public"
                and len(item["opens"]) == len(r[origin]) == r["registered"] > 0,
                "missing feat or trajectory",
            )
            for start, proof in zip(item["opens"], r[origin], strict=True):
                if source["rank"]:
                    require(
                        _earliest(r, proof, source["rank"], level) == start, "not the first legal spell level"
                    )
                else:
                    require(
                        start == proof["acquiredAt"] == 1
                        and name in proof["selectedCantrips"]
                        and proof["otherPaidFeat"] == "Fey Pact",
                        "foreign cantrip or payment",
                    )
                require(
                    proof["acquiredAt"] <= start <= level
                    and (
                        proof.get("opportunityRef")
                        if source["rank"]
                        else proof.get("cost") == "background-exchange"
                    ),
                    "unpaid or premature acquisition",
                )
        yield r


def summarize(census, course, additions):
    baseline = origin_rollup.merge(census, course / "known", course / "feat", course / "pact")
    record = ROOT / "docs/work-notes/adventure-policy-evidence/coverage-20261212/origins.json"
    require(encode(baseline) == encode(json.loads(record.read_bytes())), "prior signed counts changed")
    old = defaultdict(set)
    for kind in ("feat", "pact"):
        options, _ = origin_rollup.secondary(course / kind, kind, baseline["baseline"])
        for k, d in options.items():
            old[k].update(d["found"])
    manifest = json.loads((additions / "manifest.json").read_bytes())
    require(
        manifest["program"] == sha(Path(field_origins.__file__).read_bytes())
        and set(manifest["files"]) == set(map(str, range(1, 21))),
        "incomplete extended feat sweep",
    )
    proofs = {}
    gaps = Counter()
    for lv in range(1, 21):
        data = (additions / (str(lv) + ".json")).read_bytes()
        require(sha(data) == manifest["files"][str(lv)], "changed additional evidence")
        for r in verified(json.loads(data), lv):
            k = (r["key"], lv, r["f"], r["a"])
            require(k not in proofs, "duplicate address")
            proofs[k] = (r["input"], r["profile"], set(r["found"]))
            gaps.update(r["gaps"].values())
    extra = Counter()
    by_class = defaultdict(Counter)
    missing = Counter()
    totals = Counter()
    cases = set()
    for group in json.loads((course / "known/plan.json").read_bytes())["groups"].values():
        for req in group:
            key = stamp(req)
            require(key not in cases, "duplicate historical record")
            cases.add(key)
            case = json.loads((course / "known/cases" / (key + ".json")).read_bytes())
            identity = req["identity"]
            for row in case["details"]:
                k = identity, req["level"], row["family"], row["alternative"]
                left = set(row["original"]) - set(row["located"]) - old[k]
                add = set()
                if k in proofs:
                    p, profile, found = proofs[k]
                    require(
                        p == case["proof"]["input_sha256"] and profile == row["profile"],
                        "different historical choice",
                    )
                    add = left & found
                residual = left - add
                missing.update(residual)
                extra.update(add)
                delta = dict(
                    originalMissing=len(left),
                    newlyExplained=len(add),
                    remaining=len(residual),
                    previouslyUnresolved=int(bool(left)),
                    nowClear=int(bool(left and not residual)),
                    stillOpen=int(bool(residual)),
                )
                totals.update(delta)
                by_class[identity.split("/")[0]].update(delta)
    require(
        totals["originalMissing"] == baseline["totals"]["unresolvedNames"]
        and totals["previouslyUnresolved"] == baseline["totals"]["optionsWithUnresolved"],
        "cannot reproduce earlier denominator",
    )
    return dict(
        baseline=sha(record.read_bytes()),
        program=sha(Path(__file__).read_bytes()),
        proof=manifest,
        byClass=by_class,
        totals=totals,
        additional=extra,
        remaining=missing,
        deferred=gaps,
        rankingEligible=False,
        paymentAuthority=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("census", "course", "additions", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    data = summarize(a.census, a.course, a.additions)
    write(a.out, encode(data))
    print(data["totals"], data["additional"], data["remaining"].most_common(10))
