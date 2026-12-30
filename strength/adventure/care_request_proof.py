"""A second implementation checks each conversation and the physical bottle."""

from itertools import pairwise

from strength.adventure import den_reentry_proof as last
from strength.adventure import grid_policy
from strength.adventure import responder_chamber as steps
from strength.adventure import turn_road_review as day
from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.validation import digest

ROLES = last.IDS
event = last.event
many = last.select


def precedent():
    from strength.adventure import mouth_report, niche_report, turn_population

    roster = turn_population.selected()
    pair = {}
    for v in niche_report.rows("receipts"):
        if v["stage"] not in ("sample", "repeat") or v["choice"] not in (
            "listen-regular",
            "embers-regular",
        ):
            continue
        pair.setdefault(v["leaf"], {})[v["choice"]] = v
    for k, v in pair.items():
        l = v["listen-regular"]
        roster[k] = (
            v["embers-regular"]
            if int(l["offered"])
            and not int(l["heard"])
            and (int(l["fit"]) < 3 or not int(l["healer"]))
            else l
        )
    for v in mouth_report.rows("records"):
        if v["study"] == "base" and v["mode"] == "listen":
            roster[v["leaf"]] = v
    return roster


def state(x):
    life = day.previous.book.day.status(x)
    require(
        not x["rankEligible"]
        and len(life) == 4
        and x["cut"] <= 259200
        and (x["objectives"][1][2] is True) == x["delivered"]
        and (x["objectives"][0][2] is True) == bool(x["cargo"]),
        "unpaid objective",
    )
    require(
        [k["at"] for k in x["receipts"] if k["id"] == "hand-over"]
        == ([x["cargo"]] if x["cargo"] else []),
        "cargo receipt",
    )
    if x["delivered"]:
        guide = x["guide"]
        require(
            guide["at"] == "village"
            and not guide["dead"]
            and not guide["bound"]
            and guide["rescuedAt"] <= x["cut"]
            and [t["to"] for t in x["legs"] if "guide" in t["roster"]]
            == ["threshold", "junction", "village"]
            and all(many(x["trace"], k) for k in ("evidence", "presented", "ransom")),
            "unverified return",
        )
    return {
        "life": life,
        "cargo": int(bool(x["cargo"])),
        "hostage": int(x["delivered"]),
        "openCargo": int(x["objectives"][0][2] is None),
        "openHostage": int(x["objectives"][1][2] is None),
        "safe": life.count("V"),
        "dead": life.count("D"),
        "unknown": life.count("?"),
        "selfSafe": int(life[0] == "V"),
        "othersSafe": life[1:].count("V"),
        "score": 75 * int(bool(x["cargo"])) + 25 * int(x["delivered"]),
    }


def context(x, late):
    log = x["trace"]
    if late:
        log = log[log.index(event(log, "fork")) + 1 :]
    return log


def matchPrefix(before, x, late):
    require(
        x["q"] == before["q"] | {"care": x["q"]["care"]}
        or not late
        and x["q"]
        == before["q"]
        | {"care": x["q"]["care"], "rim": {"mode": "embers", "policy": "regular"}},
        "different actors or seed",
    )
    expected = before["trace"]
    here = x["trace"]
    request = event(here, "care-intent")
    if late:
        old = event(expected, "own-decision") or event(expected, "second-choice")
        if not old:
            require(
                not request and all(x[k] == before[k] for k in before if k != "q"),
                "changed trip missing its meeting",
            )
            return
        require(
            request
            and request["time"] == old["time"]
            and here[: here.index(request)] == expected[: expected.index(old)],
            "earlier question",
        )
        require(
            before["receipts"] == x["receipts"] and before["rest"] == x["rest"],
            "lost payment or rest",
        )
        require(event(here, "fork") == event(expected, "fork"), "different recovery")
    else:
        rest = event(expected, "short-rest")
        require(
            rest is not None and event(here, "short-rest") == rest, "lost previous rest"
        )
        require(
            here[: here.index(rest) + 1] == expected[: expected.index(rest) + 1],
            "different H6 contract",
        )
        require(
            (not request or request["time"] == rest["time"])
            and x["h6"] == before["h6"],
            "premature offer",
        )
    stop = request["time"] if request else event(expected, "short-rest")["time"]
    for key in ("receipts", "legs"):
        require(
            [t for t in x[key] if t["at"] <= stop]
            == [t for t in before[key] if t["at"] <= stop],
            "receipt before conversation",
        )
    require(
        [t for t in x["cost"] if t[0] <= stop]
        == [t for t in before["cost"] if t[0] <= stop],
        "changed upstream payment",
    )


