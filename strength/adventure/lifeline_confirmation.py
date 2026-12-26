"""A fresh slate of all 286 trios per batch, with both client consent conditions."""

from collections import Counter, defaultdict

from . import lifeline_counts as results
from . import lifeline_fresh as fresh
from . import lifeline_study as study
from .chain_catalog import require
from .timely_review import entrant, opening
from .validation import digest

PAIRS = (
    ("stand", "last"),
    ("last", "decline"),
    ("stand", "decline"),
    ("decline", "scene"),
    ("scene", "defer"),
    ("decline", "noDealWait"),
    ("broad", "scene"),
    ("loss", "scene"),
    ("scene", "hold"),
    ("hold", "protect"),
    ("offer", "protect"),
    ("scene", "protect"),
)


def report(raw, tables):
    checked = results.Measures()
    counts = defaultdict(Counter)
    moves = defaultdict(Counter)
    contribution = defaultdict(Counter)
    seen = set()
    for (s, seats, trio), (seed, hero, rows) in zip(fresh.schedule(), raw, strict=True):
        require(seed == s and hero == seats.index(0) and len(rows) == 30, "changed opening")
        opening(tables, "fresh", seed, seats, trio)
        for name, m, states, notes in rows:
            require(
                (seed, name, m) not in seen and name in fresh.experiment.trial.study.CANDIDATES, "wrong group"
            )
            seen.add((seed, name, m))
            arms = {}
            for (plan, scenario, _, _), r in zip(fresh.ARMS, states, strict=True):
                z = arms[plan] = Counter(
                    dict(zip((*fresh.experiment.FIELDS, "conflictSeen"), r, strict=True))
                )
                note = notes.get(plan, {})
                checked.verify((seed, name, plan), m, scenario, z, note)
                if name == "Ref" or "/" in name:
                    continue
                g = contribution[m, plan]
                g.update(
                    n=1,
                    area=int(z["conflictSeen"] > 0),
                    offered=z["start"],
                    held=z["released"],
                    react=z["reactionLost"],
                    con=z["broken"],
                    another=int(len(note.get("payments", [])) > 1),
                    prepaidSlot=z["heldSlot"],
                    prepaidScroll=z["heldScroll"],
                    either=z["expired"] + z["ended"],
                    changed=int(z["multi"]),
                    stopped=z["control"],
                    wounds=z["damage"],
                )
            results.record(counts, entrant(name), m, seed // 10000, hero, arms)
            for q, t in (("decline", "noDealWait"), ("scene", "defer")):
                study.pairs(
                    notes.get(q, {}),
                    notes.get(t, {}),
                    arms[q],
                    arms[t],
                    hero,
                    s,
                    m,
                    name,
                    "fresh/" + q,
                    moves,
                    tables,
                )
            require(not arms["protect"]["reactionLost"], "unreserved reaction")
            require(
                notes.get("offer", {}).get("prepare") == notes.get("protect", {}).get("prepare"),
                "missing exposure",
            )
    require(len(seen) == 572 * 30, "wrong denominator")
    results.emit(tables, "fresh", counts, PAIRS, fresh.SEEDS)
    for (tag, m, group, condition), d in sorted(moves.items()):
        require(
            sum(d[k] for k in fresh.play.CHECKS) == d["n"] and d["same"] + d["handoff"] == d["again"],
            "missing alternate",
        )
        tables["delay"].append({"sample": tag, "mode": m, "group": group, "condition": condition, **d})
    for (m, plan), d in sorted(contribution.items()):
        require(d["n"] == 7436 and d["offered"] == d["held"] + d["con"] + d["either"] + d["react"], "unpaid")
        tables["fresh"].append({"mode": m, "plan": plan, **d})
    return {"grid": checked.ruling(), "runs": digest(raw)}
