"""Paired, per-opening results. Never pool policies or give a party its alternative's HP."""

from collections import Counter
from fractions import Fraction

from . import shelter_score as score
from .decision_trials import table
from .field_profiles import require
from .outpost_entry import STARTS
from .outpost_score import bounds
from .outpost_trials import N


def row(b, other=None):
    masks, late, alt = score.report(b, other)
    p = b["prefix"]
    screen = p.get("response", {})
    raw = screen.get("volley") or b.get("volley")
    heal = {e[1] for e in screen.get("actions", ())}
    out = Counter(
        late=bool(late),
        alt=bool(alt),
        northProof=alt == "north",
        southProof=alt == "south",
        salvo=bool(raw),
        wall="seal-skulls" in heal,
        wallLost="loss" in screen,
        heal="mend-party" in heal,
        wish="mend-ally" in heal,
        full="goal" in b,
        planSafe=masks["main"][1] == "Y",
        planOpen=masks["main"][1] == "?",
        strictSafe=masks["strict"][1] == "Y",
        safe=masks["observed"][1] == "Y",
        stress=masks["rally"][1] == "Y",
        stopped=masks["main"][0] == "Y",
        denied=masks["main"][2] == "Y",
        admission=p["at"],
    )
    if raw:
        out["fell"] = sum(not a[2] for a in raw["after"])
        out["allStanding"] = int(all(a[2] for a in raw["after"]))
        out["skullCounters"] = sum(bool(a["reply"]) for a in raw["log"])
    if "goal" not in b:
        out["noCaster"] = int(p["reason"] == "no-screen-caster")
        out["fatalAtGate"] = int(p["reason"] == "fallen")
        out["heldBeforeLoss"] = int(masks["main"][0] == "Y")
        return masks, late, alt, out
    end = b["end"]
    out.update(
        ownDead=int(end[1][3]),
        peersDead=sum(int(v[3]) for j, v in enumerate(end) if j != 1),
        deathCases=int(any(v[3] for v in end)),
        aliveDown=sum(not v[2] and not v[3] for v in end),
        unjoined=int(b["post"]["meeting"] is None),
        observedLimit=int(b["stop"] == "observation-limit"),
        behind=int("border" in b["post"]),
        ninthLeft=end[0][7][8],
        eighthLeft=end[0][7][7],
        warlockLeft=end[2][7][4],
    )
    for k, i, t, r, name in b["paid"]:
        if i == "Trobriand":
            continue
        if name == "Etherealness":
            out["ethereal" + str(r)] += 1
        if name == "Teleport":
            out["teleport"] += 1
        if name == "Dimension Door":
            out["door"] += 1
        if name == "Dispel Magic":
            out["dispel"] += 1
    for e in b["effects"]:
        if e["type"] == "north":
            out["chased"] = 1
        if e["type"] == "smash":
            out["actionSurge"] += e["burst"]
            out["strikes"] += len(e["hits"])
            out["under"] += sum(h["hit"] and h["damage"] < 10 for h in e["hits"])
            out["critical"] += sum(h["crit"] for h in e["hits"])
            out["loss"] += sum(h["prior"] - h["after"] for h in e["hits"])
            if not e["hits"][-1]["after"]:
                out["broken"] = 1
    if not out["broken"] and out["stopped"]:
        out["suppressed"] = 1
    return masks, late, alt, out


def avg(rows, key):
    return tuple(
        Fraction(sum(v), 2 * len(rows))
        for v in zip(*(bounds(r[0][key]) for r in rows), strict=True)
    )


def num(v):
    return f"{float(v):.6f}"


def control(series, plan, route, opt, mode, seed):
    # The ordinary replacement has no fighting style. Match the same
    # weapon budget, assignment, opening and round schedule.
    if series == "style":
        series = "shop" if route == "finesse" else "strike"
        route = "linked"
    return series, "Ref", plan, route, opt, mode, seed


