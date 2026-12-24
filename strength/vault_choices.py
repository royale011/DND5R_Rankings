"""Reconstruct the offline 2E information and reaction explorer from verified counts."""

import json
import sys
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.vault_report import PUBLIC
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/vault.html"
SOURCE = ROOT / "strength/weight-preview/vault.html"


def values(folder=PUBLIC):
    days = {}
    for row in data(folder / "summary.csv"):
        key = "/".join(row[k] for k in ("mode", "block", "part", "arm"))
        require(
            key not in days
            and int(row["full"]) <= int(row["handoff"]) <= int(row["n"]),
            "wrong count",
        )
        days[key] = {
            k: int(row[k])
            for k in (
                "n",
                "full",
                "high",
                "dead",
                "shield",
                "averted",
                "additional",
                "missedPayment",
                "upcast",
            )
        }
    west = {}
    for row in data(folder / "repeat.csv"):
        key = "/".join(row[k] for k in ("mode", "block", "plan"))
        require(
            key not in west
            and int(row["n"]) == (16 if row["block"] == "repeats" else 48),
            "wrong trial",
        )
        west[key] = {k: int(row[k]) for k in ("n", "full", "link", "deaths")}
    require(
        len(west) == 16
        and all(
            (
                {k.split("/")[1] for k in days if k.startswith(ruler + "/")}
                == {"all", "disclosure", "defense", "reply", "new", "adjusted"}
            )
            for ruler in ("square", "alternating")
        ),
        "missing cohorts",
    )
    for row in data(folder / "melee.csv"):
        if row["retry"] == "0":
            continue
        k = "/".join(
            [row["mode"], "melee", row["choice"] if row["offset"] == "0" else "shift"]
        )
        agg = west.setdefault(k, {"n": 0, "full": 0, "link": 0, "deaths": 0})
        agg["n"] += 1
        agg["full"] += int(row["full"])
        agg["link"] += int(row["linked"]) > 0
        agg["deaths"] += int(row["death"])
    require(
        len(west) == 22
        and all(v["n"] == 16 for k, v in west.items() if "/melee/" in k),
        "missing charge",
    )
    return {"west": west, "days": days}


def render(source=SOURCE, folder=PUBLIC):
    text = source.read_text()
    require(text.count("@@VAULT@@") == 1, "stale template")
    return text.replace(
        "@@VAULT@@", json.dumps(values(folder), separators=(",", ":"), sort_keys=True)
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "preview changed")
