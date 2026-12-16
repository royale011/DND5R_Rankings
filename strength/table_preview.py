"""Offline scenario comparison. No link to the official rating inputs or ranking policy."""

import csv
import io
import json
from pathlib import Path

from .adventure.field_profiles import require
from .adventure.live_pilot import sha

PANEL = (
    Path(__file__).resolve().parents[1]
    / "docs/work-notes/adventure-policy-evidence/tabletop-20261216"
)
PROFILES = ["standard", "private", "open", "extended", "careful", "bold"]
KEY = ("grid", "split", "team", "seat", "plan", "style")


def dataset(root=PANEL):
    header = json.loads((root / "summary.json").read_bytes())
    require(
        not header["rankEligible"] and header["styles"] == PROFILES, "unknown pilot"
    )

    def read(name):
        raw = (root / name).read_bytes()
        require(sha(raw) == header["files"][name], "changed comparison inputs")
        rows = {}
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if r["style"] not in PROFILES:
                continue
            k = tuple(r[x] for x in KEY)
            require(k not in rows and r["n"] == "64", "unpaired table")
            rows[k] = r
        return rows

    totals = read("conditions.csv")
    pairs = read("comparisons.csv")
    require(totals.keys() == pairs.keys(), "unmatched panel")
    data = {}
    for (grid, split, team, seat, plan, style), r in totals.items():
        if seat == "Ref":
            continue
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[seat]
        fixed = team == "fixed"
        scope = "installed" if fixed else "first"
        key = (grid, split, team, seat, plan, style)
        peer = totals[grid, split, team, "Ref", "owl" if fixed else "plain", style]
        a = pairs[key]
        require(
            r[scope] == a["own"]
            and a["scope"] == scope
            and peer[scope] == a["reference"]
            and (fixed or r["installed"] == "")
            and int(a["own"]) - int(a["reference"])
            == int(a["net"])
            == int(a["gain"]) - int(a["loss"])
            and int(a["net"]) - int(a["base"]) == int(a["shift"]),
            "wrong end point",
        )
        plan_id = {
            "survey": "direct",
            "plain": "direct",
            "quiet": "aura",
            "aura": "aura",
        }[plan]
        target = data.setdefault(f"{grid}/{split}/{team}/{role}/{plan_id}", {})
        require(style not in target, "duplicate choice")
        target[style] = {
            **{k: int(a[k]) for k in ("own", "reference", "net", "shift", "different")},
            **{
                k: int(r[k])
                for k in (
                    "alert",
                    "left",
                    "lost",
                    "risk",
                    "paid",
                    "died",
                    "deepDown",
                    "information",
                    "renewed",
                )
            },
        }
    require(
        len(data) == 32 and all(set(v) == set(PROFILES) for v in data.values()),
        "missing panel",
    )
    return {"groups": data, "primary": header["grid"]["primary"]}
