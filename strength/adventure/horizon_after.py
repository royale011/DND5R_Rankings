"""Reconcile the receipt, hour, keystones and second task without backfilling a score."""

from collections import Counter

from . import horizon_check as verify
from .chain_catalog import require


def arm(v):
    q = v["q"]
    return q["level"], q["seed"], q["lane"], "keep" if q["arm"] == "late" else q["arm"]


def follow(v, old, *, before_watch=False):
    q, e = v["q"], v["extension"]
    a = e["points"]
    team = a[0]["team"]
    t = v["transition"]
    for k, x in t.items():
        if k == "banish" and k not in old:
            require(not x, "unearned control")
        elif k != "giantKey" or k in old:
            require(x == old[k], "initial phase changed " + k)
    require(
        e["originalCreditFrozen"]
        and t["at"] == a[0]["at"] == e["entry"] <= e["at"] < 28800,
        "lost receipt",
    )
    for i, x in enumerate(team):
        name, hp, s = t["actors"][i]
        require(
            x["id"] == name
            and x["hp"] == hp
            and x["slots"] == s
            and x["hd"] == t["stock"][i][1]
            and x["maximum"] == t["final"][i]["maxHp"]
            and x["point"] == t["final"][i]["at"],
            "refreshed unit",
        )
    pa = {x["name"]: x for x in a}
    if e["reason"] in ("no-handoff", "not-ready"):
        require(
            len(a) == 1
            and not e["rests"]
            and not e["spent"]
            and e["at"] == e["entry"]
            and (
                not t["passed"]
                if e["reason"] == "no-handoff"
                else t["passed"] and not all(x["hp"] for x in team)
            ),
            "false reunion",
        )
        return
    require(
        t["passed"]
        and all(x["hp"] for x in team)
        and team[0]["point"] == "gatehouse"
        and all(x["point"] == "g33-rim" for x in team[1:]),
        "wrong party",
    )
    require(
        e["spent"][0][1:4] == ["wizard", "entry-circle", "free"]
        and e["key"] == t["key"]
        and "together" in pa
        and all(m["point"] == "area33" for m in pa["together"]["team"]),
        "no meeting",
    )
    if "hour" not in pa:
        require(
            e["reason"] in ("unavailable", "alert-before-hour") and not e["rests"],
            "unearned hour",
        )
        return
    start, end = pa["together"], pa["hour"]
    require(
        end["at"] == start["at"] + 3600
        and all(h["point"] == "area33" for h in end["team"]),
        "wrong time",
    )
    actions = [
        (tick, hero, op)
        for tick, hero, op, kind, *_ in e["spent"]
        if op in ("short-rest", "carry-stores") and kind == "exclusive"
    ]
    rested = q["window"] == "rest"
    require(
        sorted(actions)
        == sorted(
            (end["at"], id_, "short-rest" if rested else "carry-stores")
            for id_ in verify.NAMES
        ),
        "wrong assignment",
    )
    require(
        e["alert"]["project"] == t["alert"]["project"] + int(rested)
        and len(e["rests"]) == 4 * int(rested)
        and e["alert"]["book"] == 0,
        "unaccounted alert",
    )
    if rested:
        require(
            {
                f["actorId"]
                for f in e["rests"]
                if f["at"] == end["at"] and f["completed"] and f["kind"] == "short-rest"
            }
            == set(verify.NAMES),
            "unpaid rest",
        )
    else:
        require(start["team"] == end["team"], "recovery on duty")
    for i, (u, z) in enumerate(zip(start["team"], end["team"], strict=True)):
        require(
            u["id"] == z["id"]
            and 0 <= z["hd"] <= u["hd"]
            and u["hp"] <= z["hp"] <= u["maximum"] == z["maximum"],
            "health carry",
        )
        if u["hp"] < z["hp"]:
            require(u["hd"] > z["hd"], "free healing")
        if z["id"] in ("cleric", "rogue"):
            require(z["slots"] == u["slots"], "cleric cannot refill")
        if rested and z["id"] == "warlock":
            require(z["slots"] == t["stock"][i][2], "unrecovered pact")
        if z["id"] == "wizard":
            spent = sum(
                k * (b - a)
                for k, (a, b) in enumerate(zip(u["slots"], z["slots"], strict=True), 1)
            )
            require(
                0 <= spent <= 5
                and (
                    not spent
                    or rested
                    and "recovery" in z["spent"]
                    and "recovery" not in u["spent"]
                ),
                "arcane recovery",
            )
        used = Counter(x[5] for x in e["spent"] if x[1] == z["id"] and x[5])
        final = e["team"][i]
        require(
            final["id"] == z["id"]
            and all(
                n - used[k] == m >= 0
                for k, (n, m) in enumerate(
                    zip(z["slots"], final["slots"], strict=True), 1
                )
            ),
            "lost continuation payment",
        )
    later = [x for x in e["events"] if x["kind"] == "early-aid"]
    require(
        len(later)
        == sum(t[2] == "cast-aid" and t[5] == 4 for t in e["spent"])
        <= int(q["delay"]),
        "duplicate aid",
    )
    if later:
        require(
            end["at"] <= later[0]["at"]
            and later[0]["amount"] == 15
            and later[0]["targets"] == list(verify.NAMES[:3]),
            "unavailable cast",
        )
    buffs = old["invested"] + later
    require(len(buffs) <= 1, "stacked Aid")
    for b in buffs:
        require(b["end"] == b["at"] + 28800 > e["at"], "expired")
    for i, g in enumerate(e["heads"]):
        bonus = 15 if later and g["id"] in later[0]["targets"] else 0
        require(g["maxHp"] == team[i]["maximum"] + bonus, "lost protection")
    used = [x for x in e["events"] if x["kind"] == "ward-used"]
    prior = old["wards"]
    active = len(prior) == 1
    require(
        all(
            x[-1] == next(g["maxHp"] for g in e["heads"] if g["id"] == x[1])
            for x in e["hits"]
        ),
        "lost maximum",
    )
    verify.protect(
        q["ward"] if active else None,
        prior[0] if active else None,
        [h[:-1] for h in e["hits"]],
        used,
        e["guards"],
    )
    if "barracks" in pa:
        require(
            len(e["live"]) == 10
            and e["arrival"]
            and e["arrival"] <= pa["barracks"]["at"]
            and all(x["point"] == "area35" for x in pa["barracks"]["team"]),
            "unpaid trip",
        )
    if e["reason"] == "secured":
        require(
            "barracks" in pa
            and not any(g["hp"] for g in e["live"])
            and e["guards"]
            and (
                e["giant"]["at"] not in ("near35", "area35", "post35", "white35-rim")
                or e["giant"]["dead"]
                or before_watch
                and e["giant"]["hp"] == 0
            ),
            "unresolved defenders",
        )
    require(not any(x["at"] > e["at"] for x in e["events"]), "overtime")


