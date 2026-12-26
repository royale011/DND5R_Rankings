"""Original party, conditional rescue, cost of a tactic and campaign continuation."""

from collections import Counter, defaultdict

from . import refuge_check as audit
from . import refuge_resources as resources
from .chain_catalog import require
from .validation import digest


def nums(v):
    h = len(v["halted"])
    two = int(h == 2 and v["passed"])
    gone = [g["id"] for g in v["final"] if g["dead"]]
    after = [
        x
        for x in v["spells"]
        if x[0] >= audit.WAKE and x[1] == "cleric" and x[4] == "slot"
    ]
    return {
        "n": 1,
        "full": two,
        "passage": int(v["passed"]),
        "gates": h,
        "credit": 45 * h + 10 * int(v["passed"]),
        "death": len(gone),
        "clericLost": int("cleric" in gone),
        "active": sum(int(x["hp"] > 0) for x in v["final"]),
        "open": int(any(x["kind"] == "fog-open" for x in v["fog"])),
        "lost": int(
            v["stop"]
            in (
                "alarm casualties",
                "await response",
                "healer down",
                "guards unresolved",
            )
        ),
        "guardians": sum(z[2] == "cast-spirit-guardians" for z in after),
        "dispel": sum(z[2] == "cast-dispel-magic" for z in after),
        "treat": sum(z[2] in ("cast-healing-word", "cast-cure-wounds") for z in after),
        "clericSlots": len(after),
        "closed": int(not v["alert"]["physicalExitOpen"]),
    }


def compose(rows):
    counts = Counter()
    for v in rows:
        counts.update(nums(v))
    return dict(counts)


def episode(tag, v):
    q = v["q"]
    return {
        "set": tag,
        "id": digest(q),
        "lane": q["lane"],
        "retry": q["retry"],
        "origin": q.get("refuge", "later"),
        "option": q.get("variant", q.get("aid", q["feature"])),
        "repeat": q.get("repeat", ""),
        "lead": v.get("stored", {}).get("leader"),
        "time": v["at"],
        "stop": v["stop"] or "delivered",
        "gone": " ".join(x["id"] for x in v["final"] if x["dead"]),
        **nums(v),
    }


