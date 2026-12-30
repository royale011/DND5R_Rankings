"""Blind execution finishes before comparison. No winning plan is selected for a team."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from inspect_plans import ensure
from source import GRIDS, inputs, project
from witness import settlement

from strength.adventure import exit_masks, volunteer_outcomes
from strength.adventure import volunteer_exit as prev
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

# These describe whether a named strategy ran, not what the characters did.
META = {"assigned", "exchange", "holdFast", "who"}


def physical(receipt):
    scores, *tail = receipt
    return [
        [v for name, v in zip(prev.OUTPUT, scores, strict=True) if name not in META],
        *tail,
    ]


def paid(view, triple, receipt, seat):
    keeper, first, expense = triple
    scores, masks, deal, casts, end, ledger = receipt
    z = volunteer_outcomes.valid(scores)
    state = exit_masks.verify(masks, seat, z)
    require(
        deal
        == [
            view["at"],
            view["at"] + expense,
            view["key"],
            keeper,
            [first] + [i for i in view["base"] if i != first],
        ]
        and deal[1] <= end,
        "plan was not followed",
    )
    settlement(view["at"], end, view, casts, z["totalSlots"], ledger)
    actor, rank = view["payer"]
    require(
        [e for e in casts if e[2] == "Dispel Magic"]
        == ([[deal[1], actor, "Dispel Magic", rank]] if rank else []),
        "different reserved cast",
    )
    require(
        sum(n == "Teleport" for _, _, n, _ in casts) == z["paid"], "transport payment"
    )
    require(
        not z["delivered"] or (masks[4] & (1 << (z["secondHeld"] - 1))) or z["arrived"],
        "key not delivered",
    )
    return dict(
        delivered=z["delivered"],
        acquired=z["acquired"],
        third=z["pieceOut"],
        missing=z["missingSecond"],
        dead=z["dead"],
        safe=state["selfSafe"] + state["friends"],
        open=state["open"],
        unresolved=int(not z["delivered"] and z["dead"] < 4),
        slots=z["totalSlots"],
    )


def verify(archive, planning, folder, out):
    chosen = json.loads((planning / "requests.json").read_bytes())
    verified = json.loads((planning / "coverage.json").read_bytes())
    stamp = json.loads((folder / "paid.json").read_bytes())
    require(
        stamp["selection"] == verified["scenes"] == digest(chosen)
        and not stamp["eligible"],
        "changed selection",
    )
    ids = {j: (i, plans) for j, i, plans in chosen}
    lines = dict(stamp["receipts"])
    require(
        len(ids) == len(lines) == len(chosen) == len(stamp["receipts"])
        and set(ids) == set(lines),
        "missing trial",
    )
    stats = defaultdict(Counter)
    time = Counter()
    reports = []
    for j, case, rows in inputs(archive):
        if j not in lines:
            continue
        raw = json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))
        i, picks = ids[j]
        require(
            digest(raw) == lines.pop(j) and raw[:2] == [j, i] and raw[3] == case,
            "foreign observation",
        )
        roles = {}
        for a, g, num, h, _, locked, v, paths in rows:
            if i != a:
                continue
            entrance, token, results = raw[4 + GRIDS.index(g)]
            require(
                entrance == h and token == locked and v and raw[2] == num,
                "changed origin",
            )
            requested = picks[g][0]
            require([r[0] for r in results] == requested, "pruned after generation")
            ensure(project(v, g), requested)
            old = {}
            for label, receipt in paths.items():
                from_, to_, _, person, order = receipt[2]
                triple = person, order[0], to_ - from_
                target = physical(receipt)
                require(target == old.setdefault(triple, target), "same plan diverged")
            observed = {}
            details = []
            counts = Counter(scenes=1)
            for plan, receipt, ns in results:
                slot = tuple(plan)
                require(slot not in observed, "repeated work")
                kind = "prior" if slot in old else "new"
                if kind == "prior":
                    require(
                        physical(receipt) == old[slot], ("changed route", j, i, g, plan)
                    )
                values = paid(v, plan, receipt, case[1].index(0))
                time[kind + "NS"] += ns
                counts[kind] += 1
                for k, n in values.items():
                    counts[kind + "." + k] += n
                observed[slot] = values["delivered"]
                details.append(
                    [
                        plan,
                        kind,
                        values,
                        digest(physical(receipt)),
                        receipt[0][17:19],
                        receipt[1],
                    ]
                )
            require(old.keys() <= observed.keys(), "prior plan absent")
            claimed = {k[0] for k in old}
            wins = {k for k, vv in observed.items() if vv}
            outsiders = wins - old.keys()
            counts["priorSize" + str(len(old))] = 1
            counts["priorAny"] = int(bool(wins & old.keys()))
            counts["moreAny"] = int(bool(outsiders))
            counts["availableExtra"] = int(bool(outsiders and not wins & old.keys()))
            counts["oldOnly"] = int(bool(wins and not outsiders))
            counts["outsideLoss"] = int(
                bool(
                    wins & old.keys()
                    and any(not vv and k not in old for k, vv in observed.items())
                )
            )
            counts["sameOnly"] = int(bool(wins) and all(a == b for a, b, _ in wins))
            counts["splitOnly"] = int(bool(wins) and all(a != b for a, b, _ in wins))
            # A pair of assignments exclusive of all one-role neighbours.
            s = v["base"][0]
            counts["jointOnly"] = int(
                bool(wins) and all(s not in (a, b) for a, b, _ in wins)
            )
            counts["newJointOnly"] = int(
                counts["availableExtra"] and counts["jointOnly"]
            )
            counts["noConfirmation"] = int(not wins)
            require(all(a in range(4) for a in claimed), "unknown volunteer")
            for w in (str(j // 286), "both"):
                stats[g, w].update(counts)
            roles[g] = dict(
                owner=v["key"],
                crew=[
                    [who[0], card[0], card[2]]
                    for who, card in zip(v["resources"], v["view"], strict=True)
                ],
                order=v["base"],
                priorActors=sorted(claimed),
                status=counts,
                choices=details,
            )
        require(set(roles) == set(GRIDS), "missing comparison")
        reports.append([j, i, raw[2], case[2], roles])
    require(not lines, "missing opening")
    summary = dict(
        eligible=False,
        coverage=digest(verified),
        selection=digest(chosen),
        checked=digest(reports),
        counts=[[g, b, v] for (g, b), v in sorted(stats.items())],
    )
    out.mkdir()
    body = encode(reports)
    (out / "cases.json.gz").write_bytes(gzip.compress(body, compresslevel=6, mtime=0))
    require(gzip.decompress((out / "cases.json.gz").read_bytes()) == body, "output")
    (out / "trial.json").write_bytes(encode(summary))
    (out / "cost.json").write_bytes(encode(dict(stamp["stats"], **time)))
    print(len(reports), summary["checked"], dict(time))


if __name__ == "__main__":
    verify(*(Path(x) for x in sys.argv[1:]))
