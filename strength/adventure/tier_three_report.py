"""Current tier-3 case checks. No adventure status or grade can be inferred from these columns."""

import csv
import json
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.storage import ROOT

from . import current_bank, landro, pyarados
from .chain_catalog import read, require
from .inquiry_cards import other_seats
from .live_pilot import sha
from .margin_review import LABELS, classify
from .social_report import percent
from .tier_three_cards import Entry, groups
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "tier_three_sources.json"
UNITS = {"hours", "helpHours", "psychic", "touches", "actions", "afterHarm", "repeatActions", "repeatHarm"}
ANCHORS = ("Ref", "Bard")
CHECKS = (
    ("personalReach", "near"),
    ("near", "canAct"),
    ("firstTouch", "fourTurns"),
    ("firstTouch", "repeat"),
    ("fourTurns", "repeat"),
    ("hp8", "repeat8"),
    ("repeat", "afterRepeat"),
    ("fourTurns", "afterCast"),
    ("fourTurns", "hp8"),
    ("fourTurns", "hp12"),
    ("hp8", "afterCast8"),
    ("hp12", "afterCast12"),
)


def verify():
    pins = json.loads(PINS.read_bytes())
    require(sha((HERE / "inquiry_sources.json").read_bytes()) == pins["roster"], "different opening cohort")
    require(len({(f, p) for f, p, h in pins["rules"]}) == 69, "incomplete sources")
    for f, p, h in pins["rules"]:
        require(digest(read(f, p)) == h, "review changed passage: " + f + p)
    # This program reproduces the earlier local probes. They were recorded
    # when the colossus was a control. Do not use the changing live schedule.
    snapshot = ROOT / "docs/work-notes/current-bank-20261219"
    original = (snapshot / "selection.json").read_bytes()
    require(
        sha(original) == "d6430154f4d6b3a5ec39327eb9f909bff33b3af5a6cf1bf48059ee4487934730",
        "changed historical selection",
    )
    for f, (count, h) in json.loads(original)["files"].items():
        require(sha((snapshot / (f + ".csv")).read_bytes()) == h, "changed historical cases")
    return pins


@lru_cache(None)
def local(team):
    return {**pyarados.opening(tuple(s.seat for s in team)), **landro.trial(team)}


def run(groups):
    helpers = tuple(Entry(s) for s in other_seats(13))
    out = {}
    for (key, role, variant, lv), entries in groups.items():
        require(lv == 13, "level mismatch")
        for anchor in ANCHORS:
            fourth = groups[anchor, "replacement" if anchor == "Ref" else "base", "", 13]
            totals = Counter()
            for subject, w in entries.items():
                for ally, z in fourth.items():
                    for k, n in local((subject, *helpers, ally)).items():
                        require(n >= 0 and (n <= 1 or k in UNITS), "invalid local probability")
                        totals[k] += w * z * n
            require(sum(entries.values()) == sum(fourth.values()) == 1, "seat weight")
            out[anchor, role, key, variant] = dict(totals)
    return out


def summary(results):
    rows = []
    counts = Counter()
    opposite = []
    for (a, role, key, v), stats in sorted(results.items()):
        info = {"anchor": a, "role": role, "identity": key, "variant": v}
        data = info.copy()
        ref = results[a, "replacement", "Ref", ""]
        for k, p in stats.items():
            base = 100 if k in UNITS else 1
            data[k] = percent(p / base)
            data[k + "Net"] = percent((p - ref[k]) / base)
        rows.append(data)
        if role == "replacement":
            continue
        for start, end in CHECKS:
            own = stats[end] - stats[start]
            prior = ref[end] - ref[start]
            state = classify((own, own), (prior, prior))
            counts[a, start, end, state] += 1
            if state.startswith("opposite"):
                opposite.append(
                    {
                        **info,
                        "start": start,
                        "end": end,
                        "party": percent(own),
                        "substitute": percent(prior),
                        "net": percent(own - prior),
                    }
                )
    directions = []
    for a in ANCHORS:
        for start, end in CHECKS:
            part = {k: counts[a, start, end, k] for k in LABELS}
            require(sum(part.values()) == 547, "missing eligible match")
            directions.append({"anchor": a, "start": start, "end": end, **part})
    with (ROOT / "docs/work-notes/inquiry-20261218/history.csv").open(encoding="utf8") as f:
        history = list(csv.DictReader(f))
    for a in ANCHORS:
        parts = {k: sum(r[k] for r in directions if r["anchor"] == a) for k in LABELS}
        history.append({"scope": "tier3-controls-" + a, "n": sum(parts.values()), **parts})
    return {"party": rows, "directions": directions, "opposite": opposite, "history": history}


