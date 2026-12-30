"""Separate actual interception and delivery from conditional opportunities in 3A."""

from collections import Counter
from math import dist

from . import road_audit as audit
from .chain_catalog import require
from .validation import digest


def deal(r):
    out = r["report"]
    require([a[0] for a in out["actors"]] == list(audit.CAST), "lost actor")
    for a, b in zip(r["prefix"]["actors"], out["actors"], strict=True):
        require(
            a[0] == b[0]
            and (not a[2] or b[2])
            and all(0 <= y <= x for x, y in zip(a[4], b[4], strict=True)),
            "free restoration",
        )
    require(
        len(out["forces"]) == 2
        and all((bool(f["passed"]) != f["halted"]) for f in out["forces"]),
        "unknown dispatch",
    )
    return sum(f["halted"] for f in out["forces"])


def teamcheck(track, actor, info):
    named = {e["action"]: e for e in track}
    radio = named.get("describe route")
    if not radio:
        require(info["report"]["gaps"], "no route")
        return
    scout = [
        e
        for e in track
        if e.get("id") == "rogue"
        and e["action"] in ("Search wall", "Search floor", "Study barrel image")
    ]
    require(
        len(scout) == 3
        and all(e["passed"] and e["at"] < radio["at"] for e in scout)
        and named["found-without-crossing"]["at"] < radio["at"]
        and radio["to"] == actor
        and radio["feet"] == dist(radio["from"], radio["listener"]) <= 30
        and radio["channel"] == "main"
        and named["stand-by"]["at"] <= radio["at"]
        and named["stand-by"]["point"] == radio["listener"],
        "invalid relay",
    )
    require(
        not any(e.get("id") == actor and e["action"] == "Search wall" for e in track),
        "repeated open door",
    )
    survey = next(
        (
            e
            for e in track
            if e.get("id") == actor and e["action"] == "Study barrel image"
        ),
        None,
    )
    require(survey and survey["at"] > radio["at"], "no independent Study")
    if "guidance" in survey:
        g = named["Guidance"]
        require(
            g["id"] == actor == g["target"]
            and g["skill"] == "Investigation"
            and g["at"] < survey["at"] < g["until"],
            "unearned support",
        )
    attempt = next(
        (e for e in track if e.get("interaction") == "probe apparent barrel"), None
    )
    if not attempt:
        return
    e = attempt
    require(
        not survey["passed"]
        and survey["at"] < e["at"]
        and e["source"] == dict(at=radio["at"], **{"from": "rogue"})
        and abs(e["feet"] - dist(e["from"], e["atImage"])) < 1e-7
        and e["feet"] <= 30
        and e["observer"] == actor
        and e["holder"] is None
        and not e["opened"],
        "probe opened or delivered",
    )
    actions = [x for x in track if x["action"] == "control Mage Hand"]
    require(
        len(actions) == 2
        and e["at"] < actions[0]["at"] < actions[1]["at"] < e["until"]
        and actions[0]["interaction"] == "open unlocked cask"
        and actions[1]["received"]
        and actions[1]["from"] == e["atImage"]
        and {x["id"] for x in actions} == {actor},
        "probe skipped action",
    )


