"""Check the forecast against an independent decision made from the same evidence."""

from collections import Counter, defaultdict

from . import lifeline_counts as results
from . import lifeline_trials as studies
from . import timely_review as cohorts
from .chain_catalog import require
from .validation import digest

AB = ("unanswered", "waitAlone")
CD = ("respond", "wait")


def pairs(first, second, immediate, missed, hero, seed, mode, name, sample, summary, tables):
    require(studies.play.shared(first, second), "mismatched treatment")
    if not missed["deferred"]:
        require(immediate == missed, "decision changed before opportunity")
        return
    turn, who, hp, pool, _move, _phase, leg, escort, view, _aid, _gather, _, carrier = first["first"]
    visible, active, down, _hurt, _contact, _medical, now, allHere, soon, offers = view
    require(
        visible == 4 and active >= 1 and now and not allHere and not soon and who == offers[0][0],
        "not a last opportunity",
    )
    cause = first["choice"]
    later = second["later"]
    pm = missed["trip"]
    require(
        later != "recovered" or pm and missed["safe"] | missed["alreadyDead"] == 15,
        "unproven alternative",
    )
    after = second.get("retryAt", [-1, -1])
    if after[0] != -1:
        require(
            turn <= after[0] <= turn + 1 and (who != after[1] or after[0] == turn + 1), "late alternative"
        )
    in_time = later in ("person", "recovered") and bool(pm)
    eventual = bool(pm and not in_time)
    require(
        not in_time or (missed["actor"] == after[1] + 1 and missed["round"] == after[0]), "different traveler"
    )
    record = {
        "sample": sample,
        "mode": mode,
        "seed": seed,
        "identity": name,
        "hero": hero,
        "who": who,
        "round": turn,
        "active": active,
        "down": down,
        "hp": hp[who],
        "sources": len(offers),
        "reason": cause,
        "observedLoss": sum(r[2] for r in offers[0][4]),
        "control": int(any(r[3] for r in offers[0][4])),
        "plannedPayment": offers[0][1],
        "slot7": pool[6],
        "reader": carrier,
        "approach": leg[1],
        "near": len(escort),
        "outcome": later,
        "next": after[1],
        "nextRound": after[0],
        "downAtTurn": int(bool(second.get("readerDown"))),
        "immediate": immediate["trip"],
        "later": pm,
        "actualCaster": missed["actor"] - 1,
        "actualRound": missed["round"],
        "inTime": int(in_time),
        "regained": int(eventual),
        "nowSafe": immediate["safe"],
        "waitSafe": missed["safe"],
        "nowDead": immediate["dead"],
        "waitDead": missed["dead"],
        "nowGuards": immediate["patrol"],
        "waitGuards": missed["patrol"],
        "nowJoined": immediate["joined"],
        "waitJoined": missed["joined"],
        "nowSlots": immediate["slots"],
        "waitSlots": missed["slots"],
        "prefix": digest(first["first"]),
    }
    tables["windows"].append(record)
    role = "Ref" if name == "Ref" else "mercy" if "/" in name else "base"
    for group in ("all", cause, "multiple" if active >= 2 else "alone"):
        x = summary[sample, mode, role, group]
        for outcome in studies.play.CHECKS:
            x[outcome] += int(outcome == later)
        h = immediate["safe"].bit_count()
        v = missed["safe"].bit_count()
        a = immediate["patrol"].bit_count()
        b = missed["patrol"].bit_count()
        x.update(
            n=1,
            paid=immediate["trip"],
            intercepted=immediate["blocked"],
            again=pm,
            timely=int(in_time),
            nextHandoff=int(in_time and who != after[1]),
            nextIntactHandoff=int(later == "recovered" and who != after[1]),
            regained=int(eventual),
            laterAfterNoOperator=int(pm and later == "operator"),
            neverAfterNoOperator=int(not pm and later == "operator"),
            clearWithoutNeed=int(later == "cleared" and not pm),
            handoff=int(pm and who != missed["actor"] - 1),
            same=int(pm and who == missed["actor"] - 1),
            leaveTeam=h,
            waitTeam=v,
            leaveLost=immediate["dead"].bit_count(),
            waitLost=missed["dead"].bit_count(),
            leaveGuard=a,
            waitGuard=b,
            leaveJoined=immediate["joined"],
            waitJoined=missed["joined"],
            moreHere=int(h > v),
            moreLater=int(h < v),
            moreGuardHere=int(a > b),
            moreGuardLater=int(a < b),
            conflict=int((h - v) * (a - b) < 0),
            noFall=int(not down),
            blockedReader=record["downAtTurn"],
            rescuedTogether=int(pm and missed["present"] == 7),
            aliveNowOnly=int(h == 4 and v < 4),
            aliveLaterOnly=int(v == 4 and h < 4),
            observedControl=record["control"],
        )


