"""Conditional timing check. Compare two real continuations of the same successful observation."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from .chain_catalog import require


def measurements(x):
    s = x.get("survey") or {}
    members = s.get("members", [])
    # This may be decided without seeing *any* die. Exposed approaches still
    # start initiative immediately. A guard's Perception is not a player input.
    able = (
        len(members) == len(s.get("report", [])) == 3
        and s["light"]
        and s["help"]
        and all(a["hp"] * 2 > a["max"] and a["ranged"] for a in members)
    )
    mark = next((z for z in x["marks"] if z["label"] == "den"), None)
    slots = [(a[3] or [0])[0] for a in mark["body"]] if mark else [0] * 4
    west = next((z for z in x["marks"] if z["label"] == "west"), None)
    first = (west["body"][0][3] or [0])[0] if west else 0
    missiles = [
        e
        for z in x.get("westHistory", []) + [x.get("west")]
        if z
        for e in z["log"]
        if e.get("name") == "Magic Missile" and e["id"] == "wizard"
    ]
    if x["q"].get("keepOne"):
        require(
            len(missiles) <= first and (not mark or slots[0] <= first - len(missiles)),
            "unpaid spell",
        )
        if x["q"].get("keepWest"):
            require(len(missiles) <= max(0, first - 1), "spent reserve")
    return {
        "westFirst": first,
        "darts": len(missiles),
        "snake": sum("snake" in e["target"] for e in missiles),
        "readyThree": int(able),
        "denAt": mark["at"] if mark else "",
        "denHP": sum(a[0] for a in mark["body"]) if mark else 0,
        "denSlot": sum(slots),
        "denFirst": slots[0],
        "denCleric": slots[1],
        "denPact": slots[2],
    }


def early(main, strict):
    # Under 'strict', an undetected party fights immediately. With light and
    # aid the contact code receives exactly the same command as volunteering.
    root = main[2]
    if not int(root["readyThree"]) or root["event"] == "outbound":
        return main
    right = strict[2]
    require(
        root["event"] in ("unseen", "inbound")
        and right["event"] == "immediate"
        and not int(right["disengage"])
        and int(right["readyThree"])
        and all(
            root[k] == right[k]
            for k in ("lead", "notice", "driver", "members", "light", "care")
        ),
        "different observation",
    )
    return strict[0], strict[1], right | {"event": "chosen", "plan": "commit"}


FIELDS = (
    "cargo",
    "hostage",
    "village",
    "dead",
    "unknown",
    "arrived",
    "denHP",
    "denSlot",
    "denFirst",
    "denCleric",
    "denPact",
    "westFirst",
    "darts",
    "snake",
)


def also(main):
    return (
        int(main["level"]) == 2
        and main["side"] == "full"
        and not main["loss"]
        and int(main["readyThree"])
        and main["event"] != "outbound"
    )


def panels(choices):
    ledger = defaultdict(Counter)
    for ((lv, grid, seed, side), loss), group in choices.items():
        m = group["standard"][2]
        if loss or not int(m["readyThree"]) or m["event"] == "outbound":
            continue
        act = group["ready"]
        wait = group["quiet"]
        require(
            wait[2]["event"] == "unseen"
            and wait[2]["shared"]
            and act[2]["event"] == "chosen"
            and act[2]["contactAt"] < wait[2]["contactAt"]
            and act[2]["driver"] == wait[2]["driver"]
            and act[2]["notice"] == wait[2]["notice"],
            "unmatched timing",
        )
        arms = [("now", act), ("later", wait)]
        if also(m):
            held = group["reserve"]
            require(
                held[2]["event"] == "unseen"
                and held[2]["contactAt"] == wait[2]["contactAt"],
                "unmatched reserve",
            )
            carried = group["carry"]
            require(
                carried[0]["westFirst"] == held[0]["westFirst"]
                and carried[2]["contactAt"] == held[2]["contactAt"],
                "different starting slots",
            )
            arms.extend((("reserve", held), ("carry", carried)))
        for label in ("all", m["driver"]):
            for name, u in arms:
                g = ledger[lv, grid, side, label, name]
                g["n"] += 1
                g["contact"] += int(u[2]["contactAt"])
                for k in FIELDS:
                    g[k] += u[0][k]
    for (lv, grid, side, label, name), g in sorted(ledger.items()):
        yield {
            "level": lv,
            "grid": grid,
            "side": side,
            "driver": label,
            "action": name,
            "n": g["n"],
            "meanContact": F(g["contact"], g["n"]),
            **{k: g[k] for k in FIELDS},
        }