def row(folder, r):
    s = r["spec"]
    q = s["q"]
    source = audit.camp(r)
    count = deal(r)
    ok = audit.transfer(r)
    stream = audit.examine(r, folder)
    if folder in (
        "clear",
        "team",
        "detail",
        "magus",
        "field",
        "focus",
        "matched",
        "probe",
        "touch",
    ):
        teamcheck(stream, "wizard" if folder == "magus" else "warlock", r)
    out = r["report"]
    exp = r.get("examination", {})
    a = r.get("treatment", {})
    legs = r.get("legs", {})
    record = out["receipt"]
    qid = q["seed"]
    wall = [e for e in stream if e["action"] == "Search wall"]
    study = [e for e in stream if e["action"] == "Study barrel image"]
    spells = Counter(e["action"] for e in stream)
    evidence = stream + legs.get("meeting", [])
    information = {e["action"]: e for e in evidence}
    timings = exp.get("time", {})
    status = (
        "read"
        if ok
        else "returned"
        if out["stop"] == "empty-handed-at-camp"
        else "undelivered"
        if out["changes"]
        else "unresolved"
        if out["gaps"]
        else "unassigned"
    )
    if status == "returned":
        require(
            not out["changes"]
            and information["returned-empty"]["at"] <= out["at"]
            and information["returned-empty"]["point"] == [600, -900, 0],
            "fake return",
        )
    if status == "undelivered":
        require(len(out["changes"]) == 1 and out["at"] == 14430, "lost item")
    if timings:
        require(
            max(timings.values()) < 3600
            and min(timings.values()) >= 0
            and not spells["source-random-encounter-check"],
            "wrong floor timer",
        )
    clinical = r["medical"]
    for (
        at,
        pos,
        other,
        hp,
        dead,
        can,
        lit,
        cover,
        unseen,
        spell,
        choice,
        bonus,
        free,
        slots,
    ) in clinical:
        require(
            0 <= cover <= 3
            and not hp
            and (not can or lit and cover != 3 and not unseen),
            "wrong sight",
        )
    active = next(
        (
            t["at"]
            for t in stream
            if t["action"] in ("agreed scout", "meet-start", "Invisibility")
        ),
        None,
    )
    started = active if active is not None else r["dispatched"]
    if folder in ("focus", "matched"):
        guide = information["Guidance"]
        require(
            guide["after"] == "Guidance"
            and (guide["before"] or "") in ("", "Hex")
            and (
                (folder != "matched" or guide["before"] != "Hex")
                or information["Study barrel image"]["pairedAt"] == guide["at"]
            )
            and bool(guide["effectsBefore"]) == (guide["before"] == "Hex"),
            "double concentration",
        )
    return {
        "firstAction": started,
        "travelUntilReceipt": record["at"] - started if started and ok else None,
        "invisibilityLevels": sum(
            t["rank"] for t in stream if t["action"] == "Invisibility"
        ),
        "droppedHex": int(information.get("Guidance", {}).get("before") == "Hex"),
        "phase": folder,
        "seed": qid,
        "batch": q["part"],
        "route": q["window"],
        "plan": q.get("map", "front"),
        "knowledge": s["case"],
        "source": source or "front-only",
        "sent": len(r["moves"]),
        "terrain": s.get("terrain", "legacy"),
        "healing": s.get("heal", ""),
        "latch": s.get("latch", ""),
        "guidance": s.get("guidance", ""),
        "halted": count,
        "obtained": int(bool(out["changes"])),
        "delivered": int(ok),
        "joint": int(ok and count == 2),
        "deliveryAt": record["at"] if ok else None,
        "by": record["from"] if ok else None,
        "condition": status,
        "at": out["at"],
        "reason": " | ".join(out["gaps"]),
        "wizardDead": int(out["actors"][0][2]),
        "casualties": sum(e[2] for e in out["actors"]),
        "healingWord": len(a.get("aided", [])) if a else None,
        "blockedTurns": sum(
            not t[4] and not t[5] and t[7] == 3 and t[9] for t in clinical
        ),
        "wallActor": wall[0]["id"] if wall else None,
        "wall": wall[0]["total"] if wall else None,
        "wallTries": len(wall),
        "lastStudy": study[-1]["total"] if study else None,
        "warned": int("describe route" in information),
        "guidanceCasts": spells["Guidance"],
        "handCasts": spells["Mage Hand"],
        "handControls": spells["control Mage Hand"],
        "probes": sum(t.get("interaction") == "probe apparent barrel" for t in stream),
        "upperSeconds": timings.get("upper"),
        "lowerSeconds": timings.get("lower"),
        "stowed": spells["stow rogue-rapier"],
        "id": digest([folder, s]),
    }


def geometry(r):
    q = r["spec"]["q"]
    changes = r["treatment"]["contacts"]
    impacts = [
        v
        for v in changes
        if v["kind"] == "drop" and v["id"] == "wizard" and v.get("on") == "u11-hill-03"
    ]
    block = next(
        (v for v in changes if v["kind"] == "drop" and v["id"] == "u11-hill-03"), None
    )
    steps = [
        v
        for v in changes
        if v["kind"] == "step" and v["id"] == "wizard" and v["on"] == "u11-hill-03"
    ]
    for v in steps:
        require(
            block
            and changes.index(block) < changes.index(v)
            and v["dead"]
            and v["canStand"]
            and block["xy"] == v["point"]
            and v["z"] == (0 if r["spec"]["terrain"] == "legacy" else 1)
            and all(abs(x - y) < 3 for x, y in zip(v["xy"][:2], v["point"][:2])),
            "invented support",
        )
    h = r["treatment"]["aided"]
    return dict(
        seed=q["seed"],
        deployment=q["map"],
        mode="near-edge"
        if r["spec"]["terrain"] == "edge" and "examination" in r
        else r["spec"]["terrain"],
        fall=block["at"] if block else None,
        stepped=steps[0]["at"] if steps else None,
        down=impacts[0]["at"] if impacts else None,
        over=len(impacts),
        edge=sum(t["kind"] == "edge" and t["id"] == "wizard" for t in changes),
        restored=sum(
            e[1] == "wizard" and not e[3] and e[4] > 0 and e[0] >= 9724 for e in h
        ),
        healSlotsAfter=sum(e[1] == "wizard" and e[0] >= 9724 for e in h),
        dead=int(r["report"]["actors"][0][2]),
        hp=r["report"]["actors"][0][1],
    )
