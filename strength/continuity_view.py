"""Static reader. No new weights or probability assigned to alternative groups."""

import argparse
import json
from pathlib import Path

from .adventure import continuity_report as report
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .storage import ROOT

VIEW = ROOT / "strength/weight-preview/continuity.html"
PAGE = ROOT / "docs/weight-preview/continuity.html"


def model(folder=report.PUBLIC):
    m = report.public(folder)
    data = {}
    for task in ("kas", "chime"):
        for r in rows(folder / (task + ".csv")):
            key = "/".join(r.pop(k) for k in ("grid", "second", "plan", "phase", "rule"))
            fields = {k: int(v) for k, v in r.items()}
            if task == "kas":
                require(key not in data and fields["admitted"] <= fields["n"], "duplicate setup")
                data[key] = fields
            else:
                require(
                    key in data and data[key]["admitted"] == fields["admitted"] and "anyone" not in data[key],
                    "wrong opportunity",
                )
                data[key].update(fields)
    require(len(data) == 432 and all("anyone" in r for r in data.values()), "missing route plans")
    visits = [x for x in rows(folder / "column.csv") if x["origin"] == "camp" and x["test"] == "faces"]
    require(len(visits) == 40, "faces")
    offers = {k: [int(x["received"]) for x in visits if x["role"] == k] for k in ("rogue", "warlock")}
    return {"table": data, "main": m["grid"]["primary"], "offers": offers}


def render(folder=report.PUBLIC):
    html = VIEW.read_text()
    require(html.count("@@DATA@@") == 1, "one data payload required")
    return html.replace("@@DATA@@", json.dumps(model(folder), separators=(",", ":"))).encode()


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--output", type=Path)
    out = args.parse_args().output
    if out:
        out.write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "regenerate the comparison")
