"""Paired witnesses, including unresolved attempts. The counts are not final task deltas."""

from . import grid_policy as grid
from . import museum_arrival as ground
from . import museum_egress as old
from . import ruling_audit as audit
from . import ruling_batch as batch
from . import ruling_retry as retry
from . import ruling_seat as seat
from .chain_catalog import require
from .validation import encode


def fourth(get, cards, spell, drivers, bodies, cases):
    records = {}

    def add(q, tag):
        v = get(tag, q)
        e = q["expedition"]
        if e["bird"]:
            held = audit.validate(q, v, cards, drivers["study"])
        else:
            old.authentic(q, v, "attic")
            held = ground.check(q, v, cards, spell)["heldBy"]
        serial = encode({k: w for k, w in v.items() if k != "q"})
        code = bodies.setdefault(serial, len(bodies))
        role = q["subject"]
        mode = grid.MODES[int(q["alternate"])]
        row = dict(
            kind=tag,
            seat=role,
            mode=mode,
            seed=q["seed"],
            repeat=q["repeat"],
            plan=q["method"],
            option=q.get("delay", ""),
            body=code,
            stop=e["stop"],
            heldBy=held,
            receipt=v["award"]["handoff"],
            at=v["at"],
            slots=v["body"][0][3][0] if e["bird"] else None,
        )
        cases.append(row)
        group = records.setdefault((q["seed"], mode, q["repeat"]), {})
        k = role if tag == "walk" else q["delay"] if tag == "again" else tag
        require(k not in group, "duplicate branch")
        group[k] = row

    for q in seat.packets(cards, spell):
        add(q, "seat" if q["expedition"]["bird"] else "walk")
    for q in retry.requests(cards, spell):
        add(q, "delay")
    for q in retry.extensions(cards, spell):
        add(q, "again")
    require(len(records) == 2048, "lost pairing")

    def yes(r):
        return int(r["receipt"] == 75)

    for seed in sorted({k[0] for k in records}):
        for mode in grid.MODES:
            row = dict(
                seed=seed,
                mode=mode,
                pairs=batch.RUNS,
                ref=0,
                walk=0,
                flight=0,
                first=0,
                retry=0,
                strict=0,
                before=0,
                delayed=0,
                lost=0,
                heldUp=0,
                reachedAgain=0,
                press=0,
                hold=0,
                blockedByWest=0,
                pressOnly=0,
                refVsPress=0,
                holdOnly=0,
                refVsHold=0,
                normalOnly=0,
                referenceOnly=0,
                strictOnly=0,
                refVsStrict=0,
            )
            for i in range(batch.RUNS):
                r = records[seed, mode, i]
                a, b, c = r["seat"], r["Wizard"], r["Ref"]
                d = r.get("delay")
                require(a["slots"] == 1 and (not d or d["slots"] == 1), "short rest")
                if d:
                    require(
                        a["stop"] not in ("held-in-V13", "dropped-in-V13"),
                        "failed before vent",
                    )
                    row["delayed"] += 1
                    row["lost"] += int(d["stop"] == "lost-at-lip")
                    row["heldUp"] += int(d["stop"] == "second-attempt-pending")
                    row["reachedAgain"] += int(d["option"] == "retry")
                else:
                    row["before"] += int(a["stop"] in ("held-in-V13", "dropped-in-V13"))
                continued = bool(d and d["option"] == "still")
                require(
                    continued == ("press" in r) == ("hold" in r),
                    "missing late resolution",
                )
                for response in ("press", "hold"):
                    last = r[response] if continued else d or a
                    require(
                        last["slots"] == 1 and last["stop"] != "second-attempt-pending",
                        "lost rest or stopped early",
                    )
                    row[response] += yes(last)
                    row[response + "Only"] += int(yes(last) > yes(c))
                    row["refVs" + response.title()] += int(yes(last) < yes(c))
                row["blockedByWest"] += int(
                    continued and r["press"]["stop"] == "lost-at-lip"
                )
                row["ref"] += yes(c)
                row["walk"] += yes(b)
                row["flight"] += yes(a)
                row["first"] += int(not d and yes(a))
                row["retry"] += yes(d) if d else 0
                row["strict"] += yes(d or a)
                row["normalOnly"] += int(yes(a) > yes(c))
                row["referenceOnly"] += int(yes(a) < yes(c))
                row["strictOnly"] += int(yes(d or a) > yes(c))
                row["refVsStrict"] += int(yes(d or a) < yes(c))
            require(
                row["first"] + row["retry"] == row["strict"]
                and row["lost"] + row["heldUp"] + row["reachedAgain"] == row["delayed"],
                "stopped attempts",
            )
            yield row
