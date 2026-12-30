"""Read the paired L27 observations and the separate full-panel estimates."""

import csv
import gzip
import json
from collections import Counter, defaultdict
from itertools import product

from .storage import ROOT, checksum

DIRECTORY = ROOT / "docs/work-notes/rally-20261219"
SAMPLES = {"rounds": "six", "mirror": "four"}
RULES = ("restDivine", "restStone", "stone")
MODES = ("square", "alternating")
POLICIES = ("distress", "quietCall", "sequential", "wait", "call", "watch", "pair", "solo", "together")
MEASURES = ("delivered", "returned", "selfSafe", "otherSafe", "outside")


def dataset(directory=DIRECTORY):
    audit = json.loads((directory / "audit.json").read_bytes())
    if (
        audit["formal"] is not False
        or audit["weightsChanged"] is not False
        or audit["maps"] != {"primary": "square", "quarantined": {}}
    ):
        raise ValueError("recheck replay")
    files = {name: (n, h) for name, n, h in audit["files"]}

    def rows(k):
        name = k + ".csv.gz"
        n, h = files[name]
        path = directory / name
        if checksum(path) != h:
            raise ValueError("changed observations " + name)
        with gzip.open(path, "rt", encoding="utf-8-sig") as f:
            data = list(csv.DictReader(f))
        if len(data) != n:
            raise ValueError("missing cases")
        return data

    def key(r):
        return "/".join([r[k] for k in ("sample", "mode", "plan", "policy")])

    posted = defaultdict(Counter)
    points = {}
    seen = set()
    for r in rows("posted"):
        tag = key(r)
        if (tag, r["path"]) in seen:
            raise ValueError("duplicate role")
        seen.add((tag, r["path"]))
        posted[tag].update(
            {
                f: int(r[f])
                for f in (
                    "n",
                    "delivered",
                    "returned",
                    "leadDeath",
                    "buddyDeath",
                    "leadOutside",
                    "buddyOutside",
                    "raised",
                )
            }
        )
    for r in rows("net"):
        if r["metric"] not in MEASURES:
            continue
        entry = (key(r), r["metric"], r["identity"])
        value = float(r["net"])
        if entry in points or not -100 <= float(r["low"]) <= value <= float(r["high"]) <= 100:
            raise ValueError("bad range")
        points[entry] = [round(float(r[k]), 6) for k in ("net", "low", "high")]
    result = {}
    for sample, mode, plan in product(SAMPLES, MODES, RULES):
        prefix = "/".join((SAMPLES[sample], mode, plan))
        options = {}
        for policy in POLICIES:
            tag = prefix + "/" + policy
            if {path for k, path in seen if k == tag} != set(audit["paths"]):
                raise ValueError("missing path")
            item = posted[tag]
            if not 0 <= item["returned"] <= item["delivered"] <= item["n"] or any(
                item[part + "Outside"] + item[part + "Death"] > item["n"] for part in ("lead", "buddy")
            ):
                raise ValueError("lost roles")
            options[policy] = {
                "team": dict(item),
                "point": {m: [points[tag, m, cls] for cls in ("Bard", "Wizard")] for m in MEASURES},
            }
        if len({v["team"]["n"] for v in options.values()}) != 1:
            raise ValueError("different volunteers")
        result[f"{sample}/{mode}/{plan}"] = options
    return result
