"""Independent checks of what was seen, heard, paid and finally delivered."""

from collections import Counter

from . import handoff_audit as prior
from . import terms, truce_shelf
from .chain_catalog import require


def choice(v):
    return next((e for e in v["decision"] if e["kind"] == "consider-terms"), None)


def exit_row(v):
    return next((e for e in v["decision"] if e["kind"] == "actual-departure"), None)


def speech(v):
    q = v["q"]
    plan, protection, confident, route = terms.PROFILES[q["policy"]]
    offered = [e for e in v["activity"] if e[2] == "offer-terms"]
    points = [e for e in v["decision"] if e["kind"] == "consider-terms"]
    helpers = [e for e in v["decision"] if e["kind"] == "support-terms"]
    require(
        len(offered) == len(points) <= 1 and len(helpers) <= int(plan == "help"),
        "repeated plea or fake helper",
    )
    require(
        [[h["at"], h["actor"], "support-terms", "main", h["to"]] for h in helpers]
        == [e for e in v["activity"] if e[2] == "support-terms"],
        "unpaid help",
    )
    p = choice(v)
    if p:
        i, at = p["actor"], p["at"]
        require(
            i in ("warlock", "rogue")
            and (i != "rogue" or "response" in q)
            and offered == [[at, i, "offer-terms", "main", None]]
            and v["terms"][0][0]
            <= at
            < v["terms"][0][0] + (12 if q.get("response") == "second" else 6),
            "no action in time",
        )
        e = p["evidence"]
        hits = [h for h in v["leverage"] if h[0] <= at and h[3] > 0]
        require(
            e["threatenedBy"] == list(dict.fromkeys(h[1] for h in hits))
            and i in e["seen"]
            and e["able"]
            and e["canTalk"]
            and e["terms"] == protection
            and e["confident"] == confident
            and e["strict"] == (q["policy"] == "half")
            and not e["breach"],
            "future evidence",
        )
        hp = hits[-1][4] if hits else 66
        repeat = any(h[1] in e["seen"] and h[3] >= hp for h in hits)
        require(
            e["injury"] == dict(repeatedCouldDrop=repeat, bloodied=hp <= 33),
            "invented injury",
        )
        danger = bool(set(e["threatenedBy"]) & set(e["seen"])) and (
            hp <= 33 if e["strict"] else repeat or len(e["seen"]) >= 2
        )
        require(
            p["danger"] == danger
            and e["exits"][0] == {"id": route, "possible": True}
            and p["route"] == route
            and p["clear"] == (confident or not e["openKey"]),
            "assumed threat or flight",
        )
        answer = (
            "no urgent bargain"
            if not danger
            else "prefer flight"
            if p["clear"]
            else "no assurance"
            if not protection
            else "hesitant"
        )
        help_used = any(
            h["actor"] == "cleric"
            and h["to"] == i
            and "cleric" in e["seen"]
            and 0 <= at - h["at"] < 6
            for h in helpers
        )
        require(
            answer == p["answer"]
            and p["helped"] == help_used
            and p["skill"] == "Persuasion",
            "unearned check",
        )
        n = 2 - int(help_used) if answer == "hesitant" else 0
        faces = [
            prior.draw(["2E/word/v1", q["seed"], q["level"], k], "little")
            for k in range(n)
        ]
        mod, floor = {"warlock": (9, 1), "rogue": (4, 10)}[i]
        total = mod + max(floor, min(faces)) if faces else None
        require(
            p["faces"] == faces
            and p["modifier"] == mod
            and p["minimum"] == floor
            and p["dc"] == (17 if n else None)
            and p["face"] == (min(faces) if n else None)
            and p["total"] == total
            and p["trust"] == (total is not None and total >= 17),
            "unearned trust",
        )
        if "entry" in v:
            require(
                not any(
                    t[0:2] == [at, i] and t[3] == "main" and t[2] != "offer-terms"
                    for t in v["entry"]
                ),
                "spoke after spending action",
            )
    hearing = [t for t in v["activity"] if t[2] == "interview" and t[4] == "phaia"]
    gifts = [e for e in v["terms"] if e[2] == "phaia-bargain"]
    require(len(gifts) <= len(hearing) <= int(bool(p and p["trust"])), "invented gift")
    if gifts:
        require(
            hearing == [[p["at"] + 6, p["actor"], "interview", "exclusive", "phaia"]]
            and gifts == [[p["at"] + 6, p["actor"], "phaia-bargain"]]
            and v["knowledge"][p["actor"]].count("lore") == 2,
            "unheard response",
        )
    if v["phases"]:
        require(
            "need-disruption" in v["knowledge"]["wizard"]
            and any(t[2] == "interview" and t[4] == "kelson" for t in v["activity"]),
            "missing lore",
        )
        if not v.get("books"):
            require(
                gifts
                and any(
                    t[1:] == [p["actor"], "report", "exclusive", "wizard"]
                    and t[0] >= gifts[0][0] + 6
                    for t in v["activity"]
                ),
                "missing transfer",
            )
    if not gifts and not v.get("books"):
        require("need-disruption" not in v["knowledge"]["wizard"], "borrowed fact")