def social(log, seed, plan, priorChoice, late):
    t = event(log, "care-intent")
    a = event(log, "care-reply")
    notice = event(log, "care-handed")
    decision = event(log, "care-decision")
    if not t:
        require(not a and not notice and not decision, "unrequested help")
        return
    facts = t["request"]
    bag = t["group"]
    priest = bag[1]
    available = bool(priest[0] > 0 and not priest[1] and any(priest[3]))
    require(
        facts
        == {
            "audience": True,
            "sharedLanguage": True,
            "activeDeal": True,
            "able": True,
            "knownAid": None,
            "available": available,
            "asked": False,
        }
        and t["query"] == (None if available else "care"),
        "request influenced by private inventory",
    )
    if late:
        require(t["word"] == priorChoice["terms"], "overwrote original reply")
    else:
        require(t["word"] == "continue", "wrong agreement")
    if not t["query"]:
        require(
            not a and not notice and decision["time"] == t["time"],
            "paid for a question not asked",
        )
        return
    require(
        a["by"] == t["caller"]
        and a["start"] >= t["time"]
        and a["time"] - a["start"] == 6,
        "no speech turn",
    )
    consent = plan["consent"]
    out = "no"
    faces = []
    if t["word"] == "continue":
        if consent in ("hostile", "indifferent"):
            faces = [
                roll(seed, 20, "den-aid", "petition", a["by"], i)
                for i in range(2 if consent == "hostile" else 1)
            ]
            require(
                a["total"] == min(faces) + a["bonus"] and a["dc"] == 15, "wrong check"
            )
            if a["total"] >= 15:
                out = "take"
        else:
            out = {
                "decline": "no",
                "show": "shown",
                "local": "treat-here",
                "offer": "take",
            }[consent]
    require(a["reply"] == out and a["dice"] == faces, "unjustified answer")
    if out == "take":
        u = event(log, "care-plan")
        line = u["line"]
        require(
            set(line) == set(t["people"]) and len(set(line)) == len(line),
            "impossible order",
        )
        seat = {"front": 0, "second": min(len(line) - 1, 1), "last": len(line) - 1}[
            plan["seat"]
        ]
        require(u["who"] == line[seat] and u["time"] == a["time"], "post hoc bearer")
        if notice:
            require(
                notice["held"] == notice["who"] == u["who"]
                and notice["time"] == notice["start"] + 18
                and notice["start"] >= u["time"]
                and u["space"] >= 0.5
                and notice["time"] == decision["time"],
                "unpaid handoff",
            )
        else:
            require(event(log, "care-not-received"), "lost transfer")
    else:
        require(not notice, "promise credited as inventory")
    require(
        bool(notice) == decision["facts"]["held"]
        and not decision["facts"]["spell"]
        and decision["time"] >= a["time"],
        "foreign stock",
    )
    if late:
        require(
            not (decision["order"] == "shaft" and not notice)
            and (not notice or t["word"] == "continue"),
            "reconsideration without portable support",
        )


def battle(x, zone):
    if not zone.get("calls"):
        return [], []
    return zone["calls"], next(
        t for t in reversed(x["turnLedger"]) if t["name"] == "h8"
    )["turns"]


