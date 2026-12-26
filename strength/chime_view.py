"""The comparison table keeps the two readings and the two parties separate."""

import argparse
import json
from pathlib import Path

from .adventure import chime_report as report
from .adventure import veor_results as results
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .storage import ROOT

UI = ROOT / "strength/weight-preview/chime.html"
PAGE = ROOT / "docs/weight-preview/chime.html"


def model(folder=report.PUBLIC):
    report.public(folder)

    def byfile(file, labels, sizes):
        result = {}
        for item in rows(folder / file):
            if item.get("test") in ("base", "pressure"):
                continue
            k = "/".join(item.pop(x) for x in labels.split())
            require(k not in result, "duplicate setting")
            result[k] = {key: int(item[key]) for key in sizes.split()}
        return result

    final = byfile(
        "ritual.csv",
        "test plan rule mode enemy part",
        "n entered won paid weak resisted down limit empty slain lost spell counters form ray bard",
    )
    kas = byfile("steal.csv", "phase plan mode bearer part", "n used exiled heard known other extra minus")
    require(len(kas) == 144 and len(final) == 222, "partial view")
    results.public()

    def risk_table(file):
        table = {}
        for item in rows(results.PUBLIC / (file + ".csv")):
            if file == "targets" and item.pop("order") != "swap":
                continue
            key = "/".join(item.pop(x) for x in ("plan", "enemy", "part"))
            require(key not in table, "duplicate pairing")
            table[key] = {k: v if k == "baseline" else int(v) for k, v in item.items()}
        return table

    risk, paired, ties = map(risk_table, ("summary", "paired", "targets"))
    for k, pair in paired.items():
        _, end = k.split("/", 1)
        comp = pair["baseline"] + "/" + end
        require(risk[k]["entered"] == risk[comp]["entered"] == pair["n"] > 0, "different denominators")
    require(
        len(risk) == len(results.trial.PLANS) * 6
        and len(paired) == len(results.PAIRS) * 6
        and len(ties) == len(results.targets.SAMPLE) * 6,
        "incomplete risk panel",
    )
    return {"cave": final, "tower": kas, "risk": risk, "paired": paired, "ties": ties}


def render(folder=report.PUBLIC):
    s = UI.read_text()
    require(s.count("@@DATA@@") == 1, "payload")
    return s.replace("@@DATA@@", json.dumps(model(folder), separators=(",", ":"))).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        args.output.write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "rebuild the chime page")
