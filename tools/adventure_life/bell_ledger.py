"""Reconcile personal resources and the observations available to the next actor."""

from collections import Counter

from strength.adventure.chain_catalog import require


def reconcile(row):
    seq = row["seen"]
    final = row["final"]
    mid = row["window"]
    # The only long rest is before this episode. Check each transition,
    # including resource changes inside the compressed balcony encounter.
    stocks = {name: member["maxSlots"][:] for name, member in final.items()}
    channel = 4 if final["Bard"]["level"] == 20 and row["id"] != "Ref" else 0
    pool = 100
    med = Counter()

    def slot(name, rank, was=None):
        require(
            1 <= rank <= len(stocks[name]) and stocks[name][rank - 1] > 0,
            "missing spell slot",
        )
        if was is not None:
            require(stocks[name][rank - 1] == was, "wrong balance at payment")
        stocks[name][rank - 1] -= 1

    passed = False
    required = bool(mid and "grid" in mid)
    known = set()
    last_review = {}
    failed_at = {}
    posted = []
    saved = None
    last = -1
    for step, e in enumerate(seq):
        kind = e["kind"]
        t = e["at"]
        require(t >= last, "trace out of order")
        last = t
        k = e.get("id")
        if kind == "personal-short-rest":
            require(e["was"][2] == stocks[k], "loan at rest")
            stocks[k] = e["after"][2][:]
            if k == "Bard" and channel:
                channel = min(4, channel + 1)
        elif kind == "balcony-conclusion":
            require(
                mid is not None and not passed and mid["end"] == t, "unbound balcony"
            )
            passed = True
            require({e[0]: e[5] for e in mid["first"]} == stocks, "bad arrival")
            stocks = {e[0]: e[5][:] for e in mid["last"]}
            require(
                mid["first"][1][6] == channel and mid["first"][2][7] == pool,
                "resource reset on approach",
            )
            for move in mid["turns"]:
                if move[2] == "lay":
                    require(move[4] == pool and move[1] == "Paladin", "lost pool")
                    pool = move[5]
                if move[2] == "channel":
                    require(
                        move[1] == "Bard" and channel > 0 and 0 < move[4] <= 100,
                        "unowned channel",
                    )
                    channel -= 1
                    require(move[3] == channel, "missing channel use")
            require(
                mid["last"][1][6] == channel and mid["last"][2][7] == pool,
                "balance on leaving balcony",
            )
        elif kind == "expended" and e["claim"] == "eligible-slot":
            slot(k, e["cost"]["rank"], e["before"])
        elif kind == "foresight-paid":
            require(e["target"] == "Paladin" and e["until"] == t + 28800, "forecast")
            slot(e["caster"], 9)
        elif kind == "observed-no-recovery":
            posted.append((k, e["kindOfAid"], t))
        elif kind == "review-at-turn":
            require(
                k in known
                and e["hp"] == 0
                and e["round"] > last_review.get(k, -1)
                and step > failed_at[k],
                "no new turn",
            )
            require(
                any(
                    rec["id"] == k
                    and rec["at"] == t
                    and rec["hp"] == 0
                    and not rec["dead"]
                    and (
                        rec["kind"] == "death-save"
                        or (rec["turn"] == k and rec["round"] == e["round"])
                    )
                    for rec in seq[failed_at[k] + 1 : step]
                    if rec["kind"] in ("death-save", "injury")
                ),
                "unwitnessed recovery window",
            )
            known.remove(k)
            last_review[k] = e["round"]
            med["patientWindows"] += 1
        elif kind == "wound-cleared":
            require(k in known, "unseen wound")
            if e["why"] == "patient-report":
                require(
                    saved
                    and saved["at"] == t
                    and saved["id"] == k
                    and saved["result"] >= saved["dc"]
                    and e["hp"] > 0,
                    "no conscious report",
                )
            elif e["why"] == "self-recovery":
                require(
                    any(
                        x["kind"] == "death-save"
                        and x["id"] == k
                        and x["at"] == t
                        and x["hp"] > 0
                        for x in seq
                    ),
                    "no awakening",
                )
            else:
                require(
                    e["why"] == "healing"
                    and any(
                        x["kind"] == "field-care"
                        and x["at"] == t
                        and any(u == k and b < h for u, b, _, h, *_ in x["credits"])
                        for x in seq
                    ),
                    "no actual recovery",
                )
            known.discard(k)
            med["cleared"] += 1
        elif kind == "afterthought-ongoing":
            saved = e
        elif kind in ("field-care", "denied-care", "companion-touch"):
            if kind == "companion-touch":
                require(
                    pool == e["old"] and k == "Paladin", "handoff changed Lay on Hands"
                )
                pool = e["pool"]
                targets = [e["k"]]
                lines = [
                    (
                        e["k"],
                        e["hp"],
                        e["amount"],
                        e["left"],
                        "Lay on Hands",
                        e["barred"],
                    )
                ]
            else:
                action = e["care"]
                targets = action["targets"]
                require(
                    targets and len(targets) == len(set(targets)), "missing patient"
                )
                if action["route"] == "slot":
                    slot(k, action["rank"])
                elif action["route"] == "channel":
                    require(
                        k == "Bard"
                        and row["id"] != "Ref"
                        and channel > 0
                        and e["previous"] == channel,
                        "missing charge",
                    )
                    channel -= 1
                    if action["name"] == "Preserve Life":
                        med["preserveActions"] += 1
                        require(sum(z[2] for z in e["credits"]) <= 100, "pool exceeded")
                lines = e.get("credits", [])
                if kind == "field-care":
                    require(channel == e["left"], "lost channel")
                    require(
                        all(
                            z[0] in targets
                            or z[0] == "Bard"
                            and z[4] == "Blessed Healer"
                            for z in lines
                        ),
                        "wrong patient",
                    )
            if required:
                require(
                    not known.intersection(targets),
                    "knowingly used a blocked treatment",
                )
            for who, before, given, after, reason, blocked in lines:
                limit = final[who]["maxHp"]
                if reason == "Blessed Healer":
                    med["selfPassive"] += 1
                else:
                    med["directPaidPatient"] += 1
                med["noHP"] += int(after == before and before < limit)
                med["hpRecovered"] += after - before
                med["attemptHP"] += given
                if reason == "Preserve Life":
                    med["preserveGain"] += after - before
                    med["preserveChosen"] += given
                    med["preserveRecoveries"] += int(before == 0 < after)
                if given > 0 and before < limit and before == after:
                    require(blocked, "missing healing")
                    if who in known:
                        med[
                            "knownPassive"
                            if reason == "Blessed Healer"
                            else "knownRepeat"
                        ] += 1
                    elif required:
                        require((who, reason, t) in posted, "missing feedback")
                    known.add(who)
                    failed_at[who] = step
                if after > before:
                    known.discard(who)
            posted.clear()
    require(passed == bool(mid) and not posted, "orphaned episode")
    for id, state in final.items():
        require(
            stocks[id] == state["slots"], ("unbalanced", id, stocks[id], state["slots"])
        )
    require(
        final["Bard"]["resources"].get("channel", 0) == channel
        and (row["id"] == "Ref" or "channel" in final["Bard"]["resources"])
        and final["Paladin"]["resources"]["lay"] == pool,
        "bad resource carry",
    )
    return med
