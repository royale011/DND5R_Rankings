"""Reconstruct the initiative clock and condition every decision on its witnessed prefix."""

from . import coord_trials as trial
from . import passage_audit
from . import signs_audit as paid
from . import signs_workshop as shop
from .field_profiles import require

LOCAL = ("wizard", "cleric", "warlock")
SEATS = (*LOCAL, "rogue")


def normalize(b):
    """Verify prepaid magic then adapt the old validator's fixed +6 s reporting origin.
    This is an audit view only. Live slots, turns and expiry are not changed.
    """
    extra = b["q"]["coord"] in ("link", "patient")
    shift = 6 if extra else 0
    require(b["epoch"] == 6 + shift, "wrong preparation clock")
    before = b["before"]
    attachments = [e for e in b["contact"] if e["route"] == "wish"]
    require(
        all(x["route"] in ("wish", "intervention") for x in b["contact"]),
        "unknown link",
    )
    if not extra:
        require(b["linkCost"] is None and not attachments, "unearned link")
        return b
    paid_at = b["prepaid"][-1]
    key = paid_at[0]
    require(
        paid_at == [key, "wizard", 6, 9, trial.CHANNEL]
        and b["linkCost"]
        == {
            "key": key,
            "rank": 5,
            "slot": 9,
            "route": "wish",
            "components": {"materials": [], "somatic": False, "verbal": True},
        }
        and attachments
        == [
            {
                "action": key,
                "actor": "wizard",
                "route": "wish",
                "at": 6,
                "target": "party",
                "until": 3606,
            }
        ]
        and "Wish" in before["prepared"][0]
        and before["team"][0][7][8] == 1
        and b["begin"]["team"][0][7][8] == 0
        and b["at"] + b["epoch"] < 3606
        and all(z[2] > 0 and not z[3] for z in before["team"]),
        "invalid spell duplication",
    )
    # Verify the remainder with the initial spend of the ninth already debited.
    w = before["team"][0]
    before = {**before, "team": [[*w[:7], [*w[7][:8], 0], *w[8:]], *before["team"][1:]]}
    return {
        **b,
        "epoch": 6,
        "before": before,
        "prepaid": b["prepaid"][:-1],
        "effects": [
            {**e, "time": e["time"] - shift} if e["type"] == "shield-response" else e
            for e in b["effects"]
        ],
        "dropped": [[name, t - shift, objects] for name, t, objects in b["dropped"]],
    }


def sending(b):
    requests = [o for o in b["orders"] if o[3] == "ask-scout"]
    receipts = [e for e in b["contact"] if e["route"] == "intervention"]
    answers = [r for r in b["reports"] if r["via"] == "Sending"]
    costs = [row for row in b["paid"] if row[-1] == "Sending"]
    reactions = [row for row in b["reactions"] if row[1] == "Sending"]
    notices = [
        e
        for e in b["effects"]
        if e["type"] == "notice" and e["truth"]["spell"] == "Sending"
    ]
    if not requests:
        require(
            not (receipts or answers or costs or reactions or notices), "phantom call"
        )
        return b
    q = b["q"]
    key = requests[0][2]
    require(
        q["who"] == "Cleric"
        and q["memory"] == "51b"
        and q["coord"] == "signal"
        and "Sending" not in b["begin"]["prepared"][1]
        and requests == [[0, "cleric", key, "ask-scout", "rogue", 3]]
        and costs == [[key, "cleric", 0, 0, "Sending"]]
        and len(answers) == 1
        and answers[0]["remaining"] is False
        and answers[0]["rests"] == 1,
        "bad intervention",
    )
    hold = q.get("openingResponse") == "hold"
    require(
        len(notices) == 1 and len(reactions) == int(not hold),
        "guard missed the first eligible cast",
    )
    prompt = notices[0]
    require(
        prompt["truth"] == {"spell": "Sending", "target": "rogue", "onPillar": False}
        and prompt["id"] == "cleric"
        and prompt["round"] == prompt["at"] == 0
        and prompt["choice"] == ("keep" if hold else "counter")
        and set(prompt["notice"]) == paid.FIELDS
        and prompt["notice"]["disclosure"] == "quiet"
        and prompt["notice"]["stated"] is None
        and not prompt["notice"]["afterStrike"]
        and prompt["notice"]["guarding"]
        and set(prompt["gate"]) == paid.GATE
        and not prompt["gate"]["m"]
        and 0 <= prompt["gate"]["feet"] <= 60
        and all(prompt["gate"][k] is True for k in paid.GATE - {"m", "feet"}),
        "unavailable counter",
    )
    passed = hold or reactions[0][2] == "save-succeeded"
    require(
        reactions
        == (
            []
            if hold
            else [
                [
                    key,
                    "Sending",
                    "save-succeeded" if passed else "countered",
                    "cleric",
                    0,
                ]
            ]
        )
        and answers[0]["done"] is passed
        and receipts
        == (
            [
                {
                    "actor": "cleric",
                    "action": key,
                    "at": 6,
                    "route": "intervention",
                    "target": "rogue",
                    "until": None,
                }
            ]
            if passed
            else []
        ),
        "invalid response",
    )
    opp = [
        r
        for r in b["paid"]
        if r[1] == "Trobriand" and r[2] == 0 and r[-1] == "Counterspell"
    ]
    require(
        len(opp) == int(not hold) and (hold or opp[0][3] == prompt["rank"] >= 3),
        "unpaid counter",
    )
    if hold:
        # The diagnostic never counters in round zero, even if the next
        # caster uses a different spell. Verify the extra declined
        # opportunity against the order before reusing the guard audit.
        other = [
            e
            for e in b["effects"]
            if e["type"] == "notice"
            and e["round"] == 0
            and e["truth"]["spell"] not in ("Sending", "Shield")
        ]
        casts = [o for o in b["orders"] if o[0] == 0 and o[3] == "dispel-pillar"]
        require(
            not any(e[-1] == 0 for e in b["reactions"])
            and len(other) == len(casts) <= 1,
            "unearned held reaction",
        )
        for e, cast in zip(other, casts, strict=True):
            require(
                e["id"] == cast[1] == "warlock"
                and e["truth"]
                == {"spell": "Dispel Magic", "target": cast[4], "onPillar": True}
                and e["gate"] == prompt["gate"]
                and e["choice"] == "keep"
                and e["rank"] == prompt["rank"]
                and e["at"] == 0
                and set(e["notice"]) == paid.FIELDS
                and e["notice"]["guarding"]
                and not e["notice"]["afterStrike"]
                and e["notice"]["disclosure"] == "quiet"
                and e["notice"]["stated"] is None,
                "unpaid held decision",
            )
        notices.extend(other)
    # The native intervention costs the feature even on a counter, not a
    # slot. Its main action remains occupied in the parent action ledger.
    return {
        **b,
        "paid": [r for r in b["paid"] if r not in (*costs, *opp)],
        "orders": [[*o[:-1], 0] if o[2] == key else o for o in b["orders"]],
        "effects": [e for e in b["effects"] if e not in notices],
        "reactions": [r for r in b["reactions"] if r not in reactions],
    }


