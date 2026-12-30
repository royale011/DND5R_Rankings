"""Freeze the paid rehearsal through 20:05. Repeat only the actual interception and delivery."""

from . import artwing_batch as batch
from . import artwing_support as support
from .chain_catalog import require
from .validation import digest


def cases(openings, lookup):
    cards = batch.parent.prior.full.gem.earlier.party()
    group = {}
    for kind, key, case, arm, label, prior, q in support.cases(openings, lookup):
        if kind != "die":
            continue
        v = lookup(label, q, extra=True)
        if v["route"]["why"] != "route observation":
            continue
        seed, _, mode, _ = key
        group.setdefault((seed, mode), []).append((key, case, arm, label, q))
    ref = batch.parent.prior.full
    for k, x, s in ref.ward.starts(cards):
        seed, n, mode, plan = k
        if plan != "none" or not 1 <= n <= 8 or (seed, mode) not in group:
            continue
        first = ref.opening(k, x, s, cards)
        history = {}
        for old, case, arm, label, q in group[seed, mode]:
            origin = q["expedition"]
            ac = origin["actualArmor"]
            role = arm.split("-")[0]
            if (role, ac) not in history:
                history[role, ac] = ref.route(
                    k, x, first, role, cards, leather=ac == 15
                )
            h, v, r, unbound = history[role, ac]
            later = unbound["expedition"]
            require(
                "song" not in later
                and all(
                    origin["prep"][i] == later["prep"][i]
                    for i in origin["prep"]
                    if i not in ("at", "actions")
                ),
                "swapped guide",
            )
            segment = later | {
                i: origin[i]
                for i in (
                    "song",
                    "storage",
                    "actualArmor",
                    "responseToStaff",
                    "encourage",
                    "prep",
                )
            }
            # 20:05:06 is fixed. Never borrow a quicker setup or a re-tied rope.
            a, b = origin["night"], later["night"]
            launch = 7506
            firstPart = [z for z in a["steps"] if z[0] <= launch]
            altPart = [z for z in b["steps"] if z[0] <= launch]
            require(
                firstPart[-1][1:]
                == altPart[-1][1:]
                == [origin["prep"]["agent"], "move", "street"]
                and a["line"] == b["line"]
                and all(z[1] == origin["prep"]["agent"] for z in firstPart + altPart),
                "different staging endpoint",
            )
            remaining = [z for z in b["steps"] if z[0] > launch]
            segment["night"] = b | {
                "steps": firstPart + remaining,
                "trace": digest([a["trace"], b["trace"], launch, firstPart, remaining]),
            }
            name = batch.parent.tag("grasp", "relief" in later, arm == "ward")
            yield (
                k,
                case,
                arm,
                label,
                q,
                name,
                unbound | {"expedition": segment},
                first,
                h,
                v,
                r,
            )


def help_tag(label):
    return label.replace("bay-", "replies-")


def rerun_tag(label):
    return label.replace("bay-", "after-")
