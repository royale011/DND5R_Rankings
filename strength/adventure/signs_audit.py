"""Independently check perceptible opportunities, blinded choices and local consequences."""

from collections import Counter
from fractions import Fraction as F

from . import burden_audit as parent
from . import life_review, life_trial
from . import survival_score as life
from .field_profiles import require

SPELLS = {
    "dispel-pillar": "Dispel Magic",
    "dispel-shell": "Dispel Magic",
    "help-main": "Heal",
    "help-mass": "Mass Heal",
    "help-bonus": "Healing Word",
}
OPTIONS = {"column": "dispel-pillar", "shell": "dispel-shell", "patient": "help-main"}
VIEWS = {"guard", "triage", "first"}
GATE = {
    "able",
    "casting",
    "feet",
    "hand",
    "m",
    "path",
    "reaction",
    "s",
    "seen",
    "slot",
    "v",
}
FIELDS = {
    "guarding",
    "afterStrike",
    "witnessedCasualty",
    "anotherThreat",
    "disclosure",
    "stated",
}


def inspect_notice(event, style):
    gate, view, truth = event["gate"], event["notice"], event["truth"]
    require(
        set(view) == FIELDS
        and set(gate) == GATE
        and set(truth) == {"spell", "target", "onPillar"},
        "extra observer input",
    )
    require(
        all(type(gate[k]) is bool for k in GATE - {"feet"})
        and all(type(view[k]) is bool for k in FIELDS - {"disclosure", "stated"}),
        "non-boolean evidence",
    )
    spell = truth["spell"]
    require(
        spell in {*SPELLS.values(), "Shield"}
        and truth["onPillar"] is truth["target"].startswith("pillar-")
        and view["afterStrike"] == (spell == "Shield"),
        "wrong event",
    )
    require(
        0 <= gate["feet"] <= 60
        and all(gate[k] for k in GATE - {"v", "s", "m", "feet"})
        and gate["v"]
        and not gate["m"]
        and gate["s"] == (spell != "Healing Word")
        and 3 <= event["rank"] <= 9,
        "invalid trigger or printed components",
    )
    if style in VIEWS:
        require(
            view["disclosure"] == "quiet" and view["stated"] is None,
            "revealed hidden declaration",
        )
    elif style == "target":
        require(
            view["disclosure"] == "target" and view["stated"] is truth["onPillar"],
            "unearned direction",
        )
    else:
        require(
            style == "name"
            and view["disclosure"] == "name"
            and view["stated"] == spell,
            "wrong name",
        )
    answer = "counter"
    if view["guarding"] and style != "first":
        keep = (
            view["afterStrike"]
            or (
                style == "triage"
                and view["witnessedCasualty"]
                and view["anotherThreat"]
            )
            or (style == "target" and not view["stated"])
            or (style == "name" and view["stated"] != "Dispel Magic")
        )
        if keep:
            answer = "keep"
    require(event["choice"] == answer, "wrong response")


