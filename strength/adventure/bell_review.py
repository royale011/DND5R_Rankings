"""Join the three diagnostics without pooling encounter denominators."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import bell_results as bell
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .sortie_results import rows
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = bell.PUBLIC


def sources():
    result = {
        "bell": digest(bell.public()),
        "rankEligible": False,
        "script": sha(Path(__file__).read_bytes()),
    }
    for name in ("cave", "fields"):
        meta = json.loads((PUBLIC / (name + ".json")).read_bytes())
        require(
            not meta["rankEligible"]
            and all(sha((HERE / k).read_bytes()) == v for k, v in meta["code"].items()),
            "changed scene",
        )
        for file, n, checksum in meta["tables"]:
            require(n > 0 and sha((PUBLIC / file).read_bytes()) == checksum, "changed record")
        result[name] = digest(meta)
    return result


def history():
    data = rows(PUBLIC / "cave_pair.csv")
    checks = []
    variants = (("order", "draw"), ("draw", "compare"))
    for a, b in variants:
        for x in data:
            if x["mode"] != a:
                continue
            filters = ("arm", "key", "armor", "part")
            (y,) = [r for r in data if r["mode"] == b and all(r[k] == x[k] for k in filters)]
            require(x["n"] == y["n"], "changed party count")
            for key in ("gift", "home"):
                own, ref = (int(y[key + t]) - int(x[key + t]) for t in ("Full", "Ref"))
                checks.append(
                    {
                        **{k: x[k] for k in filters},
                        "old": a,
                        "new": b,
                        "metric": key,
                        "n": x["n"],
                        "own": own,
                        "ref": ref,
                        "net": own - ref,
                        "label": classify((own, own), (ref, ref)),
                    }
                )
    keys = ("arm", "key", "armor", "old", "new", "metric")
    for x in checks:
        z = [r for r in checks if all(r[k] == x[k] for k in keys)]
        require({y["part"] for y in z} == {"primary", "repeat", "all"}, "unpaired")
        x["repeat"] = int(len({y["label"] for y in z}) == 1)
    h = rows(PUBLIC / "history.csv")
    for k in ("gift", "home"):
        c = Counter(x["label"] for x in checks if x["metric"] == k and x["part"] == "all")
        h.append({"scope": "1B-choices-" + k, "n": sum(c.values()), **{v: c[v] for v in LABELS}})
    return h, checks


def scope():
    old = rows(bell.earlier.PUBLIC / "scope.csv")
    tests = {x["site"]: x for x in rows(PUBLIC / "comparison.csv") if x["part"] == "all"}
    review = []
    for r in old:
        if r["stage"] != "待修":
            continue
        k = r["card"].replace(".", "")
        stage = "下一批"
        if k == "1B":
            stage = "同场与替补"
        elif k in tests:
            stage = "已观察平手" if int(tests[k]["ties"]) else "未遇平手"
        review.append(
            {
                "site": r["card"],
                "current": stage,
                "path": r["path"],
                "line": r["line"],
                "finding": r["finding"],
            }
        )
    require(len(review) == 16, "changed previous checklist")
    return review


def build(dest):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "external record only")
    h, changes = history()
    dest.mkdir()
    m = {
        "sources": sources(),
        "files": [
            save(dest, "ledger", h),
            save(dest, "cave_changes", changes),
            save(dest, "progress", scope()),
        ],
    }
    (dest / "review.json").write_bytes(encode(m) + b"\n")
    print(digest(m))


def public():
    m = json.loads((PUBLIC / "review.json").read_bytes())
    require(m["sources"] == sources(), "stale review")
    for k, n, h in m["files"]:
        require(n > 0 and sha((PUBLIC / k).read_bytes()) == h, "broken index")
    return m


if __name__ == "__main__":
    build(Path(sys.argv[1]))