def shelter(v):
    b = v["initial"]
    require(b["q"] == v["q"], "wrong team")
    verify.opening(b)
    result = v["home"]
    events = {x["step"]: x for x in result["events"]}
    require(
        events["given"]["positions"] == b["final"] and events["given"]["at"] == b["at"],
        "different hazard",
    )
    exits = [x for x in result["actions"] if x[2] == "return-gatehouse"]
    if result["why"] == "sheltered":
        require(
            b["passed"]
            and len(exits) == len({r[4] for r in exits}) == 3
            and {x[1] for x in exits} == set(verify.NAMES[1:])
            and len(result["rests"]) == 4,
            "missing keys",
        )
        keys = {k: i for k, pos, i in events["checked"]["keys"]}
        for t, i, op, ch, k in exits:
            require(keys[k] == i and ch == "free", "borrowed passage")
        require(
            events["end"]["at"] == events["together"]["at"] + 3600
            and all(x["at"] == "gatehouse" for x in events["together"]["positions"]),
            "not assembled",
        )
    else:
        require(not result["rests"], "no shelter")
    if b["passed"]:
        for event in result["events"]:
            require(
                any(
                    k == "rebel-key" and id_ == "follow-lead"
                    for k, _, id_ in event["keys"]
                ),
                "borrowed follow-up key",
            )


