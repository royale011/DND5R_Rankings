"""Optional event-level audit of changed handoffs. No selection in the original estimator."""

import json
import lzma
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import ability_outcomes as study
from strength.adventure import ability_review as source
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

test = study.trial


@contextmanager
def observe(kind, seat, rep):
    # Capture one actual battle even when the same entrance is reconstructed
    # to proceed past its first stopping point. Leave stabilization hooks intact.
    record = []
    old_address, old_damage, old_save, old_rolls = (
        kind.address,
        kind.damage,
        kind.save,
        kind.rolls,
    )

    def address(g, k):
        key = old_address(g, k)
        return f"{key}/station-repeat/{rep}" if rep and key.startswith("fort/") else key

    def opening(g):
        g.readback = []
        record.append(g.readback)
        return old_rolls(g)

    def save(g, p, stat, dc, k, **kw):
        passed = old_save(g, p, stat, dc, k, **kw)
        if p.i == seat:
            g.readback.append([g.tick, g.owner, "save", k, dc, bool(passed)])
        return passed

    def damage(g, p, value, k, kind, **kw):
        old, wind = p.hp, p.stock.get("wind", 0)
        result = old_damage(g, p, value, k, kind, **kw)
        if p.i in (seat, "rendelith"):
            g.readback.append(
                [
                    g.tick,
                    g.owner,
                    "damage",
                    p.i,
                    k,
                    old,
                    value,
                    p.hp,
                    wind,
                    p.stock.get("wind", 0),
                ]
            )
        return result

    with (
        patch.object(kind, "address", address),
        patch.object(kind, "rolls", opening),
        patch.object(kind, "save", save),
        patch.object(kind, "damage", damage),
    ):
        yield record


def capture(cfg, case, tag, arm, rep, expected):
    deck, opt, boards, cost = cfg
    crew, slot, bags = test.pilot.assign(case, opt)
    i = next(
        i for i, (key, _) in enumerate(deck) if key[0] == study.rules.CARDS[tag][0]
    )
    key, hands = deck[i]
    choice = test.pilot.choice(hands, case[0], slot)
    crew[slot], _, bags[slot] = hands[choice]
    mix = test.pilot.forge.kits.provision(tuple(bags))
    args = (
        tuple(crew),
        slot,
        case[0],
        "square",
        key,
        cost,
        boards["square"],
        mix,
        "respond",
    )
    with (
        study.rules.measure(tag, slot, arm) as book,
        observe(study.day.play.FIRST.Delivery, slot, rep) as station,
        observe(study.day.play.play.talk.Mind, slot, rep) as trail,
        test.pilot.supply.charges(),
    ):
        evidence = study.day.play.trial(args, "prior")
    require(encode(evidence) == encode(expected), "unmatched outcome")
    rooms = study.rules.consolidate(book)
    require(trail and bool(station) == ("station" in rooms), "unobserved activity")
    return [trail[0], station[0] if station else []]


def selection():
    return {
        int(x["opening"]): x["tag"]
        for x in data(source.PUBLIC / "changes.csv")
        if x["tag"] in ("muscle", "neko")
        and x["grid"] == "square"
        and x["mission"] == "road"
        and (int(x["more"]) + int(x["less"]) or x["safetyOpposes"] == "1")
    }


def extract(cfg):
    wanted = selection()
    results = []
    with (
        lzma.open(source.PUBLIC / study.OPEN) as opening,
        lzma.open(source.PUBLIC / study.FORT) as late,
    ):
        for j, case in enumerate(test.pilot.draws()):
            left, right = next(opening), next(late)
            if j not in wanted:
                continue
            tag = wanted[j]
            seed, slot, rows = json.loads(left)
            t, where, hist = json.loads(right)
            require(
                seed == case[0] == t and slot == where == case[1].index(0),
                "changed draw",
            )
            a = next(team[-1] for team in rows if team[0] == tag)
            episodes = []
            for g, arm, z, *_ in a:
                if g != "square":
                    continue
                rounds = next(
                    (
                        r
                        for k, grid, v, r in hist
                        if k == tag and grid == g and v == arm
                    ),
                    None,
                )
                episodes.append(
                    (
                        arm,
                        [[z[0], *row] for _, row, _ in rounds]
                        if rounds
                        else [z] * study.N,
                    )
                )
            (off, p), (on, q) = episodes
            switches = [
                i
                for i, (x, y) in enumerate(zip(p, q, strict=True))
                if bool(x[3]) != bool(y[3])
            ]
            # If only the withdrawal changed, inspect the originally scheduled confrontation.
            for rep in switches or [0]:
                results.append(
                    [
                        seed,
                        slot,
                        tag,
                        rep,
                        [bool(p[rep][3]), bool(q[rep][3])],
                        capture(cfg, case, tag, off, rep, p[rep]),
                        capture(cfg, case, tag, on, rep, q[rep]),
                    ]
                )
    return results


if __name__ == "__main__":
    print(encode(extract(test.bridge.setup(Path(sys.argv[1]))[0])).decode())
