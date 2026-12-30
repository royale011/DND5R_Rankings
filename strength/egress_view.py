"""Compact first-treatment contrasts. Stored separately from the rating coefficients."""

import csv
import json
from itertools import product

from .storage import ROOT, checksum

DIRECTORY = ROOT / "docs/work-notes/egress-20261219/order"
SAMPLES = ("six", "four")
RULES = ("spare", "treated", "wall", "public")
METRICS = ("buddySafe", "leadSafe", "bothOut", "delivered")


def dataset(directory=DIRECTORY):
    audit = json.loads((directory / "audit.json").read_bytes())
    file = directory / "joint.csv"
    size, h = {k: (n, d) for k, n, d in audit["files"]}[file.name]
    if audit["formal"] is not False or checksum(file) != h:
        raise ValueError("review the conditional sample")
    with file.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != size:
        raise ValueError("incomplete evidence")
    options = {}
    for row in rows:
        tag = row["rule"]
        if tag not in RULES:
            continue
        key = "/".join(row[x] for x in ("sample", "grid", "plan", "cue", "next"))
        count = int(row["n"])
        item = options.setdefault(key, {"n": count})
        stats = [int(row[x]) for x in METRICS]
        if (
            tag in item
            or count != item["n"]
            or not 0 <= stats[2] <= min(stats[:2])
            or any(x > count or x < 0 for x in stats)
        ):
            raise ValueError("unmatched treatment")
        item[tag] = stats
    expected = set()
    for keys in product(
        SAMPLES, ("square", "alternating"), ("restDivine", "restStone", "stone"), ("quietCall", "distress")
    ):
        prefix = "/".join(keys)
        all_, patient, guard = (options[prefix + "/" + part] for part in ("all", "patient", "guards"))
        expected.update(prefix + "/" + k for k in ("all", "patient", "guards"))
        if not (
            patient["public"] == patient["treated"]
            and guard["public"] == guard["spare"]
            and all_["n"] == patient["n"] + guard["n"]
        ) or any(all_[k] != [a + b for a, b in zip(patient[k], guard[k], strict=True)] for k in RULES):
            raise ValueError("different denominators or hidden foresight")
    if (
        set(options) != expected
        or sum(x["n"] for key, x in options.items() if key.endswith("/all")) != audit["count"]
    ):
        raise ValueError("missing role group")
    return options