def book(x, log, plan, seed):
    issue = event(log, "care-handed")
    t = event(log, "care-dose")
    contact = event(log, "contact")
    z, turns = battle(x, x["chiefState"]) if contact else ([], [])
    use = event(z, "aid-used")
    require(not (t and use), "double consumption")
    consumed = t or use
    proof = []
    hand = issue["who"] if issue else ""
    if hand:
        proof.append([issue["time"], "h6", "Yeemik", hand])
    giver = target = kind = at = ""
    restored = 0
    ready = action = miss = lost = 0
    if consumed:
        require(plan["use"] != "keep", "used a reserved item")
        dice = [roll(seed, 4, "den-aid", "sole-dose", i) for i in range(2)]
        require(
            dice == consumed["dice"]
            and sum(dice) + 2 == consumed["amount"]
            and 0 < consumed["healed"] <= consumed["amount"],
            "dose altered",
        )
        restored = consumed["healed"]
    reach = many(log, "care-reach")
    interruptions = many(log, "care-interrupted")
    for row in interruptions:
        require(
            any(
                w["time"] + row["elapsed"] == row["time"]
                and w["id"] == row["id"]
                and w["target"] == row["target"]
                for w in reach
            )
            and (row["hp"] or row["dead"])
            and row["held"] == row["id"] == hand,
            "interruption lost the bottle",
        )
    if use:
        at, giver, target, kind = use["at"], use["id"], use["target"], use["site"]
        require(
            hand == use["giver"]
            and (giver == hand or plan["share"] and hand == target)
            and issue["time"] < at
            and contact["time"] <= at
            and use["after"] == use["hp"] + restored,
            "unpaid use",
        )
        if use["hp"]:
            require(giver == target and plan["use"] == "early", "healthy recipient")
        swing = next(
            t
            for t in turns
            if t["phase"] == "turn" and (t["rd"], t["ord"]) == (use["rd"], use["ord"])
        )
        paid = [v for u, v in swing["actions"] if u == giver]
        require(
            swing["at"] == at
            and swing["seat"] == ROLES.index(giver)
            and swing["ready"][0]
            and paid.count("Potion of Healing") == 1
            and any(
                i == ROLES.index(target) and after[0] == use["after"]
                for i, _, after in swing["changes"]
            ),
            "not on the user's turn",
        )
        opening = many(z, "aid-opportunity")
        valid = next(
            t
            for t in reversed(opening)
            if t["id"] == giver and t["rd"] == use["rd"] and t["ord"] == use["ord"]
        )
        require(
            valid["bonus"]
            and valid["hands"]
            and not valid["object"]
            and valid["site"] == kind,
            "occupied hand or action",
        )
        proof.append([at, "h8", hand, None])
        suffix = [
            t
            for t in turns
            if t["phase"] == "turn"
            and t["seat"] == ROLES.index(target)
            and (t["rd"], t["ord"]) > (use["rd"], use["ord"])
        ]
        if giver != target:
            ready = int(bool(suffix and suffix[0].get("ready", [0])[0]))
            action = int(bool(ready and (suffix[0]["actions"] or suffix[0]["spells"])))
            miss = int(not suffix)
            lost = int(bool(suffix) and not ready)
    elif t:
        at, giver, target, kind = t["time"], t["giver"], t["id"], t["kind"]
        if kind == "here":
            reply = event(log, "care-reply")
            require(
                giver == "Yeemik"
                and not issue
                and reply["reply"] == "treat-here"
                and at >= reply["time"] + 18,
                "unoffered healing",
            )
            proof.append([at, "h6", giver, None])
        else:
            require(
                kind == "foot"
                and giver == hand
                and t["hp"] == 0
                and any(
                    w["id"] == w["held"] == giver
                    and target == w["target"]
                    and giver in w["ground"]
                    and w["elapsed"] == (12 if plan.get("slow") else 6)
                    and w["time"] + w["elapsed"] == at
                    for w in reach
                ),
                "remote feeding",
            )
            proof.append([at, "h8", giver, None])
    require(
        [[k, t["at"], t["fromHolder"], t["toHolder"]] for k, t in x["custody"]] == proof
        and log[-1]["stockpile"]["chiefPotion"] == int(not consumed),
        "inventory mismatch",
    )
    return {
        "bearer": hand,
        "receipts": len(proof),
        "used": int(bool(consumed)),
        "place": kind,
        "user": giver,
        "patient": target,
        "at": at,
        "hp": restored,
        "fed": int(bool(use and giver != target)),
        "ready": ready,
        "acted": action,
        "noTurn": miss,
        "lost": lost,
        "interrupted": len(interruptions),
        "moved": len(many(z, "aid-move")),
        "opportunities": len(many(z, "aid-opportunity")),
        "share": int(bool(use and hand != giver)),
        "unused": int(bool(hand and not consumed)),
    }


