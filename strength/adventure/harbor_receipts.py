"""Independent item and payment reconstruction. No access to player decision code."""

from . import aid_checks as aid
from . import course_evidence as course
from . import relief_ledger
from . import response_value as scoring
from .field_profiles import require

NIGHT = 61200
HOME = 7200
JEWELS = ("B6-gem", "B13-gem")
ORIGIN = ("B6-room", "B13-hoard")


def custody(item, number, limit):
    last = -1
    time = 0
    spot = ORIGIN[number]
    owner = None
    found = depart = arrive = mount = by = None
    for step, when, act, at, holder in item["custody"]:
        require(
            type(when) is int
            and last < step
            and time <= when <= limit
            and mount is None,
            "late, stale, or duplicated transfer",
        )
        require(
            (holder in aid.MEMBERS and act != "install")
            or (holder is None and act == "install"),
            "untracked carrier",
        )
        if act == "take":
            require(
                owner is None and found is None and at == spot and when < NIGHT,
                "missed pickup",
            )
            found = when
        elif act == "give":
            require(
                owner
                and holder != owner
                and at == spot
                and (when < NIGHT or at in ("square", "vane")),
                "discontinuous handoff",
            )
        elif act == "journey":
            require(
                owner
                and owner == holder
                and spot == "cove"
                and at == "square"
                and depart is None,
                "wrong journey",
            )
            depart = when - HOME
            require(
                time <= depart < NIGHT,
                "custody before departure or strict cutoff violated",
            )
            by = owner
            arrive = when
        elif act == "install":
            require(
                owner
                and arrive is not None
                and spot == at == "vane"
                and holder is None,
                "missing item at installation",
            )
            mount = when
        else:
            require(
                owner
                and owner == holder
                and at != spot
                and act in ("move", "cast:Dimension Door"),
                "invalid movement",
            )
            if arrive is not None:
                require(
                    act == "move" and spot == "square" and at == "vane",
                    "left the village",
                )
            else:
                require(
                    when < NIGHT and at not in ("square", "vane"),
                    "extra exploration time",
                )
        last, time, spot, owner = step, when, at, holder
    require(
        [found, depart, arrive, mount, by]
        == [item[k] for k in ("taken", "departure", "completed", "mounted", "by")],
        "incorrect custody summary",
    )
    return found, depart, arrive, mount


def read_port(r):
    p = r["port"]
    require(
        p["nightAt"] == NIGHT
        and p["closed"] >= NIGHT
        and len(p["items"]) == 2
        and r["rankEligible"] is False,
        "wrong deadline",
    )
    values = [custody(item, i, p["closed"]) for i, item in enumerate(p["items"])]
    require([t[3] for t in values] == r["installed"], "wrong jewels")
    through = all(t[1] is not None for t in values)
    if p["closed"] > NIGHT:
        require(through, "post-night activity without both jewels")
    both = through and all(t[3] is not None for t in values)
    strict = both and max(r["installed"]) < NIGHT
    if any(k == "vane" for k, _ in r["gaps"]):
        require(r["vane"] is None and p["strict"] is None, "unresolved effect scored")
    else:
        require(
            r["vane"] is both and p["strict"] is strict,
            "unproved completion or pressure",
        )
    return values


def fire(r):
    if r["state"] == "declined":
        require(
            r["fireOut"]
            and not r["flow"]
            and not r["remaining"]
            and r["lost"] == 3
            and r["brief"] is not None
            and r["handover"]["external"] is not None,
            "unconfirmed external response",
        )
    else:
        relief_ledger.inspect(r, "tavern")
    w = r["witness"]
    result = {}
    actual = w["relief"]
    require(
        actual["state"] == r["state"]
        and r["saved"] == len(actual["rescued"])
        and r["lost"] == len(actual["lost"]),
        "wrong casualty count",
    )
    for k, (target, x, seconds) in enumerate(
        zip(aid.PEOPLE, w["exits"], r["arrived"], strict=True), 1
    ):
        require(
            sum(target in actual[what] for what in ("rescued", "lost", "unresolved"))
            == 1,
            "unconfirmed casualty",
        )
        seen = target in actual["rescued"]
        require((seconds is not None) == seen == (x is not None), "absent arrival")
        if seen:
            step, mover, when = x
            require(
                mover == target
                and when == w["fireAt"] + seconds < actual["at"]
                and any(
                    e.get("target") == target and e["step"] < step and e["at"] <= when
                    for e in r["flow"]
                ),
                "unearned rescue",
            )
        result[f"rescues/{k}"] = (
            True if seen else False if target in actual["lost"] else None
        )
    return result


def regular(r, q):
    require(
        (r["label"], r["seed"]) == (q["label"], q["world"]["seed"]),
        "different condition",
    )
    read_port(r)
    outcome = fire(r)
    aid.aftermath(r, q)
    return dict(outcome, vane=r["vane"])


def deadline(r, q, arm):
    result = regular(r, q)
    aid.payments(r, arm)
    course.preparations(r, q, "wizard")
    course.inspect_route(r, q, "wizard")
    return result