def tracks(v, b):
    signs = [x for x in v["signs"] if x["kind"].startswith("sign-")]
    require(v["banish"] == b["banish"], "different banishment")
    if not signs:
        require(
            v["turns"] == b["turns"]
            and v["final"] == b["final"]
            and v["passed"] == b["passed"],
            "unearned change",
        )
        return
    entry = v["banish"][-1]
    require(
        entry["kind"] == "exile-return"
        and entry["point"] == "near35"
        and signs[0]["at"] == entry["at"] + 6,
        "mistimed chase",
    )
    at = signs[0]["at"]
    checks = [e for e in signs if e["kind"] in ("sign-clear", "sign-check")]
    (one,) = checks
    require(
        one["at"] == at
        and one["n"] == sum(x[2] == "cross-white" and x[0] < at for x in b["turns"]),
        "unknown crossing",
    )
    quick = v["q"]["trace"] == "clear"
    if not quick:
        require(
            one["dc"] == 15
            and one["mod"] == -1
            and len(one["dice"]) == 1 + int(one["n"] > 1)
            and one["found"] == (bool(one["n"]) and max(one["dice"]) - 1 >= 15),
            "unearned information",
        )
    spent = Counter()
    for part in signs:
        if part["kind"] == "sign-step":
            spent[part["at"]] += part["feet"]
    for tick, feet in spent.items():
        require(feet <= (60 if quick and tick == at else 30), "movement")
    require(all(e[0] != at for e in v["salvos"] if e[1] == "troll35"), "free attack")
    passage = [e for e in signs if e.get("to") == "white32-rim"]
    require(
        len(passage) == int(one["found"])
        and all(e["key"] and e["at"] == at + (0 if quick else 6) for e in passage),
        "missed gate",
    )


def watch(plain, trial, ref):
    q = trial["q"]
    base = plain["extension"]
    e = trial["extension"]
    follow(trial, ref)
    require(plain["transition"] == trial["transition"], "unmatched opening ammunition")
    pairs = e["arrows"]
    cap = 40 if q["spare"] else 20
    require(
        [p[2] for p in pairs] == list(range(cap - 1, cap - len(pairs) - 1, -1))
        and len(pairs) <= cap,
        "wrong arrow charge",
    )
    shots = [
        s[0]
        for s in trial["transition"]["turns"] + e["spent"]
        if s[2] == "fire-shortbow"
    ]
    require(shots == [p[0] for p in pairs], "free shots")
    for views in (base, e):
        require(
            views["points"][0] == base["points"][0]
            and views["points"][:3] == base["points"][:3],
            "altered recovery",
        )
    if (
        base["reason"] == "secured"
        and base["giant"]["hp"] == 0
        and not base["giant"]["dead"]
    ):
        require(
            e["growth"]
            and e["growth"][-1]["at"] >= base["at"] + 6
            and e["growth"][-1]["dead"] == e["giant"]["dead"],
            "skipped regeneration",
        )
    if not q["spare"]:
        require(e["spent"][: len(base["spent"])] == base["spent"], "different quiver")


def door(v):
    shelter(v)
    z = v["initial"]
    if v["q"].get("courtKey"):
        red = z["red"]
        for e in red:
            if e["kind"] == "red-examined":
                require(
                    any(
                        x["kind"] == "red-seen"
                        and e["by"] in x["by"]
                        and x["at"] <= e["at"]
                        for x in red
                    ),
                    "invisible body",
                )
        for tick, who, op, ch, value, *_ in z["turns"]:
            if op == "take" and value == "key-court":
                require(
                    any(
                        e["kind"] == "red-examined"
                        and e["by"] == who
                        and e["at"] <= tick
                        for e in red
                    ),
                    "unexamined key",
                )
    keys = {
        k
        for c in v["home"]["events"]
        for k, p, h in c["keys"]
        if h in ("cleric", "warlock", "rogue")
    }
    taken = {a[4] for a in z["turns"] + v["home"]["actions"] if a[2] == "take"}
    require(keys <= taken, "unearned extra key")


def resumed(v, old):
    if old["stop"] == "reassess":
        z = v["branch"][-1]
        require(
            z["stage"] == "recovered"
            and z["at"] == old["at"]
            and z["positions"] == old["final"]
            and z["key"] == old["key"]
            and z["actors"] == old["actors"],
            "stale handoff",
        )
        require(
            v["turns"][: len(old["turns"])] == old["turns"]
            and any(
                e[0] >= z["at"]
                and e[1] == z["key"]["holder"]
                and e[2] == "give"
                and e[4] == "wizard"
                for e in v["turns"]
            )
            and v["communications"][-1]["received"],
            "unearned help",
        )
    else:
        require(v["turns"] == old["turns"], "changed control")