def holds(name, m, s, who, role, records, notes, tables, summary):
    for plan in ("ready", "prepay"):
        row = records[plan]
        if not row["start"]:
            continue
        r = notes[plan]
        step = r["prepare"]
        enemy_first = sum(1 for v in step[10] if not v[2])
        reason = next(k for k in ("expired", "broken", "reactionLost", "ended", "released") if row[k])
        paid = r["payments"]
        stamp = paid[0]
        require(
            stamp[4] and stamp[0] == step[1] and not (row["released"] and len(paid) != 1), "wrong preparation"
        )
        comparison = records["respond"]
        tables["spells"].append(
            {
                "sample": name,
                "mode": m,
                "seed": s,
                "identity": who,
                "hero": role,
                "plan": plan,
                "actor": step[1],
                "round": step[0],
                "active": step[8][1],
                "price": stamp[1],
                "approach": len(step[10]),
                "uncertain": enemy_first,
                "result": reason,
                "replacement": paid[1][0] if len(paid) == 2 else None,
                "secondPayment": paid[1][1] if len(paid) == 2 else "",
                "laterScroll": row["laterScroll"],
                "laterSlot": row["laterSlot"],
                "crew": row["safe"],
                "guards": row["patrol"],
                "joined": row["joined"],
                "priorSafe": comparison["safe"],
                "priorGuards": comparison["patrol"],
                "priorJoined": comparison["joined"],
            }
        )
        if who == "Ref" or "/" in who:
            continue
        d = summary[name, m, plan]
        d.update(
            n=1,
            unknown=int(enemy_first > 0),
            scroll=int(stamp[1] == "scroll"),
            slot=int(stamp[1] == "spell"),
            again=int(len(paid) == 2),
            twoCasters=int(len(paid) == 2 and stamp[0] != paid[1][0]),
            safe=row["safe"].bit_count(),
            priorSafe=comparison["safe"].bit_count(),
            militia=row["patrol"].bit_count(),
            priorMilitia=comparison["patrol"].bit_count(),
            joined=row["joined"],
            priorJoined=comparison["joined"],
            other=int(row["trip"] and not row["released"]),
        )
        for j in ("expired", "broken", "reactionLost", "ended", "released"):
            d[j] += row[j]


def report(data, tables):
    sample = studies.trial
    cohorts_seen = set()
    coverage = results.Measures()
    accum = {k: defaultdict(Counter) for k in ("old", "new")}
    decision = defaultdict(Counter)
    ready = defaultdict(Counter)
    cases = sorted(sample.cases("old") + sample.cases("new"))
    for (seed, seats, trio), (s, hero, observations) in zip(cases, data, strict=True):
        label = "old" if seed // 10000 in sample.prior.FRESH else "new"
        require(seed == s and hero == seats.index(0) and len(observations) == 30, "changed seating")
        cohorts.opening(tables, label, s, seats, trio)
        for name, m, rows, notes in observations:
            require(name in sample.study.CANDIDATES and (s, name, m) not in cohorts_seen, "unmatched spot")
            cohorts_seen.add((s, name, m))
            z = {}
            for plan, outcome in zip(studies.DATA, rows, strict=True):
                record = z[plan] = Counter(dict(zip(studies.FIELDS, outcome, strict=True)))
                coverage.verify((s, name, plan), m, plan, record, notes.get(plan, {}))
            results.record(accum[label], cohorts.entrant(name), m, seed // 10000, hero, z)
            for original, probe in (AB, CD):
                pairs(
                    notes.get(original, {}),
                    notes.get(probe, {}),
                    z[original],
                    z[probe],
                    hero,
                    seed,
                    m,
                    name,
                    label + "/" + original,
                    decision,
                    tables,
                )
            holds(label, m, s, name, hero, z, notes, tables, ready)
    require(len(data) == 1144 and len(cohorts_seen) == 34320, "coverage drift")
    for tag, batches in (("old", sample.prior.FRESH), ("new", sample.FRESH)):
        results.emit(tables, tag, accum[tag], results.ARM_PAIRS, batches)
    for (sample, m, group, condition), d in sorted(decision.items()):
        require(
            sum(d[k] for k in studies.play.CHECKS) == d["n"] and d["same"] + d["handoff"] == d["again"],
            "missing alternative",
        )
        tables["delay"].append({"sample": sample, "mode": m, "group": group, "condition": condition, **d})
    for (sample, m, plan), d in sorted(ready.items()):
        tables["casting"].append({"sample": sample, "mode": m, "plan": plan, **d})
    return {"grid": coverage.ruling(), "results": digest(data), "checked": len(cohorts_seen)}
