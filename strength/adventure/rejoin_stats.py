"""Only compare the same openings. Report observed completions and harms separately."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import roving_alert as roaming
from . import soul_days
from .chain_catalog import require


def point(v):
    q = v["q"]
    return q["level"], q["seed"], q["lane"]


def main(q, earlier):
    # Set the decision by the offered intervention. Never read its result.
    fight = earlier["stop"] == "white gate permission"
    offer = earlier["stop"] == "Kelson"
    return (
        not q["quietClock"]
        and q["passKey"] == offer
        and q["white"] == ("fight" if fight else "recover")
    )


def variant(tag, v, b):
    q = v["q"]
    if tag == "reserve":
        return f"lower{q['boost']}-{q['omit']}"
    if tag == "field":
        return ("field-help-" if q["coach"] else "field-") + f"{q['boost']}-{q['omit']}"
    if tag == "again":
        return "again"
    if tag == "cooperate":
        return "first"
    if tag == "coach":
        return "coach-dispel" if q["castSelf"] else "coach"
    if tag == "boost":
        return f"rank{q['boost']}-{q['omit']}"
    if tag == "breathing":
        return (
            "rest-dispel"
            if q["breathe"] and q["castSelf"]
            else "rest"
            if q["breathe"]
            else "dispel"
        )
    if main(q, b):
        return "continue"
    if q["quietClock"]:
        return "quiet"
    if b["stop"] == "Kelson":
        return "no-relay"
    return q["white"]


def record(v):
    hp = v["final"]
    full = soul_days.mission.full(v)
    casts = [s for s in v["spells"] if s[4] == "slot" and s[3]]
    x = {r["id"]: r for r in hp}
    return {
        "full": int(full),
        "delivery": int(v["passed"]),
        "two": int(len(v["halted"]) == 2),
        "n31": int("g31" in v["halted"]),
        "n33": int("g33" in v["halted"]),
        "allUp": int(all(r["hp"] for r in hp)),
        "noneUp": int(not any(r["hp"] for r in hp)),
        "dead": sum(r["dead"] for r in hp),
        "stable": sum(r["stable"] and not r["hp"] and not r["dead"] for r in hp),
        "dying": sum(not (r["hp"] or r["stable"] or r["dead"]) for r in hp),
        "up": sum(bool(r["hp"]) for r in hp),
        "priestDead": int(x["cleric"]["dead"]),
        "heroDead": int(x["wizard"]["dead"]),
        "last": v["at"],
        "slots": len(casts),
        "priestLow": v["actors"][1][2][1],
        "priestHigh": v["actors"][1][2][3],
        "urgent": sum(r[2] == "cast-healing-word" and r[5] != "kelson" for r in casts),
        "help": sum(s[2] == "coach" for s in v.get("turns", [])),
        "dispel": sum(s[2] == "cast-dispel-magic" for s in casts),
        "third": sum(s[3] == 3 and s[1] == "cleric" for s in casts),
        "attempts": len(v["rolls"]),
        "firstGate": int(v["start"]["cause"] is None),
        "newAlarm": int(v["stop"] == "alert"),
    }


def movement(before, after):
    return {
        "gain": int(after["full"] > before["full"]),
        "loss": int(after["full"] < before["full"]),
        "delta": after["full"] - before["full"],
        "additionalDead": after["dead"] - before["dead"],
        "fewer": int(after["dead"] < before["dead"]),
        "more": int(after["dead"] > before["dead"]),
        "uncertain": int(not (after["full"] and before["full"])),
    }


def label(v):
    return v["stop"] or ("complete" if soul_days.mission.full(v) else "partial")


def summarize(parties):
    out = []
    comparisons = []
    for name, rows in parties.items():
        require(rows.keys() == parties["before"].keys(), "incomplete opportunity")
        ref = (
            "before"
            if name in ("before", "continue")
            else "first"
            if name == "again"
            else "continue"
        )
        stats = defaultdict(Counter)
        for k, z in sorted(rows.items()):
            level, seed, mode = k
            old = parties[ref][k]
            rec = record(z)
            before = record(old)
            require(
                sum(rec[n] for n in ("dead", "stable", "dying", "up")) == 4,
                "missing person",
            )
            step = movement(before, rec)
            comparisons.append(
                dict(
                    mode=mode,
                    level=level,
                    seed=seed,
                    plan=name,
                    ref=ref,
                    was=label(old),
                    now=label(z),
                    **rec,
                    **step,
                )
            )
            for part in ("all", "A" if seed < 310000 else "B", str(level)):
                stats[mode, part].update(dict(n=1, **rec, **step))
        for (mode, part), s in sorted(stats.items()):
            require(
                s["n"] == (128 if part == "all" else 64)
                and s["gain"] - s["loss"] == s["delta"],
                "wrong denominator",
            )
            out.append(dict(mode=mode, part=part, plan=name, ref=ref, **s))
    return comparisons, out


def incidents(row, tag, name, token):
    level, seed, mode = point(row)
    events = row["treatment"]
    wakes = {e["actor"]: e["at"] for e in events if e["kind"] == "stable-recovery"}
    injuries = [e for e in events if e["kind"] == "attended"]
    alarm = ""
    if row["stop"] == "alert":
        e = roaming.Occasion("party", "alert-1", row["at"], "hall", "hall", 0, 1, False)
        alarm = roaming.draw(e, level, seed)["detail"]
    entry = row["branch"][0] if row["branch"] else None
    spells = [
        x for x in row["turns"] if x[2] == "cast-dispel-magic" and x[1] == "wizard"
    ]
    rolls = row["rolls"]
    rest = next((x for x in row["branch"] if x["stage"] == "recovery"), None)
    status = " ".join(f"{e['target']}={e['status']}" for e in injuries)
    return dict(
        mode=mode,
        level=level,
        seed=seed,
        stage=entry["stage"] if entry else "",
        plan=name,
        since=entry["at"] if entry else None,
        care=status,
        wizard=wakes.get("wizard"),
        cleric=wakes.get("cleric"),
        kelson=wakes.get("kelson"),
        gateHelp=" ".join(
            e["gate"] for e in row.get("coaching", []) if e["kind"] == "coach-used"
        ),
        alarm=alarm,
        interrupted=sum(e["kind"] == "reading-broken" for e in row["research"]),
        asked=len(row["communications"]),
        restHP=rest["actors"][0][1] if rest else None,
        hd=rest["hd"][0] if rest else None,
        wizardDispel=" ".join(str(r[5]) for r in spells),
        disruption=" ".join(
            f"{r[2]}({'+'.join(map(str, r[5]))})={r[-1]}" for r in rolls
        ),
        outcome=label(row),
        **record(row),
        tag=tag,
        id=token,
    )


def rituals(rows):
    out = []
    for mode in dict.fromkeys(x["mode"] for x in rows):
        for who in dict.fromkeys(x["removed"] for x in rows):
            chosen = [x for x in rows if x["mode"] == mode and x["removed"] == who]
            require(len(chosen) == 4, "unmatched beneficiary")

            def mean(k, chosen=chosen):
                return sum(F(x[k]) for x in chosen) / 4

            out.append(
                {
                    "mode": mode,
                    "removed": who,
                    "n": 4,
                    "eligible": sum(x["eligible"] for x in chosen),
                    "party": str(mean("party")),
                    "substitute": str(mean("chance")),
                    "delta": str(mean("delta")),
                }
            )
    return out


def lower_cost(v):
    # Only a pre-emptive first-level Word after exhausting second level,
    # while facing an enemy, can be a new fallback. Ignore ordinary revival.
    first = 4
    second = 3
    extra = []
    for tick, i, spell, n, via, target in v["spells"]:
        if i != "cleric" or via != "slot":
            continue
        if n == 1:
            care = next(
                (
                    t
                    for t in v["care"]
                    if t["at"] == tick
                    and t["kind"] == "healing"
                    and t["target"] == target
                ),
                None,
            )
            if (
                spell == "cast-healing-word"
                and target != "kelson"
                and care
                and care["before"]["hp"] > 0
                and tick < v["start"]["at"]
                and second == 0
                and first > 1
            ):
                extra.append((tick, target, care["before"]["hp"], care["after"]["hp"]))
            first -= 1
        elif n == 2:
            second -= 1
    require(
        first == v["actors"][1][2][0] and second == v["actors"][1][2][1],
        "changed low slots",
    )
    return extra


def spend(rows, parties):
    totals = defaultdict(Counter)
    detail = []
    controls = {}
    for v in rows:
        q = v["q"]
        k = point(v)
        name = variant("boost", v, None) if q["boost"] else "continue"
        require((k, name) not in controls, "duplicate person")
        controls[k, name] = v
    for (k, name), v in sorted(controls.items()):
        q = v["q"]
        a = parties[name][k]
        earlier = record(a)
        now = record(v)
        no_buff = record(controls[k, "continue"])
        responders = lower_cost(v)
        # Report paired changes against the same preparation as well as
        # against the matched no-Aid run of the modified healing policy.
        extra = movement(earlier, now)
        step = movement(no_buff, now)
        cell = (q["lane"], q["subset"], name)
        totals[cell].update(
            {
                "n": 1,
                "old": earlier["full"],
                "confirmed": now["full"],
                "dead": now["dead"],
                "priorDead": earlier["dead"],
                "allUp": now["allUp"],
                "versusNoAid": step["delta"],
                "gains": step["gain"],
                "losses": step["loss"],
                "changed": extra["delta"],
                "added": extra["gain"],
                "lost": extra["loss"],
                "asked": int(bool(responders)),
                "count": len(responders),
                "firstLeft": v["actors"][1][2][0],
            }
        )
        detail.append(
            dict(
                level=k[0],
                seed=k[1],
                mode=k[2],
                plan=name,
                subset=q["subset"],
                old=label(a),
                now=label(v),
                extra=json_row(responders),
                remaining=v["actors"][1][2][0],
                **now,
                **extra,
            )
        )
    result = []
    for (mode, subset, name), s in sorted(totals.items()):
        require(
            s["n"] == (32 if subset == "stride" else 4)
            and s["changed"] == s["added"] - s["lost"]
            and s["versusNoAid"] == s["gains"] - s["losses"],
            "mismatched controls",
        )
        result.append(dict(mode=mode, subset=subset, plan=name, **s))
    require(len(result) == 20, "missing reserve rule")
    return detail, result


def json_row(seq):
    return " ".join(f"{at}/{name}/{a}/{b}" for at, name, a, b in seq)
