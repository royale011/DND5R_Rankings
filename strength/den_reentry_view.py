"""An offline comparison of what Yeemik heard, the answer and the party's next choice."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import den_reentry_report as e
from .adventure.chain_catalog import require

SOURCE = ROOT / "strength/weight-preview/den-reentry.html"
PAGE = ROOT / "docs/weight-preview/den-reentry.html"


def decisions():
    rows = e.rows("decision")
    out = []
    for source in ("quiet", "volunteer"):
        group = [r for r in rows if r["trial"] == source]
        for answer in ("continue", "hold", ""):
            selected = [t for t in group if t["assent"] == answer]
            if not selected:
                continue
            require(
                all(t["life"][1] == t["saved"][1] == "D" for t in selected),
                "different baseline",
            )
            for key in ("life", "saved"):
                outcomes = "".join(t[key] for t in selected)
                out.append(
                    [
                        source,
                        answer,
                        key,
                        len(selected),
                        sum(int(v["route"] == "shaft") for v in selected)
                        if key == "life"
                        else 0,
                        outcomes.count("V"),
                        outcomes.count("D") - len(selected),
                        outcomes.count("?"),
                    ]
                )
    return out


def model():
    h = e.verified()
    keys = [
        "n",
        "activated",
        "met",
        "guard",
        "west",
        "pools",
        "stopped",
        "summit",
        "killed",
        "presented",
        "ransom",
        "released",
        "dhostage",
        "before",
        "after",
        "dsafe",
        "dselfSafe",
        "dothersSafe",
        "ddead",
        "dunknown",
        "openHostage",
    ]
    data = {}
    for r in e.rows("totals"):
        if r["mode"] != "listen":
            continue
        key = "|".join(
            r[k] for k in ("level", "grid", "part", "trial", "repeat", "side")
        )
        require(key not in data, "duplicate cell")
        data[key] = [float(F(r[k])) for k in keys]
    selected = {}
    for row in e.rows("changes"):
        if row["mode"] != "listen":
            continue
        key = "|".join(row[k] for k in ("level", "grid", "part", "trial", "repeat"))
        selected[key] = [
            float(F(row[k]))
            for k in ("before", "after", "delta", "affected", "low", "high")
        ]
    paths = {}
    for row in e.rows("records"):
        if (
            row["mode"] != "listen"
            or row["side"] != "ref"
            or row["seed"] != "227122060"
            or row["level"] != "2"
            or row["grid"] != "square"
            or row["trial"] != "confirm"
        ):
            continue
        paths[row["copy"]] = {
            k: row[k]
            for k in (
                "life",
                "end",
                "hostage",
                "speaker",
                "escort",
                "slots",
                "cut",
                "fork",
                "killed",
                "presented",
                "ransom",
                "summit",
            )
        }
    require(
        len(paths) == 8 and len(selected) == 324 and len(data) == 648,
        "incomplete panel",
    )
    return {
        "primary": h["primary"],
        "keys": keys,
        "totals": data,
        "changes": selected,
        "story": paths,
        "decisions": decisions(),
    }


def render():
    template = SOURCE.read_text()
    require(template.count("@@DATA@@") == 1, "missing data")
    return template.replace(
        "@@DATA@@",
        json.dumps(model(), ensure_ascii=False, separators=(",", ":"), allow_nan=False),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(render() == PAGE.read_bytes(), "stale return page")
    else:
        Path(sys.argv[1]).write_bytes(render())
