"""Open the actual level-specific companion packets. Fail closed on stale archive keys."""

import json
import lzma
import os
import time
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import inputs
from strength.adventure import party_edition as native
from strength.adventure.local_mix import published
from strength.adventure.validation import digest, encode, verify_bundle
from strength.adventure.watch_teams import CLASSES

p = Path(os.environ["LC"])
src = json.loads((p / "full-queue.json").read_bytes())
profiles = json.loads(lzma.decompress((p / "held.json.xz").read_bytes()))
out = p / "companions"
out.mkdir(exist_ok=True)
assert len(CLASSES) == 13 and set(CLASSES) == native.REVIEWED
each = []
for level in range(1, 21):
    t = time.monotonic()
    for name in CLASSES:
        for code, w in src["cohort"][name][level - 1]:
            raw = profiles[code]
            assert raw["level"] == level and raw["cls"] == name and digest(raw) == code
    rot = []
    for seed, order, trio in src["openings"]:
        from strength.adventure.volunteer_confirm import base

        rnd = base.timing.base.Stream(seed)
        branch = []
        for seat, selector in enumerate(order):
            if selector == 0:
                continue
            clsName = trio[selector - 1]
            roll = rnd.number(f"opening/{seat}", 10**12)
            branch.append((seat, clsName, roll))
        rot.append([seed, order.index(0), branch])
    tally = []
    for name in CLASSES:
        fresh = inputs.produce(name, level)
        old = dict(src["cohort"][name][level - 1])
        for i, r in enumerate(fresh["profiles"]):
            [v] = r["alternatives"]
            h = digest(v)
            assert F(old.pop(h)) == published(r["weight"]), (level, name)
            tally.append((f"{name}:{level}:0:0:{i}:0", h, str(published(r["weight"]))))
        assert not old
    reg = out / f"level-{level}"
    try:
        issued = native.build(reg, [pick for pick, _, _ in tally])
        verify_bundle(issued, issued.name)
        compiled = json.loads((issued / "packet.json").read_bytes())["selections"]
        assert len(compiled) == len(tally)
        cards = {}
        for pick, sha, mass in tally:
            card = compiled[pick]
            assert digest(card["profile"]) == sha and published(
                card["familyWeight"]
            ) == F(mass)
            cards[sha] = (pick, card["sourceId"])
        result = dict(
            level=level,
            status="source-and-transaction",
            stamp=issued.name,
            portion=tally,
            cards=cards,
        )
    except (ValueError, KeyError, TypeError, AssertionError, IndexError) as e:
        result = dict(
            level=level, status="not-certified", portion=tally, reason=str(e)[:250]
        )
    result.update(formations=rot, clock=time.monotonic() - t)
    (out / f"{level:02}.json").write_bytes(encode(result))
    each.append(result)
    print(
        level,
        len(tally),
        result["status"],
        result.get("reason", ""),
        round(result["clock"], 3),
        flush=True,
    )
(p / "crew.json").write_bytes(encode(each))
