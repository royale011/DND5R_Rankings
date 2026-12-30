"""Paired reports. Every contrast has one denominator and the same opening on both sides."""

from collections import Counter, defaultdict

from . import horizon_after as after
from . import horizon_time as clock
from . import rejoin_stats as initial
from .chain_catalog import require

CORE = ("keep", "ward-key", "ward-medic", "aid4", "banish-local")
ALT = ("banish-blocked", "tracks-test", "tracks-clear")


def single(v):
    q = v["q"]
    info = initial.record(v)
    casts = v["spells"]
    used = v["wards"][1:]
    fired = used[0] if used else None
    protection = clock.from_session(v)
    exiled = v.get("banish", [])
    first = exiled[0] if exiled else None
    come = exiled[-1] if exiled and exiled[-1]["kind"] == "exile-return" else None
    crossed = [a[0] for a in v["turns"] if a[2] == "cross-white"]
    late = bool(come and len(crossed) == 4 and come["at"] > max(crossed))
    signs = v.get("signs", [])
    seek = next((x for x in signs if x["kind"] in ("sign-check", "sign-clear")), None)
    caught = any(x["kind"] == "sign-reached" and x["seen"] for x in signs)
    return {
        "full": info["full"],
        "passed": int(v["passed"]),
        "both": info["two"],
        "allUp": info["allUp"],
        "up": info["up"],
        "dead": info["dead"],
        "stable": info["stable"],
        "dying": info["dying"],
        "noOne": info["noneUp"],
        "fallen": sum(x["kind"] == "fallen" for x in v["care"]),
        "hp": sum(x["hp"] for x in v["final"]),
        "first": v["actors"][1][2][0],
        "paid": sum(
            i == 4 and g == "cleric" and via == "slot" for t, g, op, i, via, d in casts
        ),
        "fourth": v["actors"][1][2][3],
        "aliveWard": int(
            bool(
                protection
                and protection.spell == "Death Ward"
                and protection.remaining(v["at"])
            )
        ),
        "triggered": int(bool(fired)),
        "immediate": int(
            bool(
                fired
                and any(
                    t == fired["at"] and i == q["ward"] and left == 0
                    for t, i, by, hp, n, left, *_ in v["wardHits"]
                )
            )
        ),
        "exposed": int(bool(first)),
        "away": int(bool(first and first["away"])),
        "resisted": int(bool(first and first["check"] and first["check"]["passed"])),
        "denied": int(bool(first and first["sealed"])),
        "minute": int(bool(come and come["why"] == "duration")),
        "broken": int(bool(come and come["why"] == "broken")),
        "later": int(late),
        "sought": int(bool(seek)),
        "found": int(bool(seek and seek["found"])),
        "caught": int(caught),
        "house": int(
            v["last"]["at"] in ("near35", "area35", "post35", "white35-rim")
            and not v["last"]["dead"]
        ),
        "notConfirmed": int(not info["full"]),
    }


def event(v):
    p = clock.from_session(v)
    q = v["q"]
    used = v["wards"][1:]
    ban = v.get("banish", [])
    moved = [s for s in v.get("signs", []) if s["kind"].startswith("sign-")]
    looked = next((e for e in moved if e["kind"] in ("sign-clear", "sign-check")), None)
    passage = [t[0] for t in v["turns"] if t[2] == "cross-white"]
    return dict(
        level=q["level"],
        seed=q["seed"],
        mode=q["lane"],
        plan=q["arm"],
        at=v["at"],
        stop=initial.label(v),
        wardAt=used[0]["at"] if used else None,
        cast=p.start if p else None,
        activeSeconds=p.remaining(v["at"]) if p else None,
        exileAt=ban[0]["at"] if ban else None,
        returned=ban[-1]["at"] if ban and ban[-1]["kind"] == "exile-return" else None,
        lastAcross=max(passage) if len(passage) == 4 else None,
        searchAt=looked["at"] if looked else None,
        faces=" ".join(map(str, looked.get("dice", ()))) if looked else "",
        **single(v),
    )


def names(k):
    level, seed, _mode = k[:3]
    return ["all", str(level), "A" if seed < 310000 else "B"]


def cohort(rows):
    totals = defaultdict(Counter)
    details = []
    for k, v in sorted(rows.items()):
        mode, name = k[2:]
        points = single(v)
        full_keys = name in CORE
        source = "banish-local" if name.startswith("tracks-") else "keep"
        base = single(rows[(*k[:3], source)])
        step = initial.movement(base, points)
        require(
            points["paid"] + points["fourth"] == 3
            and points["up"] + points["dead"] + points["stable"] + points["dying"] == 4,
            "wrong roster or slots",
        )
        details.append(event(v) | dict(control=source, **step))
        segments = names(k) if full_keys else []
        if k[1] % 4 == 0:
            segments.append("stride")
        for part in segments:
            totals[mode, name, part, source].update(dict(n=1, **points, **step))
    out = []
    for (mode, plan, batch, source), x in sorted(totals.items()):
        require(
            x["n"] == {"all": 128, "stride": 32}.get(batch, 64)
            and x["gain"] - x["loss"] == x["delta"],
            "unpaired",
        )
        out.append(dict(mode=mode, plan=plan, part=batch, control=source, **x))
    require(len(out) == 66, "incomplete encounters")
    return details, out


