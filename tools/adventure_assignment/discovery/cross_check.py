"""Post-hoc challenge only. Do four *same-person* attempts cover each known split success?"""

import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from compare import paid, physical
from execute import attempt, choice_giant, choice_passage, forbid, old
from inspect_plans import ensure, restore
from source import inputs, project

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def cases(archive, proposals):
    with proposals.open("rb") as stream:
        for j, case, raw in inputs(archive):
            for r in raw:
                v, arms = r[-2:]
                if v is None:
                    continue
                line = stream.readline()
                if len(arms) != 4:
                    continue
                wins = {k for k, x in restore(v, arms).items() if x}
                if not wins or any(a == b for a, b, _ in wins):
                    continue
                token, plans = json.loads(line)
                scene = project(v, r[1])
                require(
                    token == sha256(encode(scene) + b"\n").hexdigest(), "other input"
                )
                z = ensure(scene, plans)
                reused = restore(v, arms)
                test = [list(k) for k in sorted(z) if k[0] == k[1] and k not in reused]
                require(
                    len(test) == 2 and len(wins) == 1, "changed counterexample family"
                )
                yield j, case, r, test, token
        require(not stream.read(), "other sample")


def stress(archive, proposals, roles, output):
    target = list(cases(archive, proposals))
    deck, _, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    roster = old.ledger.bundles(deck)
    missions = old.draw.fresh()
    boards, geo = choice_giant.verify_geometry()
    require(not geo["quarantined"], "audit geometry before use")
    results = []
    with (
        patch.object(choice_passage.Journey, "arrange", forbid),
        patch.object(old.FinalRoom, "arrange", forbid),
    ):
        for j, case, row, missing, token in target:
            i, g, num, h, _, prior, view, arms = row
            crew, seat = old.base.groups.crew(missions[j], opt)
            key, n, bag = list(old.ledger.assigned(missions[j], roster))[i]
            require(
                n == num and digest(missions[j]) == digest(case), "different opening"
            )
            crew[seat] = heroes[key][n][0]
            entry, origin, other = attempt(
                missions[j],
                key,
                tuple(crew),
                seat,
                cost,
                boards,
                g,
                bag,
                [missing, token],
                Counter(),
            )
            require(h == entry and prior == origin, "stale origin")
            proofs = []
            for receipt in arms.values():
                a, b, _, keeper, order = receipt[2]
                plan = [keeper, order[0], b - a]
                proofs.append(
                    [
                        plan,
                        "prior",
                        paid(view, plan, receipt, seat),
                        digest(physical(receipt)),
                    ]
                )
            for plan, receipt, _ in other:
                proofs.append(
                    [
                        plan,
                        "new",
                        paid(view, plan, receipt, seat),
                        digest(physical(receipt)),
                    ]
                )
            require(
                {a for (a, b, _), *rest in proofs if a == b} == set(range(4)),
                "not all same",
            )
            found = any(a == b and x["delivered"] for (a, b, _), _, x, _ in proofs)
            results.append(
                [
                    j,
                    i,
                    g,
                    found,
                    proofs,
                    dict(
                        owner=view["key"],
                        roster=[a[0] for a in view["resources"]],
                        witnessed=[
                            [receipt[2], receipt[0][17:19], receipt[1], receipt[3]]
                            for receipt in arms.values()
                        ],
                    ),
                ]
            )
    with output.open("xb") as f:
        f.write(encode(dict(eligible=False, selectedByOutcome=True, tests=results)))
    print(Counter((r[2], r[3]) for r in results), sorted({r[0] for r in results}))


if __name__ == "__main__":
    stress(*(Path(x) for x in sys.argv[1:]))
