"""Reopen only an actual decision point, before the investigation die is drawn."""

import sys
from pathlib import Path

from . import scout_runs as field
from .chain_catalog import require
from .ritual_trials import load

OPTIONS = ("strict", "quiet", "escape")
GROUPS = (
    ("together", "main"),
    ("equal", "1"),
    ("equal", "2"),
    ("resupply", "main"),
    ("resupply", "1"),
    ("resupply", "2"),
)


def hit(x, style):
    s = x.get("survey")
    if not s:
        return False
    require(x["q"]["recon"] == "standard", "not the parent")
    if style == "strict":
        # Strict: the chapter roll governs surprise only. No free look without contact.
        return s["plan"] == "signal-back" and not s["outbound"]["seen"]
    if style == "quiet":
        return s["outcome"] == "inbound"
    if style == "escape":
        return (
            s["outcome"] in ("inbound", "outbound")
            and s["plan"] == "signal-back"
            and not s["disengage"]
        )
    raise ValueError(style)


def inputs(rows, style):
    return [dict(x["q"], recon=style) for x in rows if hit(x, style)]


def folder(work, parent):
    return work / ("risk" if parent == "resupply" else "whole") / parent


def run(work, n, style, only):
    require(style in OPTIONS, "unknown policy")
    for parent, k in GROUPS:
        if only and parent not in only:
            continue
        root = folder(work, parent)
        codes = load(root, "links")
        out = work / style / parent
        q = inputs(load(root, "aid-" + k), style)
        if not q:
            continue
        tag = "aid-" + k
        rows = field.old.launch(out, root, tag, codes[tag], q, n)
        for stage, qs in field.faces(rows).items():
            label = stage + "-" + k
            if qs:
                field.old.launch(out, root, label, codes[label], qs, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4:])