def relay(ref, v):
    q = v["q"]
    e = v["extension"]
    ch = {z["name"]: z for z in e["points"]}
    on = "hour" in ch
    start = e["entry"]
    paid = clock.paid_hour(v)
    balance = clock.from_session(ref, e)
    ready = bool(balance and balance.remaining(e["at"]))
    since = ch["hour"]["at"] if on else None
    tally = Counter(i[1] for i in e["hits"] if i[3] > 0 and i[5] == 0)
    active = "barracks" in ch
    success = e["reason"] == "secured"
    first = single(ref)
    top = (
        sum(
            max(
                0,
                w["hp"]
                - z["maxHp"]
                + (15 if ref["q"]["boost"] and z["id"] != "rogue" else 0),
            )
            for w, z in zip(ch["hour"]["team"], ref["final"], strict=True)
        )
        if on
        else None
    )
    return {
        "level": q["level"],
        "seed": q["seed"],
        "mode": q["lane"],
        "plan": q["arm"],
        "window": q["window"],
        "reason": e["reason"],
        "begin": start,
        "arrive": e["arrival"],
        "at": e["at"],
        "firstFull": first["full"],
        "delivered": first["passed"],
        "firstDead": first["dead"],
        "hour": int(on),
        "rest": int(paid),
        "engaged": int(active),
        "secured": int(success),
        "complete": int(success and first["full"]),
        "standing": int(e["status"]),
        "bothStanding": int(success and e["status"] and first["full"]),
        "dead": sum(x["dead"] for x in e["heads"]),
        "down": sum(not x["hp"] and not x["dead"] for x in e["heads"]),
        "hp": sum(x["hp"] for x in e["heads"]),
        "fell": sum(tally.values()),
        "earlyWard": int(bool(ref["wards"][1:])),
        "laterWard": sum(x["kind"] == "ward-used" for x in e["events"]),
        "defended": int(bool(ready and active)),
        "protectedAtOrder": int(
            bool(balance and on and balance.start < since and balance.remaining(since))
        ),
        "secondsLeft": balance.remaining(e["at"]) if balance else None,
        "delayed": sum(r[2] == "cast-aid" for r in e["spent"]),
        "priorHigh": ref["actors"][1][2][3],
        "remaining": e["team"][1]["slots"][3],
        "healer": sum(
            z[2] in ("cast-healing-word", "cast-cure-wounds") for z in e["spent"]
        ),
        "hits": sum(z[4] > 0 for z in e["hits"]),
        "HD": sum(x["hd"] for x in e["team"]),
        "spentHD": sum(
            a["hd"] - b["hd"]
            for a, b in zip(ch["together"]["team"], ch["hour"]["team"], strict=True)
        )
        if on
        else 0,
        "overBase": top,
        "casts": sum(bool(z[5]) for z in e["spent"]),
        "guards": len(e["guards"]),
        "replacementHP": sum(g["hp"] for g in e["live"]),
    }


def cover(rows, first):
    stats = defaultdict(Counter)
    detail = []
    for index, v in sorted(rows.items()):
        k = after.arm(v)
        a = relay(first[k], v)
        ref = rows[(*index[:4], "duty")]
        # No branch-specific information may alter the first objective, even
        # when the later assignment offered a real rest.
        require(
            ref["transition"] == v["transition"]
            and ref["extension"]["points"][:2] == v["extension"]["points"][:2],
            "foreknowledge of rest",
        )
        if a["plan"] == "late":
            control = rows[(*index[:3], "keep", index[-1])]
            require(
                v["transition"] == control["transition"]
                and v["extension"]["points"][:3] == control["extension"]["points"][:3],
                "early benefit from delay",
            )
        detail.append(a)
        values = {
            k: n
            for k, n in a.items()
            if k
            not in ("level", "seed", "begin", "arrive", "at", "secondsLeft", "overBase")
            and type(n) is int
        }
        for part in ("all", "shared"):
            if part == "shared" and not all(
                any(
                    p["name"] == "barracks"
                    for p in rows[(*index[:3], m, t)]["extension"]["points"]
                )
                for m in (*CORE, "late")
                for t in ("duty", "rest")
            ):
                continue
            stats[a["mode"], a["plan"], a["window"], part].update(dict(n=1, **values))
    out = []
    for (mode, plan, timing, part), x in sorted(stats.items()):
        require(
            x["n"] == (16 if part == "all" else x["engaged"])
            and x["complete"] <= x["firstFull"],
            "conditional cohort",
        )
        out.append(dict(mode=mode, plan=plan, window=timing, part=part, **x))
    require(len(out) == 48, "incomplete schedule")
    return detail, out


def keys(v):
    old = v["initial"]
    h = v["home"]
    q = v["q"]
    events = {s["step"]: s for s in h["events"]}
    pos = events.get("checked")
    spare = (
        sorted(
            k for k, _, owner in pos["keys"] if owner in ("rogue", "cleric", "warlock")
        )
        if pos
        else []
    )
    return {
        "level": q["level"],
        "seed": q["seed"],
        "mode": q["lane"],
        "plan": q["arm"],
        "first": old["at"],
        "status": h["why"],
        "full": single(old)["full"],
        "passed": int(old["passed"]),
        "checked": int(bool(pos)),
        "n": len(spare),
        "spare": " ".join(spare),
        "present": sum(x["at"] == "gatehouse" for x in events["end"]["positions"]),
        "time": events["end"]["at"],
        "rests": len(h["rests"]),
    }
