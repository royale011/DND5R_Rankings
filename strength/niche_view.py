"""A local comparison. Actual information at the mouth and the referee's record differ."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import niche_report as evidence
from .adventure import rim_signal as warning
from .adventure.chain_catalog import require

TEMPLATE = ROOT / "strength/weight-preview/niche.html"
PAGE = ROOT / "docs/weight-preview/niche.html"


def examples():
    specs = [
        ("227122050", "0", "lead/embers-regular"),
        ("227122050", "0", "embers-regular"),
        ("249122097", "1", "embers-regular"),
        ("227122016", "1", "embers-regular"),
        ("249122114", "0", "lead/embers-regular"),
    ]
    stamps = {
        (v["seed"], v["face"]): v["leaf"]
        for v in evidence.rows("cases")
        if v["grid"] == "square" and v["level"] == "2" and v["side"] == "full"
    }
    needed = [(stamps[a, b], p) for a, b, p in specs]
    cases = {
        (v["leaf"], v["choice"]): v
        for v in evidence.rows("receipts")
        if v["stage"] in ("sample", "repeat", "roles")
        and (v["leaf"], v["choice"]) in needed
    }
    views = {
        (v["leaf"], v["plan"]): json.loads(v["witness"])["point"]["study"]
        for v in evidence.rows("observations")
        if v["stage"] in ("sample", "repeat", "roles")
        and (v["leaf"], v["plan"]) in needed
    }
    scenes = []
    for (seed, face, _), key in zip(specs, needed, strict=True):
        row = cases[key]
        s = views[key]
        require(s["view"]["seen"] == [] or not s["found"], "interrupted observation")
        scenes.append(
            {
                "seed": seed,
                "face": face,
                "lead": s["head"],
                "hide": s["hide"],
                "seen": s["view"]["seen"],
                "growl": s["view"]["growl"],
                "found": s["found"],
                "guards": [
                    {"id": t["id"], "kind": t["kind"], "at": t["at"]}
                    for t in s["checks"]
                ],
                "action": s["route"],
                "life": row["life"],
                "freight": int(row["cargo"]),
                "rescued": int(row["hostage"]),
            }
        )
    return scenes


def model():
    h = warning.verified()
    table = {}
    want = [
        "n",
        "average",
        "offered",
        "close",
        "detected",
        "seen",
        "withdraw",
        "contact",
        "heard",
        "hidden",
        "waited",
        "forced",
        "sawAmbush",
        "cargo",
        "hostage",
        "openHostage",
        "safe",
        "dead",
        "unknown",
        "selfSafe",
        "othersSafe",
        "fullReturn",
    ]
    for t in evidence.rows("totals"):
        address = "|".join(
            t[k] for k in ("scope", "level", "grid", "part", "side", "plan")
        )
        require(address not in table, "overlap")
        table[address] = {k: float(F(t[k])) for k in want}
    require(len(table) == 888, "partial party table")
    records = {}
    for v in evidence.rows("order"):
        k = "|".join(v[q] for q in ("study", "level", "grid", "side", "trigger"))
        records[k] = {
            name: float(F(v[name]))
            for name in (
                "n",
                "first",
                "ally",
                "after",
                "down",
                "closed",
                "earlierAttack",
                "priorHarm",
                "emerged",
            )
        }
    return {
        "primary": h["primary"],
        "rows": table,
        "turns": records,
        "examples": examples(),
    }


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@EVIDENCE@@") == 1, "wrong template")
    return s.replace(
        "@@EVIDENCE@@",
        json.dumps(model(), separators=(",", ":"), ensure_ascii=False, allow_nan=False),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "refresh niche.html")
