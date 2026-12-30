"""An optional, fully paid Mage Armor. Preserve the entire earlier ambush and compare H6 separately."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_runs as run
from . import shaft_armor as armor
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent


def collect(work, n):
    require(not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external only")
    cases = list(run.field_window.cases("1A"))
    for label, folder in (("armor", "armor"), ("react", "trigger")):
        p = work / folder / load(work, label)["main"]
        verify_bundle(p, p.name)
        early = run.jobs([*run.NODE, str(HERE / "shaft_den.mjs"), str(p)], cases, n, 3)
        require([x["q"] for x in early] == cases, "different starts")
        record(work, "spend-" + label, early)
        print(label, digest(early), flush=True)


def den(work, current, armored):
    out = []
    for a, b, previous, modified in zip(
        load(work, "spend-react"), load(work, "spend-armor"), current, armored, strict=True
    ):
        q = a["q"]
        require(
            q == b["q"] == previous["q"] == modified["q"]
            and a["before"] == b["before"]
            and a["road"] == b["road"],
            "changed road",
        )
        require(a["armor"] is None and modified["a"]["armor"] == modified["b"]["armor"], "different armor")
        ticket = modified["b"]["armor"]
        if ticket:
            start, end = ticket
            require(
                start[:3] == ["payment", b["armor"], "wizard"]
                and end[:3] == ["completion", b["armor"] + 6, "wizard"]
                and start[3][0] - 1 == start[4][0]
                and start[3][1:] == start[4][1:]
                and start[4] == end[3] == end[4]
                and start[-1]["effect"] == "not-cast"
                and start[-1]["baseAC"] == 12
                and end[-1]["effect"] == "active"
                and end[-1]["baseAC"] == 15,
                "unpaid armor",
            )
            require(
                not b["entered"] or a["opened"] + 6 == b["opened"] and b["opened"] < end[1] + 8 * 3600,
                "wrong armor time",
            )
        row = {
            **q,
            "part": "a" if q["seed"] < 113000000 else "b",
            "cast": int(bool(ticket)),
            "when": b["armor"],
            "road": a["before"],
        }
        for side, x, anchor in (("base", a, previous), ("armor", b, modified)):
            require(
                x["answer"] == anchor["b"]["answer"]
                and x["warning"] == anchor["b"]["threat"]
                and x["latest"] == anchor["b"]["last"],
                "different continuation",
            )
            if x["entered"]:
                require(len(x["missiles"]) + len(x["shield"]) <= sum(x["slot"]), "overspent")
            for (at, target, hp, darts, left), receipt in zip(x["strikes"], x["missiles"], strict=True):
                require(
                    receipt == [at, 1]
                    and target
                    and len(darts) == 3
                    and all(2 <= h <= 5 for h in darts)
                    and hp > 0
                    and max(0, hp - sum(darts)) == left,
                    "missile is not a guaranteed defeat",
                )
            require(sum(s[-1] == 0 for s in x["strikes"]) == x["kills"], "kill count")
            row.update(
                {
                    side + "Slots": sum(x["slot"] or []),
                    side + "Missile": len(x["missiles"]),
                    side + "Kills": x["kills"],
                    side + "Hits": " ".join(
                        f"{t}/{id}/{hp}/" + "-".join(map(str, darts)) + f"/{left}"
                        for t, id, hp, darts, left in x["strikes"]
                    ),
                    side + "Shield": len(x["shield"]),
                    side + "Out": x["out"],
                    side + "Threshold": int(x["out"] >= 2),
                    side + "Offered": int(x["warning"] is not None),
                    side + "Answered": int(x["answer"] is not None),
                    side + "Witness": digest(x),
                }
            )
        out.append(row)
    require(len(out) == 192, "missing cases")
    return out


def summary(denrows, altered, base):
    result = []
    for mode in ("square", "alternating"):
        for lv in (1, 2):
            for part in ("all", "a", "b"):

                def select(r, lv=lv, part=part):
                    return r["level"] == lv and part in ("all", r["part"])

                original = [r for r in denrows if select(r)]
                for group in armor.ROUTES:
                    rows = [r for r in altered[group] if r["grid"] == mode and select(r)]
                    plain = [r for r in base["full", group] if r["grid"] == mode and select(r)]
                    require(
                        [r["seed"] for r in rows]
                        == [r["seed"] for r in plain]
                        == [r["seed"] for r in original],
                        "mismatched armor choices",
                    )
                    item = {
                        "grid": mode,
                        "level": lv,
                        "part": part,
                        "group": group,
                        "n": len(rows),
                        "casts": sum(t["cast"] for t in original),
                    }
                    for f in (
                        "enter",
                        "delivered",
                        "liveOpen",
                        "dead",
                        "seatDead",
                        "returnedAllies",
                        "shield",
                        "feather",
                        "inTime",
                    ):
                        item[f] = sum(r[f] for r in rows)
                        item["base_" + f] = sum(r[f] for r in plain)
                    item["gain"] = sum(
                        a["delivered"] > b["delivered"] for a, b in zip(rows, plain, strict=True)
                    )
                    item["loss"] = sum(
                        a["delivered"] < b["delivered"] for a, b in zip(rows, plain, strict=True)
                    )
                    for k in ("Slots", "Missile", "Kills", "Shield", "Threshold", "Offered", "Answered"):
                        for label in ("base", "armor"):
                            item[label + k] = sum(t[label + k] for t in original)
                    result.append(item)
    return result


if __name__ == "__main__":
    collect(Path(sys.argv[1]), int(sys.argv[2]))
