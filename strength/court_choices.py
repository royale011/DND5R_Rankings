"""Browser view of the recorded assignment and investigation choices."""

import json
import sys
from pathlib import Path

from .adventure import court_report as court
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/court.html"
SOURCE = ROOT / "strength/weight-preview/court.html"
COLUMNS = (
    "n",
    "entered",
    "heard",
    "scout",
    "opened",
    "read",
    "examined",
    "disrupted",
    "relief",
    "studySeconds",
    "nodes",
    "received",
    "complete",
    "viaBooks",
)


def bundle(folder=court.PUBLIC):
    court.verify(folder)
    book = {}
    for t in data(folder / "scenarios.csv"):
        group = "|".join(t[k] for k in ("policy", "source", "dispatch", "part"))
        pair = book.setdefault(group, {})
        require(t["tactic"] not in pair, "duplicate")
        pair[t["tactic"]] = {k: int(t[k]) for k in COLUMNS}
    require(
        len(book) == 90
        and all(set(v) == {"defend-chase", "chase"} for v in book.values()),
        "missing display",
    )
    return book


def render():
    template = SOURCE.read_text()
    require(template.count("@@COURT@@") == 1, "template")
    return template.replace(
        "@@COURT@@", json.dumps(bundle(), separators=(",", ":"), sort_keys=True)
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale page")
    else:
        Path(sys.argv[1]).write_bytes(render())
