"""Verify what the Spiritual Guardian could see and who actually benefited on the trail."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure import protector_results as summary
from strength.adventure import protector_trials as t
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import sha
from strength.adventure.validation import encode

STAMP = "d93085b77233e26a9b4ddeb10cf8945906dc71ba61f6cb8e715c3cbcd09619fb"


def audit(src):
    class Watch(t.feature.Features):
        def handles(self):
            f = super().handles()
            if getattr(self, "feature_area", None) == "trail" and not hasattr(
                self, "loss_note"
            ):
                self.loss_note = Counter()
                seen.append(self.loss_note)
            return f

        def damage(self, p, amount, name, kind, **kw):
            self.handles()
            crew = (
                getattr(self, "feature_area", None) == "trail"
                and type(p.i) is int
                and 4 <= p.i < 7
                and amount > 0
                and not p.life.dead
            )
            if crew:
                w = self.loss_note
                actor = self.party[self.seat]
                reason = (
                    "fallen"
                    if not p.hp
                    else "unable"
                    if not actor.awake
                    else "notRaging"
                    if not actor.rage
                    else "distance"
                    if self.dist(actor, p) > 30
                    else "hidden"
                    if not self.sight(actor, p)
                    else "used"
                    if not actor.react
                    else "eligible"
                )
                w[reason] += 1
            return super().damage(p, amount, name, kind, **kw)

    cfg = t.core.bridge.setup(src)[0]
    deck, opt, boards, cost = cfg
    out = []
    with (
        patch.object(t.feature, "Features", Watch),
        lzma.open(summary.PUBLIC / summary.TAPE) as fp,
    ):
        for c in t.pilot.draws():
            seed, s, rows = json.loads(next(fp))
            [_, i, h, bag, tracks] = rows[0]
            key, hands = deck[i]
            team, slot, bags = t.pilot.assign(c, opt)
            team[slot], _, bags[slot] = hands[h]
            plan = t.pilot.forge.kits.provision(tuple(bags))
            require(
                c[0] == seed
                and s == slot
                and encode(t.pilot.pack_info(plan)) == encode(bag),
                "changed input",
            )
            for g, option, z, _, book, *_ in tracks:
                if option != "defend":
                    continue
                seen = []
                with (
                    t.feature.apply("guardian", slot, option) as trace,
                    t.pilot.supply.charges(),
                ):
                    a = t.core.day.play.trial(
                        (
                            tuple(team),
                            slot,
                            c[0],
                            g,
                            key,
                            cost,
                            boards[g],
                            plan,
                            "respond",
                        ),
                        "prior",
                    )
                require(
                    seen
                    and all(v == seen[0] for v in seen)
                    and encode(a) == encode(z)
                    and t.core.rules.consolidate(trace)
                    == {k: v for k, v in book.items() if k in ("trail", "station")},
                    "changed trail or station",
                )
                require(
                    seen[0]["eligible"] == book["trail"].get("onPatrol", 0),
                    "missing rescue",
                )
                out.append([seed, g, seen[0], book["trail"].get("paid", 0)])

    require(
        len(out) == 1144 and sha(encode(out)) == STAMP, "different ordered witnesses"
    )
    return {
        g: (
            sum((z[2] for z in out if z[1] == g), Counter()),
            sum(z[3] for z in out if z[1] == g),
        )
        for g in t.core.GRIDS
    }


if __name__ == "__main__":
    print(audit(Path(sys.argv[1])))
