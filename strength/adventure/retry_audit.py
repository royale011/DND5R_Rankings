"""Recompute retry evidence and elapsed time independently of the policy."""

from collections import Counter

from . import courier_audit as motion
from . import grid_policy as grid
from . import harbor_matching as guide
from . import placement_audit as inside
from . import placement_follow as shore
from . import recognition_audit as landing
from . import tabletop_archive as shape
from .field_profiles import require
from .grasp_audit import dice
from .validation import digest


def personal(events, who, op, site, name, attempt, clock):
    e = next(events)
    require(
        [e[k] for k in ("who", "action", "place", "target", "sequence", "at", "choice")]
        == [who, op, site, name, attempt, clock, "first" if attempt == 1 else "retry"],
        "wrong chance or feedback",
    )
    return e


def west(seed, first, events, short):
    init = first["initial"]
    spell = init["requested"]
    require(
        init["stealth"] == init["tools"] == 7
        and not first["faults"]
        and first["rankEligible"] is False,
        "ineligible guide",
    )
    veil = first["log"]["veil"]
    if spell:
        (a,) = first["paid"]
        before = a[4][:]
        require(
            a[3]
            and a[0] == veil["at"]
            and a[1] == veil["who"] == init["payer"]
            and a[2] == veil["token"]
            and veil["to"] == "rogue"
            and veil["spell"] == spell
            and veil["until"] == a[0] + 3600
            and before[1] > 0,
            "unpaid spell or wrong recipient",
        )
        before[1] -= 1
        require(a[5] == before == first["after"], "unverified slot balance")
    else:
        require(not veil and not first["paid"], "unexpected bonus")
    logs = first["receipts"]
    used = set()
    counts = []
    for act, label, loc, ability, dc in (
        ("hide", "first-scout", "cove", "Stealth", 15),
        ("unlock", "B6-lock", "B6-door", "Tools", 20),
    ):
        seq = [x for x in logs if x[3] == act]
        counts.append(len(seq))
        if act == "hide":
            require(
                seq
                and seq[0][0] == first["checkIn"]["at"]
                and (not short or len(seq) <= 2),
                "missing opening",
            )
        passed = False
        for n, (at, who, token, op, channel, _, face, _) in enumerate(seq, 1):
            event = personal(events, "rogue", act, loc, label, n, at)
            require(
                not passed
                and channel == "main"
                and who == "rogue"
                and (who, at) not in used
                and event["sequenceTag"] == (n if act == "hide" else n + counts[0])
                and at == seq[0][0] + 6 * (n - 1) < first["night"]
                and face == guide.face(seed, loc, ability, n),
                "stale roll or duplicate action",
            )
            used.add((who, at))
            extra = (
                10
                if act == "hide"
                and spell == "Pass without Trace"
                and veil["at"] <= at < veil["until"]
                else 0
            )
            passed = face + 7 + extra >= dc
        if act == "hide":
            require(
                passed
                or (
                    short
                    and first["stop"] == "hide-window"
                    and len(seq) == 2
                    and logs[-1] == seq[-1]
                ),
                "premature departure",
            )
            hide_dc = seq[-1][6] + 7 + extra if passed else None
        elif first["stop"] == "returned":
            require(passed, "no open lock")
    require(
        first["stop"] in ("returned", "B2", "B6", "hide-window")
        and first["end"] < first["night"],
        "unaccounted first route",
    )
    if first["stop"] == "returned":
        require(
            first["gem"]["at"] == "cove" and first["gem"]["holder"] == "rogue",
            "first gem not present",
        )
    return *counts, hide_dc


