"""Retain the entire witnessed response at the gala. Vary only the later interception."""

import sys
from collections import defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest

if __package__:
    from . import gala_compliance as guest
else:
    import gala_compliance as guest

TURN = 7506
REPEATS = 8


def splice(before, after):
    s = before["expedition"]
    t = after["expedition"]
    require(
        before["seed"] == after["seed"]
        and before["repeat"] == 0
        and 1 <= after["repeat"] <= REPEATS
        and all(
            before[k] == after[k] for k in before if k not in ("repeat", "expedition")
        )
        and all(
            s["prep"][k] == t["prep"][k]
            for k in s["prep"]
            if k not in ("at", "actions")
        ),
        "non-matching initial party",
    )
    first = s["night"]
    second = t["night"]
    prefix = [z for z in first["steps"] if z[0] <= TURN]
    reference = [z for z in second["steps"] if z[0] <= TURN]
    require(
        prefix[-1][1:] == reference[-1][1:] == [s["prep"]["agent"], "move", "street"]
        and first["line"] == second["line"]
        and all(z[1] == s["prep"]["agent"] for z in prefix + reference),
        "not the same doorway",
    )
    suffix = [z for z in second["steps"] if z[0] > TURN]
    nxt = t | {
        k: s[k]
        for k in ("storage", "responseToStaff", "actualArmor", "prep", "oversight")
    }
    nxt["night"] = second | {
        "steps": prefix + suffix,
        "trace": digest([first["trace"], second["trace"], TURN, prefix, suffix]),
    }
    if "song" in s:
        require(
            s["song"]["start"] == t["song"]["start"]
            and s["song"]["plan"] == t["song"]["plan"]
            # The first clash can spend the existing gift at 20:05:06.
            # Hold events before it fixed, and keep the guide's separate roof steps.
            and all(
                not q["song"]["roll"] or q["song"]["roll"][0] >= TURN for q in (s, t)
            ),
            "changed gift",
        )
    return after | {"expedition": nxt}


def variants(size=REPEATS):
    require(1 <= size <= REPEATS, "unknown repeat count")
    group = defaultdict(list)
    for key, case, arm, look, gear, prev, packet, label, q, after in guest.plans():
        if look == 0 and gear == "accept":
            group[key[0], key[2], key[3]].append((case, arm, label, q, packet))
    require(
        len(group) == 32 and all(len(v) == 28 for v in group.values()),
        "incomplete roster",
    )
    full = guest.base.parent.prior.full
    cards = full.gem.earlier.party()
    for key, q, prior in full.ward.starts(cards):
        seed, no, g, plan = key
        if not 1 <= no <= size:
            continue
        opening = full.opening(key, q, prior, cards)
        done = {}
        for case, arm, prev, original, call in group[seed, g, plan]:
            ac = original["expedition"]["actualArmor"]
            role = arm.split("-")[0]
            if (role, ac) not in done:
                done[role, ac] = full.route(
                    key, q, opening, role, cards, leather=ac == 15
                )
            h, v, step, request = done[role, ac]
            next_case = splice(original, request)
            label = guest.base.parent.tag(
                plan, "relief" in next_case["expedition"], arm == "ward"
            )
            yield (
                key,
                case,
                arm,
                prev,
                original,
                call,
                label,
                next_case,
                (opening, h, v, step),
            )


def tag(label):
    return "attendagain-" + label.split("-", 1)[1]


def execute(root, n, size):
    plans = defaultdict(list)
    for key, case, arm, prev, orig, call, label, x, _ in variants(size):
        plans[label].append(x)
    for label, batch in sorted(plans.items()):
        folder = guest.build(root, label)
        require(len(batch) == len({digest(q) for q in batch}), "repeated case")
        guest.base.museum_credit.execute(
            root, n, folder, tag(label), guest.driver(label), batch
        )


if __name__ == "__main__":
    execute(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
