"""An offline selector. Only complete, directly measured plans can be displayed."""

import json
import sys
from pathlib import Path

from .adventure import foyer_report as revisit
from .adventure import handoff_report as custody
from .adventure import pantry_report as pantry
from .adventure import road_report as proof
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/steading.html"
PAGE = ROOT / "docs/weight-preview/steading.html"


def bundle(out=proof.PUBLIC):
    proof.verify(out)
    table = data(out / "cases.csv")
    rows = {}
    for t in table:
        phase = t["phase"]
        if (
            phase not in ("limited", "field", "magus", "matched", "probe")
            or t["terrain"] != "surface"
        ):
            continue
        name = t["plan"] if phase == "limited" else phase
        if phase != "limited":
            require(t["plan"] == "posts", "wrong deployment")
        group = rows.setdefault(t["route"], {}).setdefault(t["seed"], {})
        require(
            name not in group
            and not t["reason"]
            and t["condition"] in ("read", "returned"),
            "unknown outcome",
        )
        group[name] = {
            k: int(t[k]) if t[k] else None
            for k in (
                "halted",
                "sent",
                "delivered",
                "firstAction",
                "at",
                "deliveryAt",
                "wall",
                "lastStudy",
                "guidanceCasts",
                "invisibilityLevels",
                "droppedHex",
                "probes",
                "obtained",
                "upperSeconds",
                "lowerSeconds",
            )
        }
    require(
        set(rows) == {"default", "split"}
        and rows["default"].keys() == rows["split"].keys()
        and len(rows["default"]) == 8
        and all(
            set(q) == {"front", "posts", "rotate", "field", "magus", "matched", "probe"}
            for d in rows.values()
            for q in d.values()
        ),
        "missing paired route",
    )
    custody.verify()
    for row in data(custody.PUBLIC / "casks.csv"):
        if row["kind"] != "probe":
            continue
        group = rows[row["route"]][row["seed"]]
        v = group["probe"]
        require(group["field"]["delivered"] == int(row["strict"]), "wrong strict pair")
        if row["latch"] == "locked":
            require(
                not int(row["opened"]) and not int(row["delivered"]), "false receipt"
            )
            v["lockedReturn"] = int(row["at"])
            continue
        require(
            int(row["deliveryAt"]) == v["deliveryAt"]
            and int(row["delivered"]) == v["delivered"]
            and bool(row["passage"]) == bool(v["probes"]),
            "wrong timing or delivery",
        )
        v.update(
            passage=int(row["passage"]) if row["passage"] else None,
            opening=int(row["attempt"]),
            taking=int(row["taken"]),
        )
    require(
        all(
            "opening" in d["probe"]
            and bool(d["probe"]["passage"]) == ("lockedReturn" in d["probe"])
            for routes in rows.values()
            for d in routes.values()
        ),
        "missing contact control",
    )
    pantry.verify()
    for t in data(pantry.OUT / "routes.csv"):
        if t["arm"] not in ("east", "west", "roll"):
            continue
        group = rows[t["route"]][t["seed"]]
        entry = group.setdefault("stairs", {})
        require(t["arm"] not in entry, "duplicate stair")
        entry[t["arm"]] = {
            "d20": t["d20"],
            "failed": t["failed"],
            **{k: int(t[k]) for k in ("receipt", "at", "delivered", "earned")},
        }
    for side in rows.values():
        for slot in side.values():
            routes = slot["stairs"]
            require(
                set(routes) == {"east", "west", "roll"}
                and routes["east"]["receipt"] == slot["probe"]["deliveryAt"]
                and len(routes["west"]["d20"].split()) == 3,
                "changed stair evidence",
            )
    revisit.verify()
    for event in data(revisit.PUBLIC / "routes.csv"):
        record = rows[event["route"]][event["seed"]]
        option = record.setdefault("revisit", {})
        k = event["plan"]
        require(
            k not in option and event["rankEligible"] == "False", "repeated meeting"
        )
        option[k] = {
            field: int(event[field])
            for field in (
                "gate",
                "change",
                "confirmed",
                "delivered",
                "received",
                "lower",
                "dash",
            )
        }
        option[k]["dice"] = event["dice"]
    require(
        all(
            set(v["revisit"]) == set(revisit.PLANS)
            for sub in rows.values()
            for v in sub.values()
        ),
        "missing option",
    )
    return rows


def render(out=proof.PUBLIC):
    source = TEMPLATE.read_text()
    require(source.count("@@OBSERVATIONS@@") == 1, "template")
    return source.replace(
        "@@OBSERVATIONS@@",
        json.dumps(bundle(out), sort_keys=True, separators=(",", ":")),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale steading page")
    else:
        Path(sys.argv[1]).write_bytes(render())
