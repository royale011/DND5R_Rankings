"""Witness for an action log that omits a check, using the same opening and rolls."""

from __future__ import annotations
from pathlib import Path
import sys, gzip, json, lzma
from contextlib import ExitStack
from unittest.mock import patch
from strength.adventure import roles_defence, fort_field, roles_actions
from strength.adventure.validation import digest, encode
from strength.adventure.volunteer_trios import DETAIL
from strength.adventure.volunteer_crew import METRICS
from strength.adventure.chain_catalog import require
from rotate13 import SUB, schedule, play, light_patrol, inputs_seal, patrol


def replay(root, idx=531):
    path = root / "signed13"
    active = SUB[1]
    cfg, bag, maps, cases = schedule(path)
    old = json.loads(gzip.decompress((root / f"fieldC-data/{idx}.gz").read_bytes()))
    require(digest(old["batch"]) == old["proof"], "changed opening")
    seal = inputs_seal(path)
    feeds = []
    for choice, correction in ((0, 0), (3, 0), (0, -1), (3, 1)):
        sheet, weight, pack = bag[active][choice]
        trace = []
        live = False
        interventions = []
        attempt = patrol.attempt

        def watch(*args):
            nonlocal live
            live = args[3] == "square"
            try:
                return attempt(*args)
            finally:
                live = False

        prior = roles_defence.Defence.save

        def saving(g, p, stat, dc, key, **kw):
            if not live:
                return prior(g, p, stat, dc, key, **kw)
            original = p.saves
            target = (
                p.i == 1
                and str(key) == "dance/1"
                and g.tick == 1
                and stat == 4
                and dc == 18
            )
            if target and correction:
                s = list(original)
                s[4] += correction
                interventions.append([len(trace), p.i, original[4], s[4]])
                p.saves = tuple(s)
            try:
                success = prior(g, p, stat, dc, key, **kw)
            finally:
                if target and correction:
                    p.saves = original
            trace.append([g.tick, "save", p.i, str(key), stat, dc, success])
            return success

        hurt = roles_actions.Actions.damage

        def damage(g, p, amount, source, kind, **kw):
            before = p.hp
            val = hurt(g, p, amount, source, kind, **kw)
            if live:
                trace.append([g.tick, "harm", p.i, source, kind, amount, before, p.hp])
            return val

        roll = fort_field.Field.roll

        def event(g, key, *args, **kw):
            value = roll(g, key, *args, **kw)
            if live:
                trace.append([g.tick, "roll", g.owner, key, value])
            return value

        with ExitStack() as stack:
            stack.enter_context(patch.object(patrol, "attempt", watch))
            inputs = stack.enter_context(light_patrol.lean(cfg))
            stack.enter_context(patch.object(roles_defence.Defence, "save", saving))
            stack.enter_context(patch.object(roles_actions.Actions, "damage", damage))
            stack.enter_context(patch.object(fort_field.Field, "roll", event))
            pair = {**bag, active: [(sheet, weight, pack)]}
            rows, elapsed = play(
                inputs, pair, maps, cases[idx], [active], "cleric", seal
            )
        row = rows[0]
        [frozen] = [
            t
            for t in old["batch"][2]
            if t[0] == active and t[1] == choice and t[3:5] == ["square", "station"]
        ]
        if not correction:
            require(encode(row[6:]) == encode(frozen[6:]), "changed behaviour")
        else:
            require(interventions, "missed event")
        state = dict(zip(DETAIL, row[6][1][0], strict=True))
        verdict = dict(zip(METRICS, row[6][1][1], strict=True))
        require(
            state["confirmed"].bit_count() == state["safe"]
            and state["loss"].bit_count() == state["dead"]
            and not state["confirmed"] & state["loss"]
            and state["safe"] + state["dead"] + state["open"] == 4,
            "participant status",
        )
        feeds.append(
            dict(
                card=choice,
                status=state,
                delivery=verdict["delivery"],
                interventions=interventions,
                weight=weight,
                ability=sheet.stats,
                dc=sheet.dc,
                saves=sheet.saves,
                prepared=sheet.spells,
                heroic=row[7],
                actions=digest(row[8]),
                output=row[6],
                events=trace,
            )
        )
    a, b = feeds[:2]
    for j, item in enumerate(feeds[2:]):
        opposite = feeds[1 - j]
        require(
            len(item["interventions"]) == 1
            and all(
                item[key] == opposite[key] for key in ("events", "output", "actions")
            ),
            "remaining independent branch",
        )
    require(
        a["actions"] == b["actions"] and a["output"][1][0] != b["output"][1][0],
        "not a counterexample",
    )
    start = next(i for i, (x, y) in enumerate(zip(a["events"], b["events"])) if x != y)
    changed = next(
        i
        for i, (x, y) in enumerate(zip(a["events"], b["events"]))
        if x != y and (x[:-2] != y[:-2] or x[-1] != y[-1])
    )
    return dict(
        index=idx,
        source=old["proof"],
        case=cases[idx],
        first=start,
        shift=changed,
        cards=feeds,
        rankEligible=False,
    )


if __name__ == "__main__":
    body = replay(Path(sys.argv[1]))
    print(body["first"], body["shift"])
    for q in body["cards"]:
        print(
            q["card"],
            q["weight"],
            q["interventions"],
            {k: q["status"][k] for k in ("safe", "dead", "open")},
            len(q["events"]),
            q["events"][max(0, body["first"] - 2) : body["first"] + 3],
            q["events"][body["shift"]],
        )
    Path(sys.argv[2]).write_bytes(lzma.compress(encode(body), preset=2))
