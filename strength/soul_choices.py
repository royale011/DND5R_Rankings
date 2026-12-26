"""Offline questions about the four confirmed calls. Never multiply unrelated contrasts."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from .adventure import soul_days as day
from .adventure import soul_reopen as recovery
from .adventure import soul_report as session
from .adventure import soul_scope as court
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/soul.html"
PAGE = ROOT / "docs/weight-preview/soul.html"


def values(
    sessions=session.PUBLIC,
    scope=court.PUBLIC,
    delivery=day.PUBLIC,
    watch=recovery.PUBLIC,
):
    def records(file, keys, fields, root=sessions, where=lambda x: True):
        rows = {}
        for x in data(root / (file + ".csv")):
            if not where(x):
                continue
            k = "/".join(x[z] for z in keys)
            require(k not in rows, "duplicate display")
            rows[k] = {f: float(F(x[f])) for f in fields}
        return rows

    by = ("choice", "removed")
    stats = ("party", "substitute", "delta")
    aid = records("ritual-net", by, stats)
    packs = records("transport-net", by, stats)
    after = records(
        "weighted",
        ("gate", "policy"),
        (
            "attempts",
            "released",
            "full",
            "falls",
            "laterSpells",
            "duration",
            "failedChecks",
            "highBoosts",
        ),
    )
    rooms = records(
        "totals",
        ("mode", "plan", "part"),
        ("n", "ready", "noneStanding", "priestLost", "dead", "newAims"),
        scope,
    )
    histories = data(sessions / "ritual.csv.gz")
    for k, x in aid.items():
        choice, removed = k.split("/")
        for i, who in enumerate(("party", removed)):
            selected = [
                F(r["slots"])
                for r in histories
                if r["choice"] == choice and r["seat"] == who
            ]
            require(len(selected) == 4, "incorrect treatment group")
            x[("paid", "refPaid")[i]] = float(sum(selected) / 4)
    finals = records(
        "results",
        ("mode", "plan", "part"),
        (
            "n",
            "ready",
            "dead",
            "priestDead",
            "full",
            "pending",
            "down",
            "remainingFour",
            "fourth",
        ),
        delivery,
    )
    require(
        len(after) == 12
        and len(rooms) == 60
        and len(finals) == 60
        and all(r["n"] in (64, 128) for r in rooms.values()),
        "bad count",
    )
    for k, x in finals.items():
        require(
            x["ready"] >= x["full"]
            and x["pending"] + x["full"] == x["n"]
            and (k not in rooms or x["ready"] == rooms[k]["ready"]),
            "bad links",
        )
    more = records(
        "outcomes",
        ("mode", "plan", "part"),
        ("n", "ready", "full", "dead", "witness", "gain", "loss"),
        watch,
    )
    require(
        len(more) == 20
        and all(
            y["full"] - y["gain"] + y["loss"] == finals[k]["full"]
            for k, y in more.items()
        ),
        "unmatched response",
    )
    return {
        "more": more,
        "finals": finals,
        "aid": aid,
        "packs": packs,
        "after": after,
        "rooms": rooms,
    }


def render(
    source=SOURCE,
    sessions=session.PUBLIC,
    scope=court.PUBLIC,
    delivery=day.PUBLIC,
    watch=recovery.PUBLIC,
):
    raw = source.read_text()
    require(raw.count("@@SOUL@@") == 1, "incomplete page")
    return raw.replace(
        "@@SOUL@@",
        json.dumps(
            values(sessions, scope, delivery, watch),
            sort_keys=True,
            separators=(",", ":"),
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale preview")
    else:
        Path(sys.argv[1]).write_bytes(render())