def tables(runs):
    primary = []
    cases = []
    trials = []
    support = []
    sight = []
    exact = []
    updates = []
    replay = []
    response = []
    family = defaultdict(list)
    revised = runs["slots"] | runs["weighted"]
    groups = {tag: {**xs} for tag, xs in runs.items()}
    for name in ("refuge", "foresight", "resources", "burden"):
        for key, v in runs[name].items():
            if key not in revised:
                continue
            w = revised[key]
            groups[name][key] = w
            updates.append(
                {
                    "source": name,
                    "lane": v["q"]["lane"],
                    "retry": v["q"]["retry"],
                    "rank": next(
                        z[3]
                        for z in w["spells"]
                        if z[2] == "cast-dispel-magic" and z[5] == "g33"
                    ),
                    "before": nums(v)["credit"],
                    "after": nums(w)["credit"],
                    "timeChange": w["at"] - v["at"],
                }
            )
    for hand in groups["handover"].values():
        key = digest({k: z for k, z in hand["q"].items() if k != "lateHandoff"})
        groups["resources"][key] = hand
    idx = {}
    for name in ("refuge", "foresight"):
        for v in groups[name].values():
            q = v["q"]
            arm = q["refuge"] if name == "refuge" else "portent"
            idx[q["lane"], q["retry"], arm] = v
    for lane in ("square", "alternating"):
        for arm in ("court", "lab", "portent"):
            for i in range(1, 65):
                ref = idx[lane, i, "court" if arm != "portent" else "lab"]
                if (lane, i, arm) not in idx:
                    require(
                        arm == "portent" and not ref["contest"],
                        "unverified unused ability",
                    )
                    idx[lane, i, arm] = ref
                v = idx[lane, i, arm]
                u, w = nums(ref), nums(v)
                cases.append(
                    {
                        "lane": lane,
                        "retry": i,
                        "arm": arm,
                        "ref": "court" if arm != "portent" else "lab",
                        "at": v["at"],
                        "reason": v["stop"] or "delivered",
                        "difference": w["credit"] - u["credit"],
                        "deathDifference": w["death"] - u["death"],
                        "direct": int(
                            arm != "portent" or v["q"]["feature"] == "diviner"
                        ),
                        **w,
                    }
                )
                for part in ("all", "first" if i <= 16 else "more"):
                    family[lane, arm, part].append(v)
        for arm in ("base", *resources.OPTIONS):
            subset = [
                (x["q"]["retry"], x)
                for x in groups["resources"].values()
                if x["q"]["lane"] == lane
                and x["q"]["variant"]
                == (resources.OPTIONS[0] if arm == "base" else arm)
            ]
            require(
                len(subset) == len({i for i, _ in subset}) == 11,
                "missing exposure group",
            )
            values = [idx[lane, i, "lab"] if arm == "base" else x for i, x in subset]
            support.append({"lane": lane, "arm": arm, **compose(values)})
    for (lane, arm, part), batch in family.items():
        primary.append({"lane": lane, "arm": arm, "part": part, **compose(batch)})
    for v in groups["inspect"].values():
        q = v["q"]
        e = audit.steps(v, "relief-found")[0]
        path = audit.steps(v, "relief-approach")[0]
        sight.append(
            {
                "lane": q["lane"],
                "retry": q["retry"],
                "delay": q["searchAfter"],
                "feet": path["feet"] + 30,
                "start": path["at"],
                "arrive": e["at"],
                "relative": e["at"] - audit.WAKE,
                "hp": e["hp"],
            }
        )
    for v in groups["relief"].values():
        q = v["q"]
        if not q["censure"]:
            continue
        a = audit.one_pulse(v)
        exact.append(
            {
                "lane": q["lane"],
                "retry": q["retry"],
                "first": str(a),
                "targets": len(audit.steps(v, "relief-turn")[0]["saves"]),
            }
        )
    for v in groups["again"].values():
        q = v["q"]
        for pressure in ("away", "back"):
            w = v
            if v["stop"] == "retreating guards":
                w = groups["retreat"][digest(q | {"reappear": pressure == "back"})]
                if w["stop"] == "new engagement":
                    w = groups["return-aid"].get(digest(w["q"] | {"relay": True}), w)
            before = w
            w = groups["margin"].get(digest(w["q"] | {"internal": True}), w)
            arm = "turn" if q["censure"] else "spell"
            retreat = int(v["stop"] == "retreating guards")
            trials.append(
                {
                    "lane": q["lane"],
                    "retry": q["retry"],
                    "repeat": q["repeat"],
                    "arm": arm,
                    "pressure": pressure,
                    "retreated": retreat,
                    "corrected": int(before is not w),
                    "stop": w["stop"] or "delivered",
                    "time": w["at"],
                    "channel": 3 - w["relief"]["channel"],
                    "rallied": int(bool(audit.steps(w, "relief-assembly"))),
                    **nums(w),
                }
            )
    buckets = defaultdict(list)
    for r in trials:
        buckets[
            r["lane"],
            r["arm"],
            r["pressure"],
            "original" if not r["repeat"] else "extra",
        ].append(r)
    for (mode, ability, pressure, label), block in sorted(buckets.items()):
        require(
            len(block) == (3 if label == "original" else 24), "pooled sibling branches"
        )
        response.append(
            {
                "lane": mode,
                "arm": ability,
                "pressure": pressure,
                "sample": label,
                **{
                    k: sum(r[k] for r in block)
                    for k in (
                        "n",
                        "full",
                        "passage",
                        "gates",
                        "death",
                        "lost",
                        "retreated",
                        "rallied",
                        "channel",
                    )
                },
            }
        )
    for v in groups["continuation"].values():
        q = v["q"]
        old = groups["continuation"][digest(q | {"aid": "original"})]
        delta = audit.contribution(old, v)
        replay.append(
            {
                "lane": q["lane"],
                "retry": q["retry"],
                "fresh": int(q["fresh"]),
                "aid": q["aid"],
                "operator": v["rolls"][-1][1],
                "admitted": int(bool(v["joined"])),
                "time": v["at"],
                "spent": sum(e[5] is not None for e in v["joined"]),
                **delta,
            }
        )
    return {
        "primary": primary,
        "paired": cases,
        "resources": support,
        "windows": sight,
        "first": exact,
        "trials": trials,
        "responses": response,
        "campaign": replay,
        "prices": updates,
        "history": [episode(k, v) for k, group in runs.items() for v in group.values()],
    }