def step(view):
    require(
        set(view) == {"plan", "round", "brief", "clue", "order", "safety"}
        and type(view["safety"]) is bool,
        "disclosed referee state",
    )
    if not (view["brief"] and view["safety"]) or view["plan"] == "direct":
        return "act"
    if view["plan"] == "pressure":
        return "cover"
    if view["order"] == "passed" or view["clue"] in ("done", "awake", "no-id"):
        return "act"
    if view["clue"] == "again":
        return "cover" if view["plan"] == "patient" else "act"
    return "cover" if view["round"] == 0 else "act"


def evidence(b):
    q = b["q"]
    plan = q["coord"]
    ring = q["initiative"]
    require(
        plan in trial.PLANS
        and tuple(ring) in trial.RINGS.values()
        and q["memory"] in trial.identity.MEMORY,
        "foreign order",
    )
    windows = [e for e in b["effects"] if e["type"] == "initiative-dice"]
    require(1 <= len(windows) <= 60, "missing initiative")
    for i, e in enumerate(windows):
        t, j = divmod(i, 6)
        require(
            e["round"] == t
            and e["at"] == 6 * t
            and e["id"] == ring[j]
            and e["slot"] == passage_audit.slot(q["seed"], t, ring[j]),
            "changed window",
        )

    def when(t, name):
        return t * 6 + ring.index(name)

    stop = next(
        (when(e["at"] // 6, e["actor"]) for e in b["checks"] if e["success"]), 999
    )
    hits = {e["round"]: e for e in b["effects"] if e["type"] == "vessel-test"}
    hp = 99
    known = q["memory"] == "51b"
    seen = set()
    for t, name, room, look, fact in b["sightings"]:
        expected = (
            "destroyed" if not hp else "awake" if stop < when(t, name) else "motionless"
        )
        require(
            0 <= t < 3
            and t not in seen
            and name == "rogue"
            and room == "11c"
            and look == expected,
            "unobserved appearance",
        )
        seen.add(t)
        require(
            fact
            == (
                {
                    "sense": "sight",
                    "subject": "slab-body",
                    "predicate": "recognized",
                    "value": {"person": "Trobriand", "source": "51b"},
                }
                if known and hp
                else None
            ),
            "not identified",
        )
        if t in hits:
            h = hits[t]
            require(
                fact and h["hp"] == hp and h["asleep"] == (look == "motionless"),
                "premature strike",
            )
            hp = h["after"]
    require(seen and set(hits) <= seen, "unattested contact")
    for r in b["reports"]:
        t = r["round"]
        require(
            0 <= t <= 1
            and len(set(r["recipients"])) == len(r["recipients"])
            and set(r["recipients"]) <= set(LOCAL),
            "invalid recipients",
        )
        if r["via"] == "bond":
            require(
                plan in ("link", "patient") and t in seen and r["from"] == "rogue",
                "wrong speaker",
            )
            post = (
                "destroyed"
                if any(k <= t and v["after"] == 0 for k, v in hits.items())
                else "awake"
                if stop < when(t, "rogue")
                else "motionless"
            )
            require(r["post"] == post, "invisible outcome")
            answer = (
                "done"
                if post == "destroyed"
                else "awake"
                if post == "awake"
                else "again"
                if t in hits
                else "ready"
            )
        else:
            require(
                plan == "signal"
                and r["from"] == "cleric"
                and r["via"] == "Sending"
                and t == 0,
                "unauthorized relay",
            )
            struck = ring.index("rogue") < ring.index("cleric") and 0 in hits
            answer = (
                "none"
                if not r["done"]
                else "ready"
                if not struck
                else "again"
                if hits[0]["after"]
                else "done"
            )
            intended = (
                []
                if not r["done"]
                else ["cleric"]
                if q.get("share") == "quiet"
                else list(LOCAL)
            )
            require(r["recipients"] == intended, "wrong recipients of a private reply")
        require(r["answer"] == answer, "advance answer")
    records = [when(r["round"], r["from"]) for r in b["reports"]]
    require(records == sorted(set(records)), "duplicated speech")
    held = {(t, actor) for t, actor, _, kind, *_ in b["orders"] if kind == "life-dodge"}
    visited = set()
    for e in b["windows"]:
        v = e["evidence"]
        name = e["id"]
        t = v["round"]
        k = when(t, name)
        require(
            (t, name) not in visited
            and name in LOCAL
            and 0 <= t < 2
            and k < len(windows)
            and k <= stop,
            "illegal timing",
        )
        visited.add((t, name))
        history = [r for r, j in zip(b["reports"], records, strict=True) if j < k]
        heard = [r["answer"] for r in history if name in r["recipients"]]
        order = (
            "private"
            if plan != "posted"
            else ("passed" if ring.index("rogue") < ring.index(name) else "pending")
        )
        require(
            v["order"] == order
            and v["brief"] is known
            and v["plan"] == plan
            and e["seen"] == len(history)
            and v["clue"] == (heard[-1] if heard else "none")
            and e["next"] == step(v),
            "reading a hidden message",
        )
        if e["next"] == "cover":
            require((t, name) in held, "unpaid hold")
    require((0, "wizard") in visited, "missing first decision")
    if plan in ("link", "patient"):
        require(
            {r["round"] for r in b["reports"] if r["via"] == "bond"}
            == {t for t in seen if t < 2},
            "missing scout signal",
        )
    if (
        plan == "signal"
        and known
        and q["who"] == "Cleric"
        and (0, "cleric") not in visited
    ):
        require(
            any(r["via"] == "Sending" for r in b["reports"]), "missing contact attempt"
        )
    # Check the actual strike in room 11c against the precise stop window.
    for t, h in hits.items():
        one = h["extra"]
        dice = h["faces"]
        high = h["asleep"] or h["prone"]
        good = high and not h["down"]
        bad = h["down"] and not high
        natural = (min if bad else max)(dice)
        require(
            h["adv"] == good
            and h["disadvantage"] == bad
            and len(dice) == 1 + int(good or bad)
            and all(1 <= d <= 20 for d in dice)
            and natural == h["face"]
            and h["total"] == natural + 11
            and h["hit"] == (natural != 1 and natural + 11 >= 12)
            and not h["allies"]
            and (
                6 + int(h["critical"]) <= h["baseDamage"] <= 9 + 4 * int(h["critical"])
                if h["hit"]
                else h["baseDamage"] == 0
            ),
            "wrong body attack",
        )
        require(
            h["id"] == "rogue"
            and h["room"] == "11c"
            and 0 <= t < 3
            and h["after"] == max(0, h["hp"] - h["damage"])
            and h["damage"] == h["baseDamage"] + sum(one)
            and tuple(one) == passage_audit.rolls(q["seed"], t, len(one))
            and len(one)
            == (9 * (1 + int(h["critical"])) if h["adv"] and h["hit"] else 0)
            and h["critical"] == (h["hit"] and (h["asleep"] or h["face"] == 20)),
            "bad damage",
        )
    require(
        b["freedom"]["hp"] == (210 if b["freedom"]["form"] == "shell" else hp),
        "lost vessel damage",
    )


def audit(b, draws, counts):
    evidence(b)
    result, _, _ = paid.record(sending(normalize(b)), "guard", "hit", "column")
    shop.observed(b, result[-1], draws, counts)
    return result[:4]
