"""Follow each zero-HP episode to the next actual personal turn. No points here."""

from .chain_catalog import require

PEOPLE = ("wizard", "cleric", "warlock", "rogue")
HITS = {
    "Magic Missile",
    "Ray of Frost",
    "Eldritch Blast",
    "Sacred Flame",
    "Rapier",
    "Shortbow",
    "Dagger",
}
RECORDED = (
    "attack",
    "heal",
    "crystal",
    "aid",
    "rescue",
    "douse",
    "dash",
    "disengage",
    "dodge",
    "other",
)
STEPS = ("before", "natural", "miss", "died", "closed", "redrop", "pause")


def valid(data):
    hp, dead, stable, loss, saved, slots = data
    require(
        hp >= 0
        and slots >= 0
        and dead in (0, 1)
        and stable in (0, 1)
        and not (dead and stable)
        and not hp * (dead + stable)
        and min(loss, saved) >= 0,
        "invalid vital record",
    )


def action(row):
    who = PEOPLE[row["seat"]]
    labels = [claim for name, claim in row["actions"] if name == who]
    spells = [name for actor, name, _ in row["spells"] if actor == who]
    if "Healing Word" in spells or "Cure Wounds" in spells:
        return "heal"
    if any(z in HITS for z in labels + spells):
        return "attack"
    if any(z in ("Medicine", "Help", "Healer's Kit") for z in labels):
        return "aid"
    for claim, category in (
        ("Shatter Fire Crystal", "crystal"),
        ("grapple-rescue", "rescue"),
        ("douse", "douse"),
        ("Dash", "dash"),
        ("Disengage", "disengage"),
        ("Dodge", "dodge"),
    ):
        if claim in labels:
            return category
    return "other" if labels or spells else "none"


def changeset(row):
    seen = {i: (a, b) for i, a, b in row["changes"]}
    require(len(seen) == len(row["changes"]), "duplicate actor")
    # The observer records begin -> end deltas. After a natural 20, losing
    # that one HP to a fall may restore the very same end state.
    if (
        "start" in row
        and row["ready"][0] != row["start"][0]
        and row["seat"] not in seen
    ):
        initial = row["start"]
        require(
            initial[0] == 0
            and row["ready"][0] == 1
            and (
                row["actions"]
                or any(
                    i == row["seat"] and prior == 1 and hp == 0
                    for _, i, prior, _, hp in row["events"]
                )
            ),
            "revival vanished",
        )
        seen[row["seat"]] = (initial, initial)
    return seen


def wakes(x):
    result = set()
    for i, _, start, at in x.get("arrivals", []):
        require(
            at - start in (3600, 7200, 10800, 14400) and (i, at) not in result,
            "unconfirmed awakening",
        )
        result.add((i, at))
    return result


def inspect(area, scheduled):
    turns = area["turns"]
    sheet = {}
    last = (-1, -1)
    at = -1
    used = set()
    for j, t in enumerate(turns):
        seat = t["seat"]
        require(t["at"] >= at and last != (-2, -2), "reordered encounter")
        at = t["at"]
        if t["phase"] == "turn":
            require(
                (t["rd"], t["ord"]) > last and (t["rd"], seat) not in used,
                "second turn",
            )
            last = t["rd"], t["ord"]
            used.add((t["rd"], seat))
        require(("start" in t) == ("ready" in t), "missing death save endpoint")
        diffs = changeset(t)

        if "start" in t:
            require(t["phase"] == "turn" and 0 <= seat < 4, "not a real PC turn")
            pre = t["start"]
            ready = t["ready"]
            valid(pre)
            valid(ready)
            prior = diffs.get(seat, (pre,))[0]
            require(
                sheet.get(seat, prior)[:3] == prior[:3]
                and (
                    prior == pre
                    or (seat, t["at"]) in scheduled
                    and prior[0] == 0
                    and prior[2]
                    and pre[0] == 1
                ),
                "foreign start",
            )
            if not pre[0] and ready[0]:
                require(
                    not pre[1] and not pre[2] and ready[:5] == [1, 0, 0, 0, 0],
                    "false natural 20",
                )
            else:
                require(
                    pre[0] == ready[0] and pre[-1] == ready[-1], "unearned recovery"
                )
            if not ready[0]:
                require(action(t) == "none", "acted while unconscious")
            sheet[seat] = prior
        for i, (a, b) in diffs.items():
            valid(a)
            valid(b)
            require(sheet.get(i, a)[:3] == a[:3], "lost wound or healing")
            if not a[0] and b[0] and seat != i:
                require(
                    not a[1]
                    and (
                        seat == 1
                        and any(
                            s[0] == "cleric"
                            and s[1] in ("Healing Word", "Cure Wounds")
                            and s[2] >= 1
                            for s in t["spells"]
                        )
                        or (i, t["at"]) in scheduled
                        and a[2]
                        and b[0] == 1
                    ),
                    "unpaid ally rescue",
                )
            sheet[i] = b
        for name, spell, level in t["spells"]:
            if spell == "Healing Word":
                require(
                    name == "cleric"
                    and seat == 1
                    and t["ready"][0] > 0
                    and (level == 1 or (area["name"] == "street" and level in (2, 3)))
                    and (
                        level != 1
                        or seat in diffs
                        and diffs[seat][0][-1] == diffs[seat][1][-1] + 1
                    ),
                    "unfunded bonus action",
                )
        for reason, i, old, loss, after in t["events"]:
            # A positive-HP creature spends temporary HP before normal HP.
            require(
                0 <= after <= old and after >= old - loss and loss >= 0,
                "impossible health change",
            )
            if after != max(0, old - loss):
                require(i == 2 and old > 0, "unexplained damage mitigation")
            if old != after:
                require(i in diffs and diffs[i][1][0] == after, "unregistered harm")
        if t["done"]:
            last = (-2, -2)