def geometry(mode, key, row):
    if row is None:
        return
    x, tiles, late, log = row
    check = grid_policy.consistent
    if late:
        last.physical(
            mode,
            key,
            (
                {"ready": event(x["trace"], "fork")["time"], "level": x["q"]["level"]},
                x,
                log,
                tiles,
            ),
        )
    else:
        steps.path_check(
            mode, tiles["h8"], [z for _, z in x["roomLog"] if z["room"] == "h8"]
        )
        study = event(log, "rim-decision")
        if study:
            for z in study["study"]["checks"]:
                check(
                    z["distance"] == last.calls.earlier.length(mode, (19, 11), z["at"])
                    and z["line"]
                    == last.calls.earlier.sight(tiles["h8"], (19, 11), tuple(z["at"])),
                    "sight",
                )
    if event(log, "contact"):
        z = x["chiefState"].get("calls", [])
        for w in many(z, "aid-move"):
            cost = 0
            phase = w["phase"]
            for a, b in pairwise(w["path"]):
                diag = a[0] != b[0] and a[1] != b[1]
                check(
                    tuple(a) in tiles["h8"]
                    and tuple(b) in tiles["h8"]
                    and max(abs(a[0] - b[0]), abs(a[1] - b[1])) == 1
                    and (
                        not diag
                        or (a[0], b[1]) in tiles["h8"]
                        and (b[0], a[1]) in tiles["h8"]
                    ),
                    "impossible rescue move",
                )
                cost += 5 + 5 * int(diag and mode == "alternating" and phase % 2 == 1)
                phase += int(diag)
            check(cost == w["paid"] <= w["available"], "invalid approach")
        if t := event(z, "aid-used"):
            if t["site"] == "upper":
                a, b = t["origin"], t["goal"]
                check(
                    tuple(a) in tiles["h8"]
                    and tuple(b) in tiles["h8"]
                    and last.calls.earlier.length(mode, a, b) == t["dist"] <= 5
                    and (a[0], b[1]) in tiles["h8"]
                    and (b[0], a[1]) in tiles["h8"],
                    "out of reach",
                )
            else:
                check(
                    t["origin"] is t["goal"] is None and t["dist"] <= 5,
                    "crossed vertical separation",
                )


def verify(v, old, x, plan, label, later, before):
    late = later != "initial"
    seed = int(v["seed"])
    if late:
        seed = event(x["trace"], "guard-return")["newSeed"]
    matchPrefix(before, x, late)
    log = context(x, late)
    social(
        log,
        seed,
        plan,
        event(before["trace"], "own-decision")
        or {
            "terms": (event(before["trace"], "second-choice") or {})
            .get("view", {})
            .get("word")
        },
        late,
    )
    consumed = book(x, log, plan, seed)
    result = state(x)
    if late:
        require(
            result["life"].count("D") >= 1 and x["cargo"] == old["cargo"],
            "old casualty or receipt changed",
        )
    q = event(log, "care-intent")
    a = event(log, "care-reply") or {}
    decision = event(log, "care-decision") or {}
    t = event(log, "second-choice") or {}
    who = event(log, "care-handed")
    arm, _, copy = later.partition("-")
    prefix = log[: log.index(q)] if q else log
    rec = {k: v[k] for k in ("seed", "level", "grid", "side", "face")}
    rec.update(
        leaf=v.get("receipt", v.get("leaf")),
        visit=arm,
        copy=copy or 0,
        trial=label,
        speaker=(q or {}).get("caller", ""),
        query=(q or {}).get("query") or "",
        start=(q or {}).get("time", ""),
        terms=(q or {}).get("word", ""),
        reply=a.get("reply", ""),
        total=a.get("total", ""),
        ask=int(bool(a)),
        permission=int(a.get("reply") == "take"),
        issued=int(bool(who)),
        firstMoved=int(bool(event(log, "lineup"))),
        meeting=int(bool(q)),
        shortage=int(bool(q and not q["request"]["available"])),
        newPlan=decision.get("order", ""),
        committed=int(t.get("route") == "shaft"),
        fight=int(bool(event(log, "contact"))),
        effective=int(bool(event(log, "care-reach"))),
        cut=x["cut"],
        end=x["parley"],
        signed=x["cargo"] or "",
        before=digest(prefix),
        stamp=digest(x),
        **consumed,
        **result,
    )
    return rec, log


def ledger(x, log):
    z = x["chiefState"].get("calls", []) if event(log, "contact") else []
    use = event(z, "aid-used")
    detail = {
        "support": [t for t in log if t["type"].startswith("care-")],
        "custody": x["custody"],
        "calls": [t for t in z if t["type"].startswith("aid-")],
        "events": [
            [t["time"], t["type"]]
            for t in log
            if t["type"]
            in ("evidence", "presented", "ransom", "finish", "leg", "contact")
        ],
    }
    if use:
        rounds = x["turnLedger"][-1]["turns"]
        detail["window"] = [
            t
            for t in rounds
            if t["phase"] == "turn"
            and (t["rd"], t["ord"]) >= (use["rd"], use["ord"])
            and t["rd"] <= use["rd"] + 1
        ]
    return detail
