"""Observe actual order, attacks, wounds and the information available before a peek."""

import gzip
import json
from collections import Counter, defaultdict

from . import niche_play as run
from . import niche_proof as proof
from . import niche_second as plan
from . import turn_tables as totals
from .chain_catalog import require
from .validation import digest


def study(x):
    info = next(t for t in x["trace"] if t["type"] == "rim-decision")
    seen = info["study"]
    require(
        seen["found"]
        and seen["mode"] == "embers"
        and not seen["view"]["seen"]
        and seen["route"] == "contact",
        "free refusal",
    )
    hp = info["body"]
    lead = proof.day.SEATS.index(seen["head"])
    initial = hp[lead][0]
    arrival, venue = proof.entry(x)
    require(initial > 0 and venue and info["end"] == arrival, "not an interrupted look")
    turns = next(z for z in x["turnLedger"] if z["name"] == "h8")["turns"]
    k = next(
        (j for j, v in enumerate(turns) if v["seat"] == lead and "start" in v), None
    )
    ahead = turns[:k]
    enemies = [z for z in ahead if z["phase"] == "turn" and z["seat"] >= 16]
    ally = any(
        "start" in z and z["seat"] in range(4) and z["ready"][0] > 0 for z in ahead
    )
    allyTurns = {
        proof.day.SEATS[z["seat"]]
        for z in ahead
        if "start" in z and z["seat"] in range(4) and z["ready"][0] > 0
    }
    emerged = [
        v
        for _, v in x["roomLog"]
        if v.get("room") == "h8"
        and v["action"] == "emerge"
        and v["round"] == 1
        and v["id"] in allyTurns
    ]
    attacks = [
        spell
        for z in enemies
        for who, spell in z["actions"]
        if who in venue["active"]
        and spell in ("Scimitar", "Bite", "Morningstar", "Javelin")
    ]
    loss = sum(
        max(0, b[0] - a[0])
        for t in enemies
        for who, b, a in t["changes"]
        if who == lead
    )
    if k is None:
        result = "closed"
        at = order = ready = pre = ""
    else:
        own = turns[k]
        require(own["rd"] == 1 and own["at"] >= arrival, "wrong first turn")
        pre = own["start"][0]
        ready = own["ready"][0]
        at = own["at"]
        order = own["ord"]
        result = (
            "down" if not ready else "after" if enemies else "ally" if ally else "first"
        )
        require(not loss or enemies, "lost HP without actor")
    return {
        "head": seen["head"],
        "initial": initial,
        "entryAt": arrival,
        "firstAt": at,
        "turnOrder": order,
        "start": pre,
        "ready": ready,
        "priorFoes": len(enemies),
        "allyReady": int(ally),
        "emerged": int(bool(emerged)),
        "companions": len(emerged),
        "lastAtMouth": int(not emerged and bool(ready)),
        "enemyTurn": int(bool(enemies)),
        "earlierAttack": int(bool(attacks)),
        "attacks": len(attacks),
        "priorHarm": int(bool(loss)),
        "beforeLoss": loss,
        "status": result,
        "alreadyLeaving": int(seen["withdraw"]),
        "secondLook": int(plan.selected(plan.signature(seen["view"]))),
        "exposure": digest(turns[: k + 1] if k is not None else turns),
    }


def contacts(root):
    pool = run.prior.selected()
    output = []
    for stage, marker in (
        ("sample", "base"),
        ("repeat", "base"),
        ("extra", "extra"),
        ("roles", "roles"),
        ("wolf-sample", "wolf"),
        ("wolf-roles", "wolf-roles"),
    ):
        for path in sorted((root / stage / "records").glob("*/*.gz")):
            case = json.loads(gzip.decompress(path.read_bytes()))["arms"].get(
                "embers-regular"
            )
            if not case:
                continue
            gate = next((t for t in case["trace"] if t["type"] == "rim-decision"), None)
            if not gate or not gate["study"]["found"]:
                continue
            ref = pool[path.stem]
            row = {key: ref[key] for key in ("level", "seed", "grid", "side", "face")}
            output.append(row | {"study": marker, "leaf": path.stem} | study(case))
    return sorted(output, key=lambda v: (v["study"], v["leaf"]))


def group(cases):
    totalsBy = defaultdict(Counter)
    sample = run.panel()
    seen = set()
    for x in cases:
        key = x["study"], x["leaf"]
        require(key not in seen, "duplicate recorded look")
        seen.add(key)
        w = totals.dose(x["face"])
        status = x["status"]
        require(
            status in ("first", "ally", "after", "down", "closed"), "unknown outcome"
        )
        for planName in (
            ("always", "selective") if int(x["secondLook"]) else ("always",)
        ):
            for groupName in (
                ("base", "subset")
                if x["study"] == "base" and int(x["seed"]) in sample
                else (x["study"],)
            ):
                c = totalsBy[groupName, x["level"], x["grid"], x["side"], planName]
                c["n"] += w
                c[status] += w
                for k in (
                    "enemyTurn",
                    "earlierAttack",
                    "priorHarm",
                    "beforeLoss",
                    "alreadyLeaving",
                    "allyReady",
                    "emerged",
                    "companions",
                    "lastAtMouth",
                ):
                    c[k] += w * int(x[k])
    return [
        dict(
            study=q,
            level=lv,
            grid=g,
            side=seat,
            trigger=plan,
            **totals.counts(
                c,
                (
                    "n",
                    "first",
                    "ally",
                    "after",
                    "down",
                    "closed",
                    "enemyTurn",
                    "earlierAttack",
                    "priorHarm",
                    "beforeLoss",
                    "alreadyLeaving",
                    "allyReady",
                    "emerged",
                    "companions",
                    "lastAtMouth",
                ),
            ),
        )
        for (q, lv, g, seat, plan), c in sorted(totalsBy.items())
    ]