def episodes(x):
    out = []
    scheduled = wakes(x)
    processed = set()
    # Only Agathys is bound to provide temporary HP on these approaches.
    # Check a ceiling; do not attribute a shielded hit as a zero-HP event.
    costs = iter(x.get("cost", []))
    charge = next(costs, None)
    capacity = 0
    for visit, area in enumerate(x["turnLedger"]):
        inspect(area, scheduled)
        active = {}
        waiting = {}
        turns = area["turns"]
        for j, row in enumerate(turns):
            seat = row["seat"]
            start = row.get("start")
            while charge and charge[0] <= row["at"]:
                if charge[2] == "Armor of Agathys":
                    require(charge[1] == "warlock", "wrong shield")
                    capacity = 5 * charge[3]
                charge = next(costs, None)
            for why, idx, was, amount, left in row["events"]:
                if left != max(0, was - amount):
                    capacity -= amount - was + left
                    require(capacity >= 0, "without temporary HP")
            # A scheduled stable return occurs before this boundary. If it
            # crosses a long pause it cannot be called immediate rescue.
            for idx, (beg, end) in changeset(row).items():
                found = (idx, row["at"])
                if found in scheduled and found not in processed and beg[2]:
                    processed.add(found)
                    if idx in active:
                        a = active.pop(idx)
                        a.update(recovery="woke", recoverStep=j, recoverAt=row["at"])
                        if idx in waiting:
                            waiting.pop(idx)["status"] = "pause"
            if start is not None and seat in waiting:
                r = waiting.pop(seat)
                r.update(
                    nextStep=j,
                    nextAt=row["at"],
                    nextRound=row["rd"],
                    nextOrder=row["ord"],
                    nextHP=start[0],
                )
                if start[0] > 0:
                    require(r["aidAt"] != "" and r["aidStep"] < j, "missing prior heal")
                    r["status"] = "before"
                elif start[1]:
                    r["status"] = "died"
                elif row["ready"][0] > 0:
                    r["status"] = "natural"
                else:
                    r["status"] = "miss"
                r["stableAtTurn"] = int(bool(start[2]))
                r["used"] = action(row)
                r["diesOnTurn"] = int(bool(row["ready"][1] and not start[1]))
                if r["status"] not in ("before", "natural"):
                    require(r["used"] == "none", "late action counted")
            if seat in active and start is not None:
                if start[1]:
                    del active[seat]
                elif row["ready"][0]:
                    r = active.pop(seat)
                    r.update(recovery="natural", recoverAt=row["at"], recoverStep=j)
                elif row["ready"][1]:
                    del active[seat]
            for i, (a, b) in changeset(row).items():
                # A natural 20 can be followed by a fresh injury on the very
                # same turn. That new episode starts AFTER this turn began.
                initial = row["ready"] if i == seat and start is not None else a
                if initial[0] > 0 and b[0] == 0:
                    if i in waiting:
                        waiting.pop(i)["status"] = "redrop"
                    require(i not in active, "conflated two falls")
                    cause = next(
                        (
                            v[0]
                            for v in row["events"]
                            if v[1] == i and v[2] > 0 and v[4] == 0
                        ),
                        "combat",
                    )
                    r = {
                        "visit": visit,
                        "room": area["name"],
                        "step": j,
                        "at": row["at"],
                        "rd": row["rd"],
                        "ord": row["ord"],
                        "patient": i,
                        "who": PEOPLE[i],
                        "cause": cause,
                        "hp": initial[0],
                        "selfTurn": int(i == seat),
                        "status": "closed",
                        "immediate": int(bool(b[1])),
                        "stableAtTurn": 0,
                        "stableStep": "",
                        "nextStep": "",
                        "nextAt": "",
                        "nextRound": "",
                        "nextOrder": "",
                        "nextHP": "",
                        "aidStep": "",
                        "aidAt": "",
                        "aidOrder": "",
                        "aidRound": "",
                        "restored": 0,
                        "diesOnTurn": 0,
                        "recovery": "",
                        "recoverAt": "",
                        "recoverStep": "",
                        "used": "none",
                    }
                    out.append(r)
                    if b[1]:
                        r["status"] = "died"
                    else:
                        active[i] = waiting[i] = r
                if i in active:
                    r = active[i]
                    if b[2] and r["stableStep"] == "":
                        r["stableStep"] = j
                    if b[1]:
                        if i in waiting:
                            waiting.pop(i)["status"] = "died"
                        del active[i]
                    elif b[0]:
                        require(i != seat, "unexplained self-healing")
                        r.update(
                            aidStep=j,
                            aidAt=row["at"],
                            aidOrder=row["ord"],
                            aidRound=row["rd"],
                            restored=b[0],
                            recovery="ally",
                            recoverAt=row["at"],
                            recoverStep=j,
                        )
                        del active[i]
        for i, r in waiting.items():
            require(
                r["status"] == "closed"
                and not any(
                    t["seat"] == i and "start" in t for t in turns[r["step"] + 1 :]
                ),
                "skipped turn",
            )
    require(processed == scheduled, "unmatched natural return")
    for v in out:
        require(v["status"] in STEPS, "unknown opportunity")
        v["late"] = int(
            v["aidStep"] != "" and v["nextStep"] != "" and v["aidStep"] > v["nextStep"]
        )
        v["tie"] = int(v["aidStep"] != "" and v["aidAt"] == v["nextAt"])
        v["delay"] = v["recoverAt"] - v["at"] if v["recoverAt"] != "" else ""
    return out