def roster(r, q, actor):
    result = regular(r, q)
    who = r["route"]["assignment"]
    require(
        who["identity"] == actor["id"]
        and who["reference"] == actor["source"]
        and who["slots"] == actor["slots"]
        and who["subject"] == q["world"]["subject"]
        and who["transfer"] == (aid.DOOR in actor["active"])
        and who["scout"] == (aid.EYE in actor["active"]),
        "changed carrier selection",
    )
    course.preparations(r, q, who["who"])
    course.inspect_route(r, q, who["who"])
    course.journey(r, q, who["who"])
    if q["policy"]["fire"]["decline"]:
        require(
            not r["witness"]["checks"] and not r["flow"] and r["lost"] == 3,
            "impossible rally",
        )
    else:
        verified, _, _ = course.check_guest(r, q, actor)
        require(result == verified, "changed objectives")
    capacity(r, course.STOCK, actor["slots"])
    return result


def capacity(r, subject, helper):
    resources = {
        "wizard": list(subject),
        "warlock": list(helper),
        "cleric": course.STOCK.copy() if "team" not in r else [],
        "rogue": [],
    }
    for payer, name, rank, t in r["witness"]["spells"]:
        require(
            name in (aid.WATER, aid.DOOR, aid.EYE)
            and type(rank) is int
            and (3 if name == aid.WATER else 4) <= rank <= len(resources[payer])
            and t < NIGHT
            and resources[payer][rank - 1] >= 1,
            "invalid spend or late spell",
        )
        resources[payer][rank - 1] -= 1
    require(resources == r["witness"]["stocks"], "balance drift")


def team(r, q, choices):
    outcome = regular(r, q)
    w = r["witness"]
    t = r["team"]
    player, partner = [q["world"][x] for x in ("subject", "partner")]
    a, b = choices[player], choices[partner]
    require(
        (
            t["subject"],
            t["partner"],
            t["identity"],
            t["reference"],
            t["slots"],
            t["spare"],
        )
        == (player, partner, a["id"], a["source"], a["slots"], b["slots"]),
        "changed actor or support",
    )
    require(
        [x[1] for x in w["crew"]] == ["Guard", "Guide", b["id"], a["id"]]
        and [x[3] for x in w["crew"][:2]] == [85, 64]
        and w["crew"][2][2] == b["source"]
        and w["crew"][3][2] == a["source"],
        "wrong party",
    )
    require(
        not w["checks"] and not any(e["act"] in ("rally", "rain") for e in r["flow"]),
        "borrowed the old party",
    )
    capacity(r, a["slots"], b["slots"])
    require(
        t["original"] in (None, a["active"]) and t["support"] == b["active"],
        "inherited magic",
    )
    initial = set(a["active"])
    if a["id"].split("/")[0] == "Wizard":
        require(w["book"][0] == ["long-rest", None], "unplanned morning swap")
        if len(w["book"]) > 1:
            require(
                w["rest"]
                and w["book"][1] == ["short-rest", ["Invisibility", aid.EYE]]
                and any(p[0] == aid.EYE for p in a["provenance"]),
                "no eye in actual book",
            )
            initial.add(aid.EYE)
    else:
        require(not w["book"], "non-wizard swapped as Wizard")
    require(sorted(initial) == t["ready"], "changed preparation")
    for payer, spell, _, _ in w["spells"]:
        require(
            spell in (initial if payer == "wizard" else b["active"]), "unprepared cast"
        )
    course.inspect_route(r, q, "wizard")
    course.journey(r, q, "wizard")
    passed = set()
    last = -1
    for when, method, die, ok in t["rolls"]:
        require(
            1 <= die <= 20
            and type(ok) is bool
            and when >= last + 6
            and method not in passed
            and method in ("hide", "pick-passage", "unlock"),
            "invalid retry",
        )
        require(
            ok == (die + 7 >= (15 if method == "hide" else 20)), "borrowed skill bonus"
        )
        if method == "unlock":
            require("pick-passage" in passed, "passed closed first door")
        if ok:
            passed.add(method)
        last = when
    if r["port"]["items"][0]["taken"] is not None:
        require({"pick-passage", "unlock"} <= passed, "unearned B6")
    return outcome


def paired(cells, tag):
    def series(which, pressure):
        return [
            scoring.reading(
                "2D",
                10,
                r["seed"],
                tag,
                dict(values, vane=r["port"]["strict"] if pressure else r["vane"]),
            )
            for pair in cells
            for r, values in (pair[which],)
        ]

    def report(pressure):
        baseline, actor = series(1, pressure), series(0, pressure)
        delta = scoring.paired(baseline, actor)
        count = len(cells)
        return dict(
            delta,
            team=[
                str(sum(getattr(r, k) for r in actor) / count) for k in ("low", "high")
            ],
            reference=[
                str(sum(getattr(r, k) for r in baseline) / count)
                for k in ("low", "high")
            ],
        )

    return {
        label: report(flag) for label, flag in (("main", False), ("pressure", True))
    }