def flight(v):
    q = v["q"]
    out = exit_row(v)
    if not v["terms"]:
        require(
            not out and not v["leverage"] and not choice(v) and not v["passed"],
            "spurious lab outcome",
        )
        return
    require(
        out and sum(e["kind"] == "actual-departure" for e in v["decision"]) == 1,
        "missing departure",
    )
    end = out["at"]
    intended = terms.PROFILES[q["policy"]][-1]
    attempts = [e for e in v["decision"] if e["kind"] == "vanish-court"]
    require(len(attempts) == int(intended == "court"), "reused obstructed target")
    blocked = bool(attempts and attempts[0]["blocked"])
    if blocked:
        require(
            attempts[0]["slots"] == 2
            and attempts[0]["at"] + 6 == end
            and any(
                when == attempts[0]["at"] and actor == "phaia" and 4 <= loss <= 24
                for when, actor, hp, loss, new in v["leverage"]
            ),
            "missing cost of obstruction",
        )
    require(
        out["key"]
        and out["released"] == any(e[2] == "phaia-bargain" for e in v["terms"])
        and out["atGate"] == ("gatehouse" if blocked else intended)
        and v["whereabouts"]["at"]
        == out["destination"]
        == v["pendant"]["position"]["at"]
        and v["pendant"]["id"] == "phaia-key"
        and v["pendant"]["heldBy"] == ["phaia"]
        and not v["pendant"]["destroyed"]
        and v["pendant"]["position"]["holder"] == "phaia"
        and end - v["terms"][0][0] in (6, 12, 18),
        "wrong exit or lost key",
    )
    if out["released"]:
        require(
            v["terms"][-1][0] <= end
            and not any(t[0] > v["terms"][-1][0] for t in v["leverage"]),
            "broken agreement",
        )
    actions = [e for e in v["activity"] if e[1] == "phaia"]
    if blocked:
        require(
            actions[0] == [end - 6, "phaia", "vanish-court", "main", None],
            "no paid teleport",
        )
        actions = actions[1:]
    require(all(t[0] == end for t in actions), "wrong window")
    base = [["withdraw-carefully", "main"], ["reach-field", "movement"]]
    if intended == "court" and not blocked:
        plan = [["vanish-court", "main"]]
        require(
            out["destination"] == "area32"
            and any(
                e["kind"] == "vanish-court"
                and not e["blocked"]
                and e["rank"] == 4
                and e["slots"] == 2
                and e["feet"] == 30
                for e in v["decision"]
            ),
            "unpaid door",
        )
    elif intended == "other-gate":
        plan = base + [["usurp-aperture", "free"], ["take-aperture", "movement"]]
        require(
            out["destination"] == "g101-rim"
            and any(
                e["kind"] == "portal-opened"
                and e["creator"] == "phaia"
                and e["at"] == end
                and e["from"] == "g31"
                and e["to"] == "g101"
                for e in v["seals"]
            )
            and any(
                e["kind"] == "key-applied"
                and e["gate"] == "g31"
                and e["actor"] == "phaia"
                and e["key"] == "phaia-key"
                and e["at"] == end
                for e in v["seals"]
            ),
            "wrong aperture",
        )
    else:
        plan = base + [["use-house", "free"]]
        require(
            out["destination"] == "gatehouse"
            and any(
                e["kind"] == "gatehouse-return"
                and e["at"] == end
                and e["key"] == "phaia-key"
                and e["from"] == "g31"
                for e in v["seals"]
            ),
            "teleport without key",
        )
    require([e[2:4] for e in actions] == plan, "unpaid escape")


