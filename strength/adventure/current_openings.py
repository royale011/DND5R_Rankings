"""Load the already selected version of each build before projecting a local capability."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.adventure import career_continuity as career
from strength.adventure import local_mix as mix
from strength.adventure import opening_index as index
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/current-openings-20261227"
FAMILIES = ROOT / "docs/work-notes/local-mix-20261226/families.csv.gz"


def revise(root, k, lv, v, group):
    checked = index.named_cards.card(root / "cards", k, lv, v)
    require(
        len(group) == 1
        and group[0][0] == 1
        and len(group[0][1]) == 1
        and index.sheet(checked, True) == group[0][1][0],
        "unverified build input",
    )
    return [[1, [index.sheet(career.current(checked), True)]]]


def records(root, level=None, *, audit=None):
    require(level is None or type(level) is int and 1 <= level <= 20, "level")
    signed = {
        (q["identity"], int(q["level"]), q["variant"]): q
        for q in data(FAMILIES)
        if level is None or int(q["level"]) == level
    }
    seen = set()
    controls = set()
    for k, role, lv, v, group in index.records(root):
        if level is not None and lv != level:
            continue
        key = k, lv, v
        if role == "build":
            old = group[0][1][0]
            group = revise(root, k, lv, v, group)
            if audit is not None:
                fresh = group[0][1][0]
                audit.append(
                    {
                        "identity": k,
                        "level": lv,
                        "variant": v,
                        "old": old["proof"],
                        "current": fresh["proof"],
                        "changed": old != fresh,
                        "fields": ",".join(
                            sorted(a for a in old if old[a] != fresh[a])
                        ),
                        "rankEligible": False,
                    }
                )
        if (k, v) == ("Ref", ""):
            require(
                lv not in controls and len(group) == 1 and group[0][0] == 1,
                "extra substitute",
            )
            controls.add(lv)
        else:
            require(
                key in signed
                and key not in seen
                and signed[key]["role"] == role
                and all(len(rows) == 1 for _, rows in group),
                "missing or duplicate member",
            )
            seen.add(key)
            shares = mix.shares((c["proof"], p) for p, (c,) in group)
            require(
                digest([[a, str(w)] for a, w in shares]) == signed[key]["digest"],
                "different opening menu",
            )
        yield k, role, lv, v, group
    require(
        seen == set(signed)
        and controls == ({level} if level is not None else set(range(1, 21))),
        "partial coverage",
    )


def build(root=None, out=None):
    proof = {
        "rankEligible": False,
        "files": {
            Path(f).name: sha(Path(f).read_bytes())
            for f in (
                __file__,
                career.__file__,
                career.celestial.__file__,
                index.__file__,
                mix.__file__,
                FAMILIES,
            )
        },
    }
    if root is None:
        stored = json.loads((PUBLIC / "evidence.json").read_bytes())
        audit = stored.pop("tables")
        require(stored == proof and len(audit) == 2, "read changed inputs")
        for (key, n, h), (p, count) in zip(
            audit, (("builds.csv", 200), ("levels.csv", 20)), strict=True
        ):
            require(
                key == p
                and n == count == len(data(PUBLIC / p))
                and h == sha((PUBLIC / p).read_bytes()),
                "wrong ledger",
            )
        return
    require(
        out is not None
        and not out.exists()
        and not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)),
        "external cache",
    )
    out.mkdir()
    audit = []
    groups = defaultdict(list)
    for k, role, lv, v, fam in records(root, audit=audit):
        groups[lv].append(digest([k, role, lv, v, fam]))
    require(
        len(audit) == 200
        and sum(t["changed"] for t in audit) == 19
        and sum(map(len, groups.values())) == 11160,
        "lost a career",
    )
    levels = [
        {
            "level": lv,
            "n": len(items),
            "signature": digest(items),
            "rankEligible": False,
        }
        for lv, items in sorted(groups.items())
    ]
    proof["tables"] = [save(out, "builds", audit), save(out, "levels", levels)]
    (out / "evidence.json").write_bytes(encode(proof))
    print(proof["tables"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
