"""Verify actual durations, spell eligibility and restored resources, not a blanket short rest."""

import hashlib
import json

from . import cordon_resources as plans
from . import cordon_trials as trial
from .chain_catalog import require
from .pursuit_audit import IDS


def roll(seed, faces, *key):
    for n in range(32):
        buf = json.dumps(["outpost", seed, *key, n], separators=(",", ":"))
        raw = int.from_bytes(hashlib.sha256(buf.encode()).digest()[:4], "little")
        if raw < 2**32 // faces * faces:
            return raw % faces + 1
    raise ValueError("invalid draw")


def verify(b, prior):
    q = b["q"]
    p = b["prefix"]
    r = p["response"]
    before = prior["prefix"]["response"]
    setting = q["muster"]
    require(
        setting in plans.PLANS
        and (
            (q["returnAt"] == "plain" and not q["reserve"])
            or (setting == "rite" and q["reserve"] and q["returnAt"] in ("save", "call"))
        ),
        "unknown resource change",
    )
    require(
        b["before"] == prior["before"]
        and b["preparation"] == prior["preparation"]
        and r["volley"] == before["volley"]
        and r["saves"] == before["saves"]
        and ("goal" in b) == ("goal" in prior)
        and p["at"] == prior["prefix"]["at"],
        "altered opening",
    )
    if "goal" not in b:
        require(
            p["reason"] == prior["prefix"]["reason"] and "muster" not in p, "recovered before reaching cover"
        )
        return
    require(
        r["continueAt"] == before["continueAt"]
        and b["epoch"] == prior["epoch"]
        and b["watch"] == prior["watch"]
        and b["begin"]["prepared"] == prior["begin"]["prepared"],
        "different decision time",
    )
    for k in ("shots", "search"):
        require([x["at"] for x in p[k]] == [x["at"] for x in prior["prefix"][k]], "timing mismatch")
    require(
        [x["damage"] for x in p["shots"]] == [x["damage"] for x in prior["prefix"]["shots"]], "changed arrows"
    )
    restore = p["muster"]
    rite = restore["ritual"]
    prayer = restore["prayer"]
    require(not (rite and prayer), "double benefit")
    old = prior["begin"]["team"]
    team = b["begin"]["team"]
    require(len(team) == 4 and r["until"] > b["epoch"] + 30 and r["until"] == before["until"], "expired wall")
    if setting == "rite":
        require(rite and not prayer and r["recovered"] == before["recovered"], "missing rite")
        events = rite["events"]
        require(
            len(events) == 2
            and [e["kind"] for e in events] == ["rite-start", "rite-completed"]
            and all((e["actorId"], e["actionId"]) == ("warlock", rite["action"]) for e in events),
            "multiple rites",
        )
        start, end = (e["at"] for e in events)
        require(
            start == rite["at"] == p["shots"][-1]["at"] + 6
            and end == start + 60 <= rite["verifyAt"] <= b["epoch"],
            "unpaid time",
        )
        require(not any(a[1] == "warlock" and start <= a[0] < end for a in p["actions"]), "overlapping work")
        recovered = rite["after"] - rite["prior"]
        require(
            events[-1]["before"] == rite["prior"] == old[2][7][4] + 1
            and events[-1]["after"] == rite["after"]
            and recovered == min(2, 4 - rite["prior"])
            and team[2][7][4] == rite["after"] - 1,
            "unearned pact",
        )
        require(
            all(
                a == z or a[0] == z[0] == "warlock" and a[:7] == z[:7] and a[7][:-1] == z[7][:-1]
                for a, z in zip(team, old, strict=True)
            ),
            "altered other spell",
        )
        return
    require(not rite, "other source")
    if not prayer:
        require(team == old and r["actions"] == before["actions"], "unearned healing")
        return
    spell = prayer["spell"]
    duplicate = q["who"] == "Ref"
    long = setting != "wave"
    name = "Prayer of Healing" if long else "Mass Cure Wounds"
    payer = "wizard" if duplicate else "cleric"
    require(
        spell == name
        and prayer["caster"] == payer
        and prayer["route"] == ("wish" if duplicate else "intervention"),
        "wrong payer",
    )
    require(
        prayer["at"] == r["at"] + 6 * duplicate
        and [prayer["key"], payer, prayer["at"], 9 if duplicate else 0, name] in b["prepaid"],
        "unpaid intervention",
    )
    require(
        "Wish" in b["begin"]["prepared"][0] and len([v for v in b["prepaid"] if v[4] == spell]) == 1,
        "repeated copy",
    )
    dice = [roll(q["seed"], 8, "screen-recovery", spell, j) for j in range(2 if long else 5)]
    require(dice == prayer["dice"] and sum(dice) + (0 if long else 5) == prayer["amount"], "wrong heal roll")
    require([r["id"] for r in prayer["sheets"]] == list(IDS), "wrong witnesses")
    for i, a in enumerate(prayer["sheets"]):
        hp, hd, slots, focus = a["initial"]
        require(
            hp > 0
            and hd == 17
            and focus == ("Wall of Force" if i == 0 else "")
            and a["faces"] == [6, 8, 8, 8][i],
            "dead or unavailable target",
        )
        require(a["con"] == [4, 2 if duplicate else 4, 4, 2][i], "wrong constitution")
        expected = min(a["maximum"], hp + prayer["amount"])
        for value in a["spent"]:
            require(
                setting == "pray"
                and expected <= a["maximum"] - a["con"] - 1
                and hd > 0
                and value == roll(q["seed"], a["faces"], "screen-hit", a["id"], hd),
                "unavailable hit die",
            )
            hd -= 1
            expected = min(a["maximum"], expected + value + a["con"])
        active = list(slots)
        if long and i == 2:
            active[4] = 4
        require(
            a["after"] == [expected, hd, active, focus] and expected == team[i][2],
            "overheal or extra recovery",
        )
        if i == 2:
            active[4] -= 1
        require(team[i][7] == active, "unpaid second crossing")
    require(team[0][7][8] == int(not duplicate) and (duplicate or team[1][7][8] == 1), "borrowed ninth slot")


def tally(b, plan, tables):
    who, seed, mode, gate = trial.key(b["q"])
    row = b["prefix"].get("muster") or {}
    rite = row.get("ritual")
    support = row.get("prayer")
    pack = trial.receipt(b)["volley"]["after"]
    z = b.get("begin", {}).get("team")
    tables["resources"].append(
        {
            "who": who,
            "seed": seed,
            "mode": mode,
            "gate": gate,
            "plan": plan,
            "entered": int(bool(z)),
            "afterFire": sum(x[2] for x in pack),
            "entryHP": sum(x[2] for x in z or []),
            "riteAt": rite["at"] if rite else -1,
            "riteEnd": rite["at"] + 60 if rite else -1,
            "regained": rite["after"] - rite["prior"] if rite else 0,
            "pactEntry": z[2][7][4] if z else -1,
            "spell": support["spell"] if support else "none",
            "method": support["route"] if support else "none",
            "dice": sum(len(q["spent"]) for q in support["sheets"]) if support else 0,
            "wizardNinth": z[0][7][8] if z else -1,
            "clericNinth": z[1][7][8] if who == "Cleric" and z else -1,
        }
    )