def same_start(v, old):
    require(
        all(v[k] == old[k] for k in ("line", "earlier", "passage", "appearances")),
        "changed approach",
    )
    if not old["terms"] and not old.get("leverage"):
        require(
            all(
                v[k] == old[k]
                for k in (
                    "stop",
                    "actors",
                    "salvos",
                    "spells",
                    "final",
                    "shots",
                    "at",
                    "care",
                )
            ),
            "spurious intervention",
        )
    else:
        require(old["terms"][0] == v["terms"][0], "moved arrival")
        start = v["terms"][0][0]
        for name in ("salvos", "spells", "shots"):
            require(
                [e for e in v[name] if e[0] < start]
                == [e for e in old[name] if e[0] < start],
                "different combat prefix",
            )


def shelf(v, old):
    require(
        old["stop"] == "no bargain"
        and v["q"]["books"] in truce_shelf.SHELVES
        and all(
            v[k] == old[k]
            for k in (
                "leverage",
                "decision",
                "terms",
                "passage",
                "line",
                "earlier",
                "care",
                "whereabouts",
            )
        ),
        "selected different history",
    )
    traces = v["trail32"]
    shelf = v["books"]
    found = [e for e in shelf if e["kind"] == "shelf-found"]
    read = [e for e in shelf if e["kind"] == "examined-shelf"]
    require(len(read) <= len(found) <= 2, "blind retry")
    relevant = False
    for i, e in enumerate(read):
        room = truce_shelf.SHELVES[i]
        require(
            not relevant
            and found[i]["room"] == room == e["room"]
            and found[i]["actor"] == e["actor"] == "wizard"
            and e["at"] == e["start"] + 3600
            and e["before"] == e["after"]
            and [e["at"], "consult-books", room] in traces
            and [found[i]["at"], "check-quarter", room] in traces
            and any(
                t[1:] == ["walk", room] and found[i]["at"] <= t[0] <= e["start"]
                for t in traces
            ),
            "unpaid or repeated search",
        )
        relevant = room == v["q"]["books"]
        require(
            e["given"]
            == (
                ["vault3", "vault4"]
                if relevant
                else [f"temple{2 * i + 1}", f"temple{2 * i + 2}"]
            ),
            "wrong source",
        )
    require(
        relevant == ("need-disruption" in v["knowledge"]["wizard"])
        and (
            not v["phases"]
            or relevant
            and any(
                t[0] >= read[-1]["at"] and t[1:] == ["walk", "area31"] for t in traces
            )
        ),
        "unearned inference",
    )


def check(v):
    prior.gate(v)
    require(not v["problem"] and v["rankEligible"] is False, "not local")
    speech(v)
    flight(v)
    hp = 66
    for t, i, before, amount, after in v["leverage"]:
        require(
            hp == before
            and after == max(0, before - amount)
            and (
                any(a[0] == t and a[1] == i and a[5] == "phaia" for a in v["spells"])
                or i == "phaia"
                and any(
                    e["at"] == t and e["kind"] == "vanish-court" and e["blocked"]
                    for e in v["decision"]
                )
            ),
            "wrong injury",
        )
        hp = after
    require(hp == v["whereabouts"]["hp"], "unverified HP")
    if v["terms"]:
        shots = Counter(e[1] for e in v["spells"] if e[5] == "phaia")
        require(
            (
                1 <= shots["wizard"] <= 2
                if "pace" in v["q"]
                else shots["wizard"] == int(v["q"]["policy"] != "quiet")
            )
            and shots["cleric"] <= int(v["q"]["policy"] == "volley"),
            "unplanned intervention",
        )

    if "pace" in v["q"] and v["terms"]:
        start = v["terms"][0][0]
        darts = [e for e in v["spells"] if e[1] == "wizard" and e[5] == "phaia"]
        require(
            darts[0] == [start, "wizard", "cast-magic-missile", 5, "slot", "phaia"],
            "changed preparation",
        )
        if len(darts) > 1:
            require(
                v["q"]["response"] == "second"
                and darts[1][0] == start + 6
                and v["leverage"][0][-1] > 33
                and (not choice(v) or choice(v)["at"] >= darts[1][0]),
                "free second attack or attack after offer",
            )