def record(b, style, info, route):
    require(b["rankEligible"] is False and b["q"]["layout"] == "near", "wrong 4D lane")
    notices = {}
    replies = Counter()
    for e in b["effects"]:
        if e["type"] != "notice":
            continue
        inspect_notice(e, style)
        fact = e["truth"]
        key = e["round"], e["id"], fact["spell"], fact["target"]
        require(key not in notices, "duplicate reaction check")
        notices[key] = e
        replies[e["choice"]] += 1
    ordered = {
        uid: (t, id0, act, target, rank)
        for t, id0, uid, act, target, rank in b["orders"]
    }
    spent = {line[0]: line[1:] for line in b["paid"]}
    intercepted = {line[0]: line[1:] for line in b["reactions"]}
    require(
        len(ordered) == len(b["orders"])
        and len(spent) == len(b["paid"])
        and len(intercepted) == len(b["reactions"]),
        "duplicate transactions",
    )
    charges = Counter()
    for e in b["effects"]:
        if e["type"] == "shield-response":
            key = e["round"], e["id"], "Shield", e["id"]
            description = notices.pop(key, None)
            require(
                (e["counter"] is not None)
                == bool(description and description["choice"] == "counter"),
                "incorrect post-hit reservation",
            )
            if description:
                require(e["witnessed"], "missed visibility")
    trace = b["probed"]
    fork = None
    if trace:
        require(
            trace["noticed"]
            and 0 <= trace["turn"] < 3
            and len(trace["history"]) == 64
            and 0 <= trace["prior"] < len(ordered),
            "unsupported fork",
        )
        fork = b["orders"][trace["prior"]][2]
        turn, id0, act, target, rank = ordered[fork]
        require(
            (turn, id0, act, rank)
            == (
                trace["turn"],
                "cleric",
                OPTIONS[route],
                6 if route == "patient" else 3,
            ),
            "different first choice",
        )
    else:
        require(route == "column", "substituted treatment without an opening")
    summary = {}
    for uid, (t, id0, act, target, rank) in ordered.items():
        if not rank:
            continue
        spell = SPELLS[act]
        e = notices.pop((t, id0, spell, target), None)
        require(
            (uid in intercepted) == bool(e and e["choice"] == "counter"),
            "wrong opportunity",
        )
        result = intercepted.get(uid)
        if result:
            require(
                result[0] == spell
                and result[1] in ("save-succeeded", "countered")
                and result[2:] == [id0, 6 * t],
                "wrong interruption",
            )
            charges[t, e["rank"]] += 1
        blocked = bool(result and result[1] == "countered")
        require(
            (uid not in spent)
            if blocked
            else spent.get(uid) == [id0, 6 * t, rank, spell],
            "wrong spell cost",
        )
        if uid == fork:
            if e:
                require(
                    e["notice"]["guarding"]
                    and e["notice"]["witnessedCasualty"]
                    and e["notice"]["anotherThreat"],
                    "not the same exposed choice",
                )
            summary = {
                "observed": e["notice"] if e else None,
                "answer": e["choice"] if e else "unavailable",
                "stopped": blocked,
                "paid": 0 if blocked else rank,
                "target": target,
            }
            if route == "patient":
                heals = [
                    a
                    for a in b["effects"]
                    if a["type"] == "aid-heal" and a["action"] == uid
                ]
                require(
                    target == "wizard" and len(heals) == int(not blocked),
                    "bad early healing",
                )
                if heals:
                    item = heals[0]
                    v, prior, gain, after, maximum, room = item["portions"][0]
                    require(
                        v == target
                        and room == "13"
                        and maximum == 138
                        and 0 < prior <= maximum / 2
                        and gain == min(maximum - prior, 70) == item["restored"]
                        and after == prior + gain
                        and item["rank"] == 6,
                        "unobservable healing need or excessive recovery",
                    )
            if route == "shell":
                require(
                    target == "shell"
                    and sum(
                        a["type"] == "tested-shell" and a["action"] == uid
                        for a in b["effects"]
                    )
                    == int(not blocked)
                    and not any(a["actionId"] == uid for a in b["checks"]),
                    "improper column credit",
                )
    require(
        not notices
        and charges
        == Counter(
            (t // 6, rank)
            for uid, id0, t, rank, spell in b["paid"]
            if spell == "Counterspell" and id0 == "Trobriand"
        ),
        "unmatched adjudication",
    )
    # The original fee validator predates the shell action. Verify that
    # cast separately and pass its exact cost to the existing slot ledger.
    if route != "shell":
        return parent.room_result(b, "travel", "normal", info), summary, replies
    require(
        fork and sum(o[2] == "dispel-shell" for o in ordered.values()) == 1,
        "shell branch",
    )
    rest = dict(
        b,
        orders=[z for z in b["orders"] if z[2] != fork],
        paid=[z for z in b["paid"] if z[0] != fork],
        reactions=[z for z in b["reactions"] if z[0] != fork],
    )
    kit = parent.stock.party("Cleric", "travel")
    fees, wards, costs = parent.reactions(b, info)
    require(
        "Dispel Magic" in b["begin"]["prepared"][1]
        and not any(
            o[0] == trace["turn"] and o[1] == "cleric" and o[4] and uid != fork
            for uid, o in ordered.items()
        ),
        "unearned or repeated payment",
    )
    if summary["paid"]:
        fees["cleric", 3] += 1
    drops = parent.equipment(rest, kit, fees)
    costs.update(parent.movement(b, kit, False, drops, wards))
    # Keep the original main action in the action budget, but do not treat
    # a failed spell aimed at the shell as an interrupted column check.
    rolls = life_review.check_work(dict(b, reactions=rest["reactions"]))
    safe = [b["loc"][x] == parent.SAFE for x in parent.NAMES]
    code = "".join(
        life.end_state(t[2], t[3], t[4], safe=s, pending=not s)
        for t, s in zip(b["end"], safe, strict=True)
    )
    states = life.facts(
        parent.NAMES,
        code,
        [
            True if ok and state in "AH" else False if state == "D" else None
            for ok, state in zip(safe, code, strict=True)
        ],
        "cleric",
    )
    flags = b["goal"]["disabled"], b["withdrawal"]["all"], not b["goal"]["mageFree"]
    task = sum(
        (
            life_review.PARTS[n] * v
            for n, v in zip(("workshop", "retreat", "mage"), flags, strict=True)
        ),
        F(),
    )
    return (
        (code, flags, life_trial.outcome("4D", (task, task), states), costs, rolls),
        summary,
        replies,
    )
