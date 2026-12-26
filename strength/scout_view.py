"""Rebuild the offline 1A scout comparison from verified public tables."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import scout_report as source
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/scout.html"
TEMPLATE = ROOT / "strength/weight-preview/scout.html"


def payload(folder=source.PUBLIC):
    meta = source.verified(folder)
    values = {}
    for x in source.rows("summary", folder):
        if x["panel"] != "all":
            continue
        k = "/".join(x[v] for v in ("level", "grid", "loss", "policy"))
        require(k not in values, "duplicate condition")
        fields = (
            "n",
            "full",
            "ref",
            "net",
            "cargoPart",
            "guidePart",
            "low",
            "high",
            "observedLow",
            "observedHigh",
            *(
                s + "_" + t
                for s in ("full", "ref")
                for t in (
                    "cargo",
                    "hostage",
                    "village",
                    "dead",
                    "unknown",
                    "selfSafe",
                    "othersSafe",
                )
            ),
        )
        values[k] = {a: float(F(x[a])) for a in fields if x[a]}
    events = {}
    for x in source.rows("events", folder):
        key = "/".join(x[v] for v in ("level", "grid", "loss", "policy", "side"))
        group = events.setdefault(key, {})
        require(x["event"] not in group, "duplicate event")
        group[x["event"]] = [
            float(F(x[k])) for k in ("n", "entered", "hostage", "meet", "wantedBack")
        ]
    require(
        len(values) == 4 * (len(source.table.ARM) * len(source.table.PROTOCOL) + 3)
        and all(sum(v[0] for v in a.values()) in (64, 512) for a in events.values()),
        "missing case",
    )
    timing = {}
    for t in source.rows("timing", folder):
        if t["driver"] != "all" or t["side"] != "full":
            continue
        key = "/".join(t[k] for k in ("level", "grid"))
        timing.setdefault(key, {})[t["action"]] = {
            k: float(F(t[k]))
            for k in ("n", "arrived", "hostage", "denFirst", "village", "dead")
        }
    require(
        len(timing) == 4
        and all(
            len({v["n"] for v in timing[k].values()}) == 1
            and set(timing[k])
            == (
                {"later", "now", "reserve", "carry"}
                if k.startswith("2/")
                else {"later", "now"}
            )
            for k in timing
        ),
        "missing conditional sample",
    )
    return {
        "defaultGrid": meta["primary"],
        "totals": values,
        "events": events,
        "timing": timing,
    }


def render(folder=source.PUBLIC):
    text = TEMPLATE.read_text()
    require(text.count("@@SCOUT@@") == 1, "missing data")
    return text.replace(
        "@@SCOUT@@",
        json.dumps(
            payload(folder), ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(render(*[Path(s) for s in sys.argv[2:]]))
    else:
        require(PAGE.read_bytes() == render(), "regenerate 1A scout panel")
