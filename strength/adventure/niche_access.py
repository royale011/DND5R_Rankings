"""Bind the actual opening sheets and test an additional material before departure."""

import json
import subprocess

from . import niche_play as run
from .chain_catalog import read, require
from .departure import salsvault
from .validation import verify_bundle


def ask(name, src, payload):
    op = subprocess.run(
        ["node", "--v8-pool-size=1", str(run.HERE / name), str(src)],
        input=json.dumps(payload),
        check=False,
        text=True,
        capture_output=True,
        timeout=360,
    )
    require(not op.returncode, op.stderr[-900:])
    return json.loads(op.stdout)


def observed(source):
    sheets = []
    trials = []
    pointers = salsvault.evidence()
    for tag, phase in (("together", "main"), ("equal", "1"), ("equal", "2")):
        base = run.prior.scout.review.options.folder(source, tag)
        label = "aid-" + phase
        code = run.load(base, "links")[label]
        packet = base / "programs" / code
        verify_bundle(packet, code)
        inputs = run.load(base, label)
        for level in (1, 2) if phase == "main" else (int(phase),):
            q = next(t["q"] for t in inputs if t["q"]["level"] == level)
            side = "full" if phase == "main" else "ref"
            people = ask("niche_party.mjs", packet, q)
            require(
                [x["cls"] for x in people]
                == [
                    "Wizard" if side == "full" else "Ref",
                    "Cleric",
                    "Warlock",
                    "Rogue",
                ],
                "changed seats",
            )
            for z in people:
                reference = z["cls"] == "Ref"
                require(
                    z["origin"]
                    == ([] if reference else ["5etools-src/data/races.json#/race/94"])
                    and not read("races.json", "/race/94").get("darkvision"),
                    "recheck sensory equipment",
                )
                require(
                    not any(v["offers"] for v in z["prices"]),
                    "check familiar availability",
                )
                require(
                    z["speed"] == 30
                    and z["maximum"]
                    == (
                        (8 if level == 1 else 14)
                        if z["who"] == "wizard"
                        else (10 if level == 1 else 17)
                    ),
                    "different response window",
                )
                require(
                    (z["observe"], z["sneak"])
                    == (
                        (2, 2)
                        if reference
                        else {
                            "Wizard": (3, 4),
                            "Cleric": (5, 2),
                            "Warlock": (3, 2),
                            "Rogue": (3, 7),
                        }[z["cls"]]
                    ),
                    "different observer",
                )
                require(
                    (z["armor"] == "Scale Mail") == reference
                    and ("Healing Word" in z["prepared"]) == (z["cls"] == "Cleric"),
                    "different signal",
                )
                sheets.append(
                    {
                        "side": side,
                        "level": level,
                        "seat": z["cls"],
                        "id": z["who"],
                        "hp": z["maximum"],
                        "speed": z["speed"],
                        "perception": z["observe"],
                        "stealth": z["sneak"],
                        "armor": z["armor"] or "",
                        "origins": "|".join(z["origin"]),
                        "prepared": "|".join(z["prepared"]),
                        "basis": "|".join(
                            t["source"] + "/" + t["route"] for t in z["prices"]
                        ),
                        "offers": sum(t["offers"] for t in z["prices"]),
                        "packet": code,
                    }
                )
            if side == "ref":
                continue
            wizard = people[0]
            built = ask(
                "departure/familiar_departure.mjs",
                packet,
                {
                    "pick": wizard["pick"],
                    "rules": pointers,
                    "expected": wizard["prepared"],
                },
            )
            require(len(built) == 9, "missing material controls")
            for v in built:
                role = v["key"]
                valid = (
                    role == "ritual"
                    or level == 1
                    and role in ("hour", "before-ritual", "book-left")
                )
                require(
                    v["pet"] == (valid or role == "already-serves")
                    and v["consumed"] == int(valid)
                    and (
                        not valid
                        or v["elapsed"] == (4200 if v["route"] == "ritual" else 3600)
                    ),
                    "unsupported familiar",
                )
                trials.append(
                    {
                        "level": level,
                        "role": role,
                        "prepared": int(v["prepared"]),
                        "seconds": v["lead"],
                        "book": int(v["book"]),
                        "cp": v["value"],
                        "route": v["route"] or "",
                        "elapsed": v["elapsed"],
                        "turns": v["turns"],
                        "used": v["consumed"],
                        "left": v["remaining"],
                        "slotCost": v["slots"][0] - v["slots"][1],
                        "available": int(v["pet"]),
                    }
                )
    return sheets, trials
