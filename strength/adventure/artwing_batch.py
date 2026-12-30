"""A new schedule has to actually land the actor before earlier vault outcomes can be reused."""

import sys
from pathlib import Path

from . import bayvisit_batch as parent
from . import artwing_edition as ed
from . import museum_credit
from .validation import digest

REPLIES = ("redirect", "appeal", "watch")


def cases():
    cards = parent.prior.full.gem.earlier.party()
    for key, q, prior in parent.prior.ward.starts(cards):
        _seed, n, _mode, plan = key
        if n:
            continue
        start = parent.prior.full.opening(key, q, prior, cards)
        routes = {}
        for case, visit in parent.timing.CASES.items():
            if not visit:
                continue
            for arm, method in parent.PROBES.items():
                kind, priorAC, found = parent.timing.predict(method, visit)
                if kind not in ("blocked", "contact"):
                    continue
                replies = (
                    REPLIES
                    if found and found < 7194
                    else ("watch",)
                    if kind == "blocked"
                    else ("late",)
                )
                role = arm.split("-")[0]

                def route(ac, role=role, cache=routes, key=key, q=q, start=start):
                    if (role, ac) not in cache:
                        cache[role, ac] = parent.prior.full.route(
                            key, q, start, role, cards, leather=ac == 15
                        )
                    return cache[role, ac]

                def generate(ac, route=route, method=method, visit=visit, plan=plan):
                    h, v, r, packet = route(ac)
                    wrapped = ed.prior.packet(
                        packet, method, visit.packet(), visit.report()
                    )
                    label = parent.tag(
                        plan, "relief" in wrapped["expedition"], method == "spell"
                    )
                    return label, wrapped, h, v, r

                prev, source, *_ = generate(priorAC)
                for answer in replies:
                    ac = (
                        15
                        if method in ("exchange", "cache")
                        and answer in ("redirect", "appeal")
                        else priorAC
                    )
                    label, x, h, v, r = generate(ac)
                    packet = x | {
                        "expedition": x["expedition"] | {"responseToStaff": answer}
                    }
                    yield (
                        key,
                        case,
                        arm,
                        method,
                        answer,
                        prev,
                        digest(source),
                        label,
                        packet,
                        start,
                        h,
                        v,
                        r,
                    )


def tag(t):
    return t.replace("bay-", "visitor-")


def run(folder, n, probe=False):
    parent.prior.full.gem.earlier.prepare(folder, n)
    items = {}
    for key, case, arm, method, answer, prev, source, label, q, *_ in cases():
        if probe and (key[0] != 29122310 or key[2] != "square"):
            continue
        items.setdefault(label, {})[digest(q)] = q
    for label, choices in sorted(items.items()):
        code = ed.build(folder, label)
        museum_credit.execute(
            folder, n, code, tag(label), ed.driver(label), list(choices.values())
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
