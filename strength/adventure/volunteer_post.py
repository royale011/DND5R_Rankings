"""Same paid openings. Resume the garrison from the last recorded initiative slot."""

from collections import Counter
from copy import deepcopy
from unittest.mock import patch

from strength.adventure import choice_station as post
from strength.adventure import lane_trios as tr
from strength.adventure import patrol_return
from strength.adventure import secure_portal as portal
from strength.adventure import sortie_snapshot as snapshot
from strength.adventure import sortie_trials as trial
from strength.adventure import timely_trials as start
from strength.adventure.chain_catalog import require
from strength.adventure.station_hall import Battle


def recover(party, hero, seed, mode, board, cost, expected, forms=None):
    shots = Battle.answer
    land = portal.Retreat.landing
    frame = portal.frame
    records = []
    reach = post.Delivery.attach
    arrival = {}

    def remember(f, *args):
        reach(f, *args)
        for p in f.party[:4]:
            if p.active and p.awake:
                arrival[p.i] = next(
                    (
                        pt
                        for pt in ((-1, -4), (1, -5), (0, -6), p.pos)
                        if pt[1] < 0
                        and pt in f.floor
                        and f.sight_at(p.pos, 1, pt, 1, 500)
                    ),
                    None,
                )

    def count(room, i, *args):
        if not hasattr(room, "shots"):
            room.shots = Counter()
        before = room.bolts
        result = shots(room, i, *args)
        room.shots[i] += room.bolts - before
        return result

    def arrived(g):
        saved = deepcopy(g)
        ret = land(g)
        require(
            ret == "home" and saved.committed_trip and saved.owner in saved.passengers,
            "unpaid flight",
        )
        records.append((saved, g))
        return ret

    def capture(f, g, arrived=False):
        if f is not None and not arrived:
            records.append((f, None))
        return frame(f, g, arrived)

    with (
        patch.object(post.Delivery, "attach", remember),
        patch.object(portal.Retreat, "landing", arrived),
        patch.object(portal, "frame", capture),
        patch.object(Battle, "answer", count),
    ):
        game, route = start.path(
            party, forms or [""] * 4, hero, seed, mode, board, cost, False
        )
        out = post.finish(game, party, hero, seed, board, route, "ordinary")
    require(
        len(records) == 1 and out["arrived"] == 1 and not out["delivery"],
        "invalid continuation",
    )
    require(
        (
            out["safe"],
            out["dead"],
            out["slots"],
            out["courier"],
            out["home"],
            out["clear"],
        )
        == tuple(
            expected[k]
            for k in ("confirmed", "loss", "slots", "departed", "home", "clear")
        ),
        "different past",
    )
    ((g, home),) = records
    if not hasattr(g.room, "shots"):
        g.room.shots = Counter()
    require(
        g.keeper == route.courier == out["courier"] - 1
        and sum(g.room.shots.values()) == g.room.bolts,
        "invalid holder or shots",
    )
    g.courier = g.keeper
    g.recalled = arrival
    summary = {
        "safe": out["safe"],
        "dead": out["dead"],
        "laterScroll": out["spentScroll"],
        "laterSlot": out["slot"],
    }
    prior = [summary.get(k) for k in trial.bank.fight.FIELDS]
    return snapshot.Split(
        g, home, patrol_return.landing(home) if home else {}, snapshot.mark(g), prior
    )


def continue_trial(split):
    # A returning crew knows the designated fork. A direct landing requires
    # a visible landmark at departure and remains a separate comparison.
    options = {"wait": None}
    if split.evacuated and split.data["available"]:
        options.update(fork=False, gate=True)
    outcomes = {}
    for tag, direct in options.items():
        if direct is None:
            g = trial.clock.continue_field(split)
            g.battle_end = g.tick
            trial.return_trip.after_clear(g)
            v = None
            complete = (
                trial.return_trip.delivered(g, trial.return_trip.keeper(split))
                if not split.evacuated
                else 0
            )
        else:
            trip = trial.return_trip
            operator, _ = trip.choose(split)
            if direct and trip.destination(split, operator) is None:
                prior = split.field.recalled.get(operator)
                if prior is None:
                    outcomes[tag] = {"unseen": operator}
                    continue

                def remember_target(record, actor, operator=operator, prior=prior):
                    require(
                        record is split
                        and actor == operator
                        and prior == record.field.recalled[actor],
                        "unseen destination",
                    )
                    return prior

                with patch.object(trip, "destination", remember_target):
                    g, v, complete = trip.run(split, direct=True)
                require(v.payment.target == prior, "different return")
            else:
                g, v, complete = trip.run(split, direct=direct)
            require(v.payment is not None, "unavailable return")
        stamp = trial.tally(g, split, v, complete)
        require(snapshot.mark(split.field) == split.origin, "changed past")
        outcomes[tag] = stamp
    return outcomes


def play(crew, hero, seed, mode, board, cost, expected, forms=None):
    with tr.policy("space", seed, Counter()):
        split = recover(crew, hero, seed, mode, board, cost, expected, forms)
        if split.field.finished == "cleared" and not split.evacuated:
            return [split.origin, "cleared", {}]
        control = continue_trial(split)
        return [
            split.origin,
            "home" if split.evacuated else split.field.finished,
            control,
        ]