def post(k, r, events, short):
    m, _, _, plan, seed, tag = k
    q = r["route"]
    start = 0
    back = 0
    if tag == "foot":
        attempts = [
            (
                x["at"],
                x["id"],
                x["face"],
                x["mod"],
                0,
                x["total"] if x["total"] >= 15 else None,
                132,
            )
            for x in q["hideLog"]
        ]
        who = q["id"]
        require(who == plan and who in ("cleric", "rogue"), "wrong substitute")
        paid = [
            (x[0], x[1])
            for x in r["carrierTest"]["timeline"]
            if x[2:5] == [who, "road-hide", "main"]
        ]
    elif tag == "bard":
        attempts = [
            (at, token, d, mod, 0, dc, 132) for token, at, d, mod, dc in q["hides"]
        ]
        who = "warlock"
        paid = [(x[0], x[1]) for x in q["actions"] if x[2] == "dens-cover"]
    else:
        attempts = [
            (x["at"], x["id"], x["dice"][0], x["mod"], x["extra"], x["dc"], x["i"])
            for x in q["hides"]
        ]
        require(
            all(len(x["dice"]) == 1 for x in q["hides"]), "unresolved poisoned hiding"
        )
        who = "wizard"
        paid = [
            (x[1], x[0]) for x in q["actions"] if x[2:5] == [who, "wing-hide", "main"]
        ]
    require(
        paid == [x[:2] for x in attempts] and len(set(paid)) == len(paid) > 0,
        "unpaid attempts",
    )
    if tag != "foot":
        (order,) = [e for e in q["actions"] if "signal-agree" in e]
        due = order[0 if tag == "bard" else 1] + 300
        require(attempts[0][0] >= due - 300, "unagreed rendezvous")
    earlier = {}
    dc_by_site = {}
    for t, token, face, mod, extra, dc, i in attempts:
        label = "foot" if tag == "foot" else "probe" if i == 132 else "bank"
        if i == 132:
            start += 1
            n = start
            require(not back and (not short or start <= 2), "retried after approach")
            if tag != "foot":
                require(t + 6 <= due, "expired appointment")
        else:
            back += 1
            n = back
            require(
                i == 45 and tag in ("air", "moon", "scout") and dc_by_site[132],
                "false restart",
            )
        e = personal(
            events, who, "hide", "cove" if i == 132 else "dens/45", label, n, t
        )
        expected = 7 if who == "rogue" else 2 if who == "cleric" else 5
        key = (
            "road/hide"
            if tag == "foot"
            else "inbound/cover"
            if i == 132
            else "outbound/cover"
        )
        require(
            (i not in earlier or earlier[i] + 6 == t)
            and not dc_by_site.get(i)
            and face == dice(seed, key, n, 20)
            and mod == expected
            and token == e["token"],
            "unpaid, repeated success or incorrect dice",
        )
        if tag in ("air", "moon", "scout"):
            grant = q["report"]["cover"]
            if i == 132:
                entitled = plan in ("aura", "quiet")
            else:
                entitled = q["focus"] == "Pass without Trace"
            if entitled:
                require(
                    grant and grant["at"] <= t < grant["until"], "expired concealment"
                )
            require(extra == 10 * int(entitled), "incorrect concentration")
        total = face + mod + extra
        require(
            dc == (total if total >= 15 else None)
            and e["signal"] == ("success" if dc else "failure"),
            "misread failure",
        )
        earlier[i] = t
        dc_by_site[i] = dc
    state = q.get("status", q.get("outcome"))
    require(
        bool(dc_by_site[132])
        or (short and start == 2 and state in ("not-hidden", "declined")),
        "unresolved initial hide",
    )
    if back:
        legs = q["legs"][: motion.board.COVE - 45]
        grid.consistent(
            [x[0] for x in legs] == list(range(131, 44, -1)), "no measured approach"
        )
        reserve = 6 * ((sum(x[3] for x in legs) + 59) // 60)
        require(
            earlier[45] + 6 + reserve <= due and dc_by_site[45],
            "departure outside budget",
        )
        for kpost in (0, 1):
            records = [p for p in q["watch"] if p["i"] == 45 and p["k"] == kpost]
            require(
                len(records) == back + 1
                and all(not e.get("hit") and not e.get("melee") for e in records),
                "missed sentry",
            )
            for entry in records:
                origin = (entry["trail"] or {}).get("cells", [entry["from"]])[-1]
                grid.consistent(
                    not motion.board.visible(
                        m, origin, 2, (*motion.board.TRACK[45][:2], 5), 1000
                    ),
                    "false cover",
                )
        if tag != "scout":
            u = q["clockPlan"]
            require(
                u["reserve"] == reserve
                and u["due"] == due
                and u["start"] == earlier[45] - 6 * (back - 1),
                "bad return clock",
            )
    return start, back, dc_by_site[132]


def floor(r):
    f = r["route"]
    seed = r["seed"]
    mod = 7 if f["id"] == "rogue" else 2
    if f["join"]:
        q = f["join"]
        require(
            q["foe"]
            == f["post"]["activation"]["total"]
            == dice(seed, "inbound/foe", 1, 20) + 4
            and q["hero"]
            == dice(seed, "inbound/hero", 1, 20) + mod - (4 if mod == 7 else 0)
            and q["first"] == (q["hero"] > q["foe"]),
            "new initiative",
        )
    counts = Counter()
    paid = None
    for v in f["log"]:
        if v["op"] == "light":
            require(v["time"] == f["light"] and v["i"] == 51, "unproven lamp")
        if v["op"] == "walk" and v["n"] < 51:
            require(
                f["light"] and f["light"] <= v["time"] < f["light"] + 3600,
                "moved in darkness",
            )
        if v["op"] == "acid":
            require(motion.board.water(motion.board.TRACK[v["i"]]), "not over acid")
            k = v["kind"]
            ds = [dice(seed, "road/acid/" + k, counts[k] + n, 10) for n in (1, 2)]
            counts[k] += 2
            require(v["ds"] == ds, "unknown acid roll")
            paid = sum(ds)
        elif paid is not None:
            require(
                v["op"] == "harm" and v["label"] == "acid" and v["value"] == paid,
                "no acid payment",
            )
            paid = None
    require(paid is None, "missing hazard")


def audit(k, j, raw, short=False):
    m, team, seat, _plan, seed, tag = k
    r = shape.flat(tag, raw)
    first = r["first"]
    q = r.get("route")
    require(
        seed == r["seed"] == j[-1]["world"]["seed"]
        and first["initial"]["roster"]
        == [seat, "Guard", "Ref" if team == "mixed" else "Bard", "Guide"]
        and j[-1]["policy"]["patience"] == ("short" if short else "usual"),
        "different crew",
    )
    events = iter(raw["retry"])
    lead, locks, dc = west(seed, first, events, short)
    got = first["stop"] == "returned"
    require(got == bool(q), "free continuation")
    depart = back = installed = arrived = took = hpzero = 0
    dc2 = None
    end = "first-" + first["stop"]
    finish = first["end"]
    if q:
        depart, back, dc2 = post(k, r, events, short)
        end = q.get("outcome", q.get("status"))
        if team == "fixed":
            finish = q["at"]
            if r["visit"]:
                detail = fixed_arrival(k, j, r)
                installed = detail["installed"]
                arrived = 1
                end = detail["stage"]
                finish = detail["finish"]
            elif r.get("rescue"):
                finish = r["rescue"]["at"]
        else:
            c = r["carrierTest"]
            u = c["room"]
            installed = int(c["installed"])
            arrived = int(bool(u["arrived"]))
            took = int(bool(u["carry"]))
            finish = c["at"]
            hpzero = int(not next(x["hp"] for x in r["final"] if x["id"] == u["id"]))
            if tag == "foot":
                require(
                    not any("Dimension Door" in x["prepared"] for x in r["released"]),
                    "unavailable caster",
                )
                ops = motion.custody(r)
                motion.movement(m, r, ops)
                floor(r)
                if any(e["op"] == "plan" for e in u["events"]):
                    d = inside.decision(m, r, False)
                    inside.observation(m, r, False, d, "center")
                    inside.optics.check(m, r)
            elif arrived:
                arm = "in" if tag == "moon" else "center"
                inside.grade(tag, (*k[:-1], arm), j, encounter(r))
                shore.volley(m, j, r)
            else:
                require(not installed and not took, "unearned installation")
    require(next(events, None) is None, "unclaimed attempt")
    return {
        "lead": lead,
        "locks": locks,
        "first": int(got),
        "firstDC": dc or "",
        "depart": depart,
        "secondDC": dc2 or "",
        "returnHides": back,
        "extraSeconds": 6 * (lead - 1 + max(0, depart - 1) + max(0, back - 1)),
        "reached": arrived,
        "picked": took if team == "mixed" else "",
        "downObserved": hpzero if team == "mixed" and got else "",
        "installed": int(installed),
        "end": end,
        "observedAt": finish,
        "rankEligible": False,
    }


def prefix(tag, r):
    row = shape.flat(tag, r)
    first = row["first"]
    trace = r["retry"]
    if (
        len(trace) >= 2
        and trace[1]["target"] == "first-scout"
        and trace[1]["sequence"] == 2
    ) and (len(trace) == 2 or trace[2]["target"] == "first-scout"):
        return digest(
            [first["initial"], first["checkIn"], first["receipts"][:3], trace[:2]]
        )
    before = [x for x in trace if x["target"] in ("first-scout", "B6-lock")]
    q = row["route"]
    key = "hideLog" if tag == "foot" else "hides"
    return digest([first, row["released"], q[key][:2], trace[: len(before) + 2]])


def encounter(r):
    """The room validator ends with the flight. A new form after a death save is a separate cost."""
    q = r["route"]
    timeline = r["carrierTest"]["timeline"]
    actual = [x for x in timeline if x[2:4] == ["wizard", "wing-shift"]]
    spent = [x[0] for x in q["actions"] if x[2:4] == ["wizard", "wing-shift"]]
    before = actual[: len(spent)]
    after = actual[len(spent) :]
    require(
        [x[1] for x in before] == spent
        and all(x[4] == "bonus" for x in actual)
        and q["before"]["wild"] - len(spent) == q["wild"]
        and q["wild"] - len(after) == r["final"][0]["wild"] >= 0,
        "unpaid form",
    )
    if not after:
        return r
    z = r["rescue"]
    require(z and not r["escape"]["hp"] and len(after) == 1, "unverified second shift")
    mark = after[0]
    (save,) = [
        x
        for x in z["aid"]["bark"]
        if x["op"] == "save" and x["id"] == "wizard" and x["hp"] == 1
    ]
    require(
        save["at"] == z["aid"]["raised"] == mark[0] > q["at"]
        and save["face"] == 20
        and mark[7] == []
        and q["wild"] > 0
        and all(x[1] != mark[1] or x == mark for x in timeline),
        "changed recovery",
    )
    # No motion or item event is discarded. Only the separately verified
    # post-flight charge is outside the earlier encounter's ledger.
    return {
        **r,
        "carrierTest": {
            **r["carrierTest"],
            "timeline": [x for x in timeline if x[1] != mark[1]],
        },
        "final": [{**r["final"][0], "wild": q["wild"]}, *r["final"][1:]],
    }


def fixed_arrival(k, j, r):
    """An extra attempt can leave a non-reference Bard short of a second door too."""
    m, _, seat, *_ = k
    v = r["visit"]
    if "first" not in v or seat == "Ref" or v["after"]["briefing"]["facts"]["canPay"]:
        return landing.check((*k[:-1], "hand", "compare"), j[-1], r)
    first = v["first"]
    src = first["prior"]
    require(
        src["seed"] == k[4]
        and j[-1]["policy"]["retrieval"] == "hand"
        and j[-1]["world"]["situation"]["appearance"] == "compare"
        and src["last"]["stage"] == "hand-contact",
        "different shortfall",
    )
    t, _, _, _ = landing.entry(m, seat, src, "compare")
    require(src["last"]["reach"]["alert"]["at"] == t, "lost contact")
    if src["next"].get("renewal"):
        first = {
            **first,
            "prior": {
                **src,
                "log": {**src["log"], "veil": src["next"]["renewal"]["active"]},
            },
        }
    landing.guard.short_of_slot(m, j[-1], {**v, "first": first})
    return {"installed": 0, "stage": "defer", "finish": v["after"]["end"]["at"]}