def summarize(records):
    head = ["series", "class", "plan", "route", "condition", "grid"]
    keys = sorted({k[:-1] for k in records})
    fields = sorted(set().union(*(v[3].keys() for v in records.values())))
    teams = [[*head, "panel", "n", *fields]]
    net = [
        [
            *head,
            "panel",
            "n",
            "measure",
            "low",
            "high",
            "refLow",
            "refHigh",
            "netLow",
            "netHigh",
            "selfSaved",
            "peersSaved",
        ]
    ]
    openings = [
        [
            *head,
            "seed",
            "main",
            "observed",
            "strict",
            "rally",
            "fare",
            "alternative",
            "complete",
        ]
    ]
    for key in keys:
        s, w, g, m, opt, mode = key
        for panel, starts in [("1", STARTS[:1]), ("2", STARTS[1:]), ("all", STARTS)]:
            seeds = [t + i for t in starts for i in range(N)]
            a = [records[*key, k] for k in seeds]
            counts = sum((r[3] for r in a), Counter())
            teams.append([*key, panel, len(a), *[int(counts[k]) for k in fields]])
            if panel == "all":
                for k, (masks, fare, alt, ob) in zip(seeds, a, strict=True):
                    openings.append(
                        [
                            *key,
                            k,
                            *[
                                masks[i]
                                for i in ["main", "observed", "strict", "rally"]
                            ],
                            fare,
                            alt,
                            int(ob["full"]),
                        ]
                    )
            if w == "Ref":
                continue
            b = [records[control(s, g, m, opt, mode, k)] for k in seeds]
            survivals = ["", ""]
            if all(v[3]["full"] for v in a + b):
                survivals = [
                    sum(y[3][k] - x[3][k] for x, y in zip(a, b, strict=True))
                    for k in ("ownDead", "peersDead")
                ]
            for measure in a[0][0]:
                al, ah = avg(a, measure)
                bl, bh = avg(b, measure)
                net.append(
                    [
                        *key,
                        panel,
                        len(a),
                        measure,
                        *map(num, (al, ah, bl, bh, al - bh, ah - bl)),
                        *survivals,
                    ]
                )
    return {
        "teams.csv": table(teams),
        "net.csv": table(net),
        "openings.csv": table(openings),
        "contrasts.csv": contrasts(keys, records),
    }


def contrasts(keys, records):
    # Register each question once. The old table's timing and pressure
    # comparisons stay in the previous source, not duplicated here.
    rows = [
        [
            "class",
            "grid",
            "panel",
            "seed",
            "experiment",
            "axis",
            "choice",
            "goals",
            "refGoals",
        ]
    ]

    def compare(axis, label, w, mode, left, right):
        for panel, start in enumerate(STARTS, 1):
            for k in range(start, start + N):
                for choice, (s, g, m, c, view) in [
                    ("initial", left),
                    ("changed", right),
                ]:
                    company = records[s, w, g, m, c, mode, k]
                    other = records[control(s, g, m, c, mode, k)]
                    rows.append(
                        [
                            w,
                            mode,
                            panel,
                            k,
                            label,
                            axis,
                            choice,
                            company[0][view],
                            other[0][view],
                        ]
                    )

    for s, w, g, m, c, mode in keys:
        if w == "Ref":
            continue
        here = (s, g, m, c, "observed")
        base = ("base", g, m, c, "observed")
        label = f"{s}/{g}/{m}/{c}"
        if (
            s == "base"
            and g == "two"
            and (m, c)
            in [
                ("pair", "step"),
                ("rally", "west"),
                ("pair", "reserve"),
                ("walk", "west"),
            ]
        ):
            compare("last-cast", label, w, mode, (*base[:-1], "strict"), base)
        if s == "group":
            compare("proof", label, w, mode, base, (*base[:-1], "main"))
            compare("actual-cast", label, w, mode, base, here)
        if s == "identity":
            if c == "observe":
                compare(
                    "portrait",
                    label,
                    w,
                    mode,
                    ("group", g, m, "west", "observed"),
                    here,
                )
            else:
                compare(
                    "reaction",
                    label,
                    w,
                    mode,
                    ("identity", g, m, "observe", "observed"),
                    here,
                )
        if s == "strike":
            axis, parent = {
                "mixed": ("assignment", ("base", g, m, "west", "observed")),
                "physical": ("spell-support", ("strike", g, m, "mixed", "observed")),
                "target": ("target", ("strike", g, m, "mixed", "observed")),
            }[c]
            compare(axis, label, w, mode, parent, here)
        if s == "style":
            match = "shop" if m == "finesse" else "strike"
            compare(
                "training", label, w, mode, (match, g, "linked", c, "observed"), here
            )
            if m == "finesse":
                compare(
                    "purchase",
                    label,
                    w,
                    mode,
                    ("style", g, "duel", c, "observed"),
                    here,
                )
        if s == "bow":
            compare("range-kit", label, w, mode, ("strike", g, m, c, "observed"), here)
        if s == "shop":
            compare("purchase", label, w, mode, ("strike", g, m, c, "observed"), here)
        if s == "outer" and (m, c) != ("pair", "clash"):
            compare(
                "formation"
                if c == "evade"
                else "extraction"
                if m == "linked"
                else "sound",
                label,
                w,
                mode,
                ("outer", g, "pair", "clash", "observed"),
                here,
            )
    require(len(rows) > 1, "no paired comparisons")
    return table(rows)
