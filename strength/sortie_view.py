"""Read-only, offline comparison of actual garrison, handoff and preparation outcomes."""

import argparse
import json
from pathlib import Path

from .adventure import sortie_report as report
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .lifeline_view import labels
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/sortie.html"
UI = Path(__file__).parent / "weight-preview/sortie.html"
KEYS = {
    "roster": (
        "team",
        "personal",
        "others",
        "dead",
        "open",
        "joined",
        "arrival",
        "out",
        "capable",
        "paid",
        "scroll",
        "slot",
        "on",
        "arrived",
        "returnClear",
        "returnMet",
        "encounter",
        "clear",
        "restored",
        "taken",
        "wake",
        "window",
        "missionPP",
        "teamPP",
        "lowerPP",
        "upperPP",
    ),
    "briefing": ("team", "teamNet", "patrol", "patrolNet", "ez", "ezNet", "joined", "joinedNet"),
    "lock": (
        "held",
        "bought",
        "ready",
        "loan",
        "subject",
        "edge",
        "try1",
        "try1Net",
        "try3",
        "try3Net",
        "try10",
        "try10Net",
    ),
}


def model(folder=report.PUBLIC):
    signed = report.public(folder)
    label = labels()
    sheets = {}
    menu = {}
    for sheet, count in (("roster", 548), ("pilot", 15), ("briefing", 16), ("lock", 16)):
        tab = sheets[sheet] = {}
        data = rows(folder / (sheet + (".csv" if sheet in report.SMALL else ".csv.gz")))
        columns = KEYS.get(sheet, KEYS["roster"])
        for r in data:
            n, extra = r["identity"], r.get("variant", "")
            tag = n + "@" + extra
            name, _, src = label[n]
            name = name.removesuffix("总评")
            if "/" in n and not n.startswith("build:"):
                name += " · " + src
            if extra not in ("", "default"):
                name += " · " + extra
            menu[tag] = name
            series = tab.setdefault(tag, {}).setdefault(r["mode"], {})
            require(r["plan"] not in series and int(r["n"]) == (7436 if n == "13" else 572), "wrong row")
            series[r["plan"]] = [float(r[k]) if "." in r[k] else int(r[k]) for k in columns]
        require(len(tab) == count, "missing identity")
    return {"sheets": sheets, "labels": menu, "cols": KEYS, "rule": signed["grid"]["selection"]["primary"]}


def render(folder=report.PUBLIC):
    template = UI.read_text()
    require(template.count("@@MODEL@@") == 1, "missing placeholder")
    return template.replace(
        "@@MODEL@@",
        json.dumps(model(folder), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    text = render()
    if args.output:
        args.output.write_bytes(text)
    else:
        require(PAGE.read_bytes() == text, "rebuild sortie page")
    print(len(text))
