"""Offline view of paired workshop histories. No score recalculation in the UI."""

import argparse
import json
from pathlib import Path

from .adventure import daystart_report as report
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/daystart.html"
UI = ROOT / "strength/weight-preview/daystart.html"


def model(folder=report.PUBLIC):
    signed = report.public(folder)
    table = {}
    for r in rows(folder / "overview.csv"):
        key = "/".join(r.pop(n) for n in ("case", "grid", "batch", "team"))
        require(key not in table, "duplicate row")
        table[key] = {k: int(v) for k, v in r.items()}
    keys = {
        f"{c}/{g}/{s}/{w}"
        for c in report.CASES
        for g in report.grid.MODES
        for s in ("all", "prior", "repeat")
        for w in report.GROUPS
    }
    require(set(table) == keys, "missing cells")
    return {"data": table, "main": signed["grid"]["primary"]}


def render(folder=report.PUBLIC):
    template = UI.read_text()
    require(
        template.count("@@TABLES@@") == 1 and all('value="' + k + '"' in template for k in report.CASES),
        "journey labels",
    )
    return template.replace("@@TABLES@@", json.dumps(model(folder), separators=(",", ":"))).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = render()
    if args.output:
        args.output.write_bytes(result)
    else:
        require(PAGE.read_bytes() == result, "stale day preview")
    print(len(result))
