"""Build real, pre-decision, full-weight rotation schedules from the declared published masks."""

import json
import lzma
import os
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import (
    chapter_menu,
    current_openings,
    day_ranges,
    local_mix,
    mission_registry,
    rotation_scoring,
    volunteer_confirm,
)
from strength.adventure.inputs import full_vocabulary
from strength.adventure.validation import digest, encode
from strength.adventure.watch_teams import CLASSES
from strength.contracts import ENVIRONMENTS, tier
from strength.resources.cold_cards import options

p = Path(os.environ["LC"])
sub = os.environ["LKEY"]
official = {
    (q["identity"], int(q["level"])): q
    for q in current_openings.data(current_openings.FAMILIES)
    if q["identity"] in [sub, *CLASSES] and not q["variant"]
}
slots = chapter_menu.run()["scope"]
cases = volunteer_confirm.fresh()
rotation = rotation_scoring.Rotation(
    tuple(
        tuple(rotation_scoring.Start(*x) for x in cases[j : j + 286]) for j in (0, 286)
    )
)
lineage = json.loads((p / "roster.json").read_bytes())
summary, packages = {}, {}
with full_vocabulary():
    for lv in range(1, 21):
        for name in [sub, *CLASSES, "Ref"]:
            raw = options(name, lv, 0, 0)
            assert raw and all(len(body) == 1 for w, body in raw)
            choices = local_mix.shares((digest(card), w) for w, (card,) in raw)
            key = (name, lv)
            if name != "Ref":
                rec = official[key]
                assert digest([[h, str(w)] for h, w in choices]) == rec["digest"], key
            for w, (card,) in raw:
                packages[digest(card)] = card
            summary[key] = choices
            if name in ("Cleric", sub) and not (lv < 3 and name == sub):
                who = "Cleric" if name == "Cleric" else "Life Domain"
                projected = json.loads(
                    (p / "spellcards" / f"{lv:02}-{who}.json").read_bytes()
                )["cards"]
                assert (
                    local_mix.shares(
                        (digest(c), z["weight"])
                        for z in projected
                        for c in z["alternatives"]
                    )
                    == choices
                )
        print(
            lv,
            len(summary[sub, lv]),
            len(summary["Cleric", lv]),
            "same" if summary[sub, lv] == summary["Cleric", lv] else "different",
            flush=True,
        )
protocol = "cleric-reading-v1"
schedule = []
for label in slots:
    lv = int(label["level"])
    day = label["day"]
    goal = mission_registry.current(lv, day)
    assert goal.signature == label["signature"]
    roles = {}
    for name in (sub, "Cleric", "Ref"):
        position = summary[name, lv]
        origin = digest(
            [label["opening"], name, "", digest([[h, str(w)] for h, w in position])]
        )
        entries = {}
        for env in ENVIRONMENTS:
            c = day_ranges.Coordinate(name, "same", env, lv, day, protocol)
            menu = local_mix.Menu(c, origin, position)
            entries[env] = [
                menu.signature,
                [[h, str(w), menu.binding(h)] for h, w in position],
            ]
        roles[name] = entries
    schedule.append(
        dict(
            level=lv,
            task=day,
            book=goal.book,
            kind=goal.kind,
            chapter=label["chapter"],
            goal=goal.goal,
            parts={k: str(v) for k, v in goal.parts},
            weight=str(dict(day_ranges.days(20))[lv, day]),
            source=goal.signature,
            roles=roles,
        )
    )
assert len(schedule) == 53 and {x["source"] for x in schedule} == {
    x["rule"] for x in lineage["tasks"]
}
assert all(
    sum(F(q["weight"]) for q in schedule if tier(q["level"]) == t) == 1
    for t in range(1, 5)
)
r = {
    name: sum(len(summary[name, r["level"]]) for r in schedule)
    for name in (sub, "Cleric", "Ref")
}
trial = dict(
    roles=r,
    openings=cases,
    signature=digest(cases),
    schedule=schedule,
    cohort={
        k: [[[h, str(w)] for h, w in summary[k, lv]] for lv in range(1, 21)]
        for k in [sub, *CLASSES, "Ref"]
    },
    protocol=protocol,
)
(p / "full-queue.json").write_bytes(encode(trial))
(p / "held.json.xz").write_bytes(lzma.compress(encode(packages), preset=2))
print(len(packages), r, len(cases), Counter(x["kind"] for x in schedule))
