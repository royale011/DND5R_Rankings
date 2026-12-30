"""A common field of view need not mean common language, authority or consent."""

from collections import Counter, defaultdict

from . import lifeline_appeal as ask
from . import lifeline_confirmation as confirm
from . import lifeline_grid as geometry
from . import lifeline_trials as cases
from . import secure_checks
from .chain_catalog import require
from .field_challenges import Check
from .grid_policy import RangeConflict, choose, consistent
from .validation import digest

PAIRS = (
    ("decline", "scene"),
    ("decline", "single"),
    ("common", "single"),
    ("single", "advantage"),
    ("single", "urgent"),
    ("single", "easy"),
    ("easy", "scene"),
    ("single", "delegate"),
    ("single", "scene"),
)
COLUMNS = ("team", "personal", "others", "dead", "patrol", "patrolDead", "joined", "carried")


def validate(arm, q, notes, said):
    tried = set()
    yes = set()
    acts = set()
    for tick, who, target, group, roll, a, b, ok, feet in said:
        require(
            0 <= who <= 3
            and (tick, who) not in acts
            and not set(group) & tried
            and tick >= q["signal"] > 0
            and target in group
            and set(group) <= set(ask.ROSTER)
            and len(group) == len(feet)
            and max(feet) <= 60
            and min(feet) > 0,
            "impossible request",
        )
        require(
            (arm == "delegate" and group == [4, 5, 6] and target == 4)
            or (arm != "delegate" and group == [target]),
            "unappointed spokesperson",
        )
        require(arm != "common" or 6 not in group, "assumed language")
        require(ask.willing(Check(*roll), arm, a, b) == bool(ok), "wrong check")
        if q["trip"]:
            require((notes["round"], q["actor"] - 1) != (tick, who), "double action")
        acts.add((tick, who))
        tried.update(group)
        if ok:
            yes.update(group)
    require(
        q["present"] & ~sum(1 << (h - 4) for h in yes) == 0 and q["present"] & ~q["patrol"] == 0,
        "unwilling party",
    )
    cases.play.reconcile(Counter(q), notes)
    return yes


def profile(r, hero):
    s = r["safe"]
    p = r["patrol"]
    require(
        0 <= s | r["dead"] <= 15
        and 0 <= p | r["patrolDead"] <= 7
        and not s & r["dead"]
        and not p & r["patrolDead"]
        and r["trip"] + r["station"] <= 1
        and r["joined"] <= r["station"],
        "contradictory destination",
    )
    first = s >> hero & 1
    return {
        "n": 1,
        "team": s.bit_count(),
        "dead": r["dead"].bit_count(),
        "personal": first,
        "others": s.bit_count() - first,
        "open": 4 - s.bit_count() - r["dead"].bit_count(),
        "patrol": p.bit_count(),
        "patrolDead": r["patrolDead"].bit_count(),
        "patrolOpen": 3 - p.bit_count() - r["patrolDead"].bit_count(),
        "joined": r["joined"],
        "trip": r["trip"],
        "carried": r["present"].bit_count(),
        "full": int(r["present"] == 7),
        "exitsByHero": int(r["actor"] == hero + 1),
        "arrival": r["station"],
        "rolls": 0,
        "passes": 0,
        "attempts": 0,
        "any": 0,
        "agreements": 0,
        "ownActions": 0,
        "ownOK": 0,
        "allWilling": 0,
        "slots": r["slots"],
        "costSlot": r["cast"],
        "costScroll": r["scroll"],
    }


def report(raw, old, tables):
    sums = defaultdict(Counter)
    grids = {"square": {}, "alternating": {}}
    for (seed, hero, values), (s, records) in zip(old, raw, strict=True):
        require(s == seed and len(values) == 30, "different opening")
        b = s // 10000
        entries = {(name, m): data for name, m, data in records}
        require(len(entries) == len(records), "duplicate speech")
        for name, m, states, notes in values:
            by = {
                key: dict(zip((*cases.FIELDS, "conflictSeen"), r, strict=True))
                for (key, *_), r in zip(confirm.fresh.ARMS, states, strict=True)
            }
            selected = entries.pop((name, m), None)
            require(bool(selected) == bool(notes.get("scene", {}).get("call")), "changed contact")
            if selected:
                require(
                    len(selected) == len(ask.ARMS) and len({row[3] for row in selected}) == 1,
                    "different audience",
                )
            for i, arm in enumerate((*ask.ARMS, "decline", "scene")):
                flaw = None
                current = by[arm] if arm in by else by["decline"]
                if arm in ask.ARMS and selected:
                    vector, note, speech, prefix = selected[i]
                    current = dict(zip(ask.SAVED, vector, strict=True))
                    yes = validate(arm, current, note, speech)
                    require(note["call"] == notes["scene"]["call"], "changed before call")
                    try:
                        geometry.audit(m, note)
                    except RangeConflict as exc:
                        flaw = str(exc)
                    fields = profile(current, hero)
                    fields.update(
                        rolls=sum(v[5] != 0 for v in speech),
                        passes=sum(v[7] for v in speech if v[5]),
                        attempts=len(speech),
                        any=int(bool(speech)),
                        agreements=len(yes),
                        allWilling=int(len(yes) == 3),
                        ownActions=sum(v[1] == hero for v in speech),
                        ownOK=sum(v[1] == hero and v[7] for v in speech),
                    )
                    for step in speech:
                        tick, person, target, group, test, a, c, ok, dist = step
                        tables["requests"].append(
                            {
                                "seed": s,
                                "identity": name,
                                "mode": m,
                                "arm": arm,
                                "hero": hero,
                                "actor": person,
                                "round": tick,
                                "target": target,
                                "people": len(group),
                                "farthest": max(dist),
                                "mod": test[0],
                                "floor": test[1],
                                "advantage": int(arm == "advantage" or test[2]),
                                "trained": int(test[3]),
                                "first": a,
                                "second": c,
                                "yes": ok,
                                "passengers": current["present"],
                                "origin": prefix,
                            }
                        )
                else:
                    fields = profile(current, hero)
                grids[m][s, name, arm] = flaw
                sums[name, arm, m, b].update(fields)
                if name != "Ref" and "/" not in name:
                    sums["13", arm, m, b].update(fields)
        require(not entries, "extra meeting")
    a, z = confirm.fresh.SEEDS
    secure_checks.direction(
        tables,
        "lifeline-influence",
        {k: v for k, v in sums.items() if k[0] != "13"},
        "Ref",
        PAIRS,
        COLUMNS,
        (a, z),
    )
    for (name, arm, m, b), value in sorted(sums.items()):
        if b != a:
            continue
        scale = 13 if name == "13" else 1
        row = value.copy()
        row.update(sums[name, arm, m, z])
        ref = sums["Ref", arm, m, a].copy()
        ref.update(sums["Ref", arm, m, z])
        require(
            row["n"] == 572 * scale
            and row["passes"] <= row["rolls"] <= row["attempts"]
            and (arm == "scene" or row["carried"] <= row["agreements"]),
            "wrong coverage",
        )
        net = {k + "Net": row[k] - ref[k] * scale for k in COLUMNS}
        tables["consent"].append(
            {
                "identity": name,
                "mode": m,
                "arm": arm,
                **row,
                **net,
                "teamPP": round(25 * net["teamNet"] / row["n"], 6),
                "patrolPP": round(100 * net["patrolNet"] / (3 * row["n"]), 6),
            }
        )
    return {"results": digest(raw), "ruler": choose(grids, lambda m, k, x: consistent(not x, x or ""))}