def trail():
    for d in (45, 50, 55):
        for trained in (False, True):
            for needs_hit in (False, True):
                s = pyarados.intervene("Guide", distance=d, proficient=trained, needs_hit=needs_hit)
                yield {
                    "distance": d,
                    "trained": trained,
                    "needsHit": needs_hit,
                    "remaining": s.ammo,
                    "hit": percent(s.hit),
                    "intervened": percent(s.joined),
                }


def consequences():
    m = pyarados
    for aid in (0, 1, 2, 3):
        hp = m.trail(aid, joined=aid < 3)
        yield {"unopposed": aid, **hp, "confirmedDeaths": sum(v == 0 for v in hp.values())}


def station():
    # Each row is a terminal condition, never a simulated combat win.
    m = pyarados
    together = frozenset((m.NOR, "Yaris"))
    for case, alive, dead, threat, stone, offered, locals_safe in [
        ("reunited", together, (), (), True, True, 6),
        ("inside", (m.NOR, "Marta"), (), (), True, True, 0),
        ("court-only", together, (), ("Omina",), True, True, None),
        ("unconfirmed", (m.NOR,), (), (), True, True, 6),
        ("commander-alone", (m.NOR,), m.MILITIA - {m.NOR}, (), True, True, 6),
        ("missing-stone", together, (), (), False, True, 6),
        ("not-offered", together, (), (), True, False, 6),
        (
            "ten-quiet-minutes",
            (),
            m.courtyard(unopposed=100, intervened=False)["militia"].keys(),
            (),
            True,
            True,
            0,
        ),
    ]:
        result = m.Aftermath(
            frozenset(alive), frozenset(dead), frozenset(threat), locals_safe, m.NOR in alive, stone, offered
        ).settle()
        yield {
            "case": case,
            "confirmedAlive": " / ".join(sorted(alive)),
            "confirmedDead": " / ".join(sorted(dead)),
            "active": " / ".join(threat),
            "stone": stone,
            "offered": offered,
            **result,
        }


def collection():
    for label, actions in [
        ("touch", [(0, "touch", {"check": 15, "damage": 11})]),
        ("retry", [(0, "touch", {"check": 14, "damage": 11}), (1, "touch", {"check": 15, "damage": 10})]),
        ("suppressed", [(0, "dispel", {"check": 14, "slot": 3}), (9, "touch", {})]),
        ("expired", [(0, "dispel", {"check": 14, "slot": 3}), (10, "touch", {"check": 14, "damage": 11})]),
        ("crystal", [(0, "transfer", {}), (1, "pick-up", {})]),
        ("alert", [(0, "damage-sentinel", {})]),
    ]:
        state = landro.Engine(has_crystal=label == "crystal", consent=label == "crystal")
        for now, action, kw in actions:
            state, cost = landro.act(state, now, action, **kw)
            yield {
                "route": label,
                "round": now,
                "action": action,
                "slot": kw.get("slot"),
                "check": kw.get("check"),
                "psychic": cost,
                "removed": state.removed,
                **state.view(now),
            }


def report(root, body, spells, folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external folder only")
    pins = verify()
    tables = summary(run(groups(root, body, spells, pins)))
    tables.update(
        travel=list(pyarados.window_table()),
        shots=list(trail()),
        road=list(consequences()),
        station=list(station()),
        engine=list(collection()),
    )
    folder.mkdir()
    scripts = (
        "current_bank.py",
        "tier_three_cards.py",
        "tier_three_report.py",
        "pyarados.py",
        "landro.py",
        "inquiry_cards.py",
        "burden_sheets.py",
        "field_challenges.py",
        "social_actions.py",
        "margin_review.py",
    )
    audit = {
        "eligibleForRating": False,
        "level": 13,
        "cases": {"pyarados": "candidate", "colossus": "control"},
        "source": sha(PINS.read_bytes()),
        "scripts": {n: sha((HERE / n).read_bytes()) for n in scripts},
        "files": {k: current_bank.emit(folder, k, rows) for k, rows in tables.items() if rows},
    }
    (folder / "audit.json").write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf8")
    return audit


if __name__ == "__main__":
    print(report(*map(Path, sys.argv[1:]))["files"])
