"""Identify a chance to respond to a dropped chime, without granting an interaction."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import ritual_results as review
from . import ritual_trials as study
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest, encode


def moment(x, first=False):
    # The victim stands over the bell at the time of the hit. The ability
    # targeting it does not pull it towards Vecna or grant another action.
    action = x["attention"]
    pick = next(v for v in reversed(x["custody"]) if v["kind"] == "picked-item" and v["item"] == "chime")
    lost = next(
        v
        for v in (x["custody"] if first else reversed(x["custody"]))
        if v["kind"] == "dropped-item" and v["item"] == "chime" and v["at"] <= pick["at"]
    )
    hit = next(
        j
        for j, v in enumerate(action)
        if v["kind"] == "injury"
        and v["at"] == lost["at"]
        and v["id"] == lost["id"]
        and v["before"] > 0
        and v["hp"] == 0
    )
    turn = action[hit]["turn"]
    when = x["sleep"]["at"]
    feet = None
    part = None
    if turn == "Vecna":
        aim = next(e for e in reversed(action[:hit]) if e["kind"] == "aim")
        require(aim["target"] == lost["id"] and aim["at"] == lost["at"] < when, "no attack before knockout")
        part = aim["part"]
        feet = next(v["feet"] for v in aim["figures"] if v["id"] == lost["id"])
        if part != "fate":
            # A dagger swing can have a legal approach after target choice.
            require(
                action[hit + 1]["kind"] == "afterthought" and action[hit + 1]["hit"],
                "not an actual melee hit",
            )
            feet = 5
        else:
            require(action[hit + 1]["kind"] == "rotten-fate", "not the selected effect")
    require(pick["id"] == x["ch"]["id"] and when <= pick["at"] < x["ch"]["at"], "invalid subsequent custody")
    return {
        "turn": turn,
        "part": part or "",
        "feet": feet if feet is not None else "",
        "close": int(feet is not None and feet <= 5),
        "earlier": int(lost["at"] < when),
        "drop": lost["at"],
        "knockout": when,
        "pickup": pick["at"],
        "cast": x["ch"]["at"],
        "by": pick["id"],
        "walk": pick["feet"],
        "stood": pick["stand"],
        "laterTurn": int(
            any(e["kind"] == "aim" and e["part"] == "fate" and lost["at"] < e["at"] < when for e in action)
        ),
    }


def build(work, dest):
    require(not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (work, dest)), "external records")
    original = review.public()
    k = "full-sight"
    raw = study.load(work, k)
    fix = study.load(work / "pickup", k)
    require(original["traces"][k] == [digest(raw), digest(fix)], "different battle")
    rows = raw["rows"]
    for i, b in zip(fix["rows"]["indices"], fix["rows"]["rows"], strict=True):
        rows[i] = b
    cases = []
    for x in rows:
        q = x["q"]
        if q["attention"] not in ("observe", "rod", "chime", "both") or q["npcPolicy"] != "rotten-fate":
            continue
        if x["won"] and x["ch"]["id"] != "Rogue":
            start = moment(x, True)
            cases.append(
                {
                    "mode": q["attention"],
                    "seed": q["seed"],
                    "firstDrop": start["drop"],
                    "firstClose": start["close"],
                    "firstFeet": start["feet"],
                    "recoveries": sum(
                        1
                        for e in x["custody"]
                        if e["kind"] == "picked-item" and e["item"] == "chime" and e["id"] == "Rogue"
                    ),
                    **moment(x),
                    "trace": x["witness"],
                }
            )
    dest.mkdir()
    info = {
        "parent": digest(original),
        "file": save(dest, "drops", cases),
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }
    (dest / "drops.json").write_bytes(encode(info) + b"\n")
    print(len(cases), digest(info))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
