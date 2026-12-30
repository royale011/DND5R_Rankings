"""Carry the same optional abilities and paid resources into the militia's keep."""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import relay_march
from strength.adventure import stages_report as day
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import restored_actions as bridge
else:
    import restored_actions as bridge

pilot = bridge.pilot
play = day.play
original = play.FIRST.Delivery
COST = ("focus", "soul", "channel")
VARIANTS = ("control", "enabled")


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        bridge.signature(),
        day.metadata()["programs"],
    ]


def observe(args, name, active, prior):
    receipts = []
    hero = args[1]
    prior_rest = relay_march.Rest.rest
    debit = bridge.forms.Member.debit

    def mark(service, member):
        x = [member.stock.get(t, 0) for t in COST]
        y = prior_rest(service, member)
        if member.i == hero:
            require(
                member.i in service.targets
                and member.awake
                and not hasattr(member, "confirmed_prayer"),
                "missing or duplicate prayer",
            )
            member.confirmed_prayer = x
        return y

    def pay(p, k, n=1):
        result = debit(p, k, n)
        if p.i == hero and k in COST and hasattr(p, "after_arrival"):
            p.after_arrival[k] += n
        return result

    class Carry(bridge.abilities.Powers, original):
        def attach(self, g, departure, *a, **kw):
            old = g.party[hero]
            state = [old.stock.get(t, 0) for t in COST]
            super().attach(g, departure, *a, **kw)
            self.last_expense = Counter()
            p = self.party[hero]
            first = [p.stock.get(t, 0) for t in COST]
            rest = getattr(p, "confirmed_prayer", None)
            require(
                p.form == bridge.abilities.PACKAGES[name]
                and p.card == old.card
                and (rest is None or p.active and state == rest),
                "different carrier",
            )
            expected = state.copy()
            if rest is not None:
                if p.level("Monk") == 13:
                    expected[0] = 13
                if p.form == "Soulknife":
                    expected[1] = min(10, state[1] + 1)
                if p.form == "Conquest":
                    expected[2] = min(3, state[2] + 1)
            require(
                first == expected,
                str(("unearned refill", state, first, expected, rest)),
            )
            p.after_arrival = Counter()
            self.handoff = [
                state,
                first,
                p.active,
                self.committed.elapsed,
                int(rest is not None),
            ]
            receipts.append(self.handoff)

        def event(self, p, action, target=None, value=1):
            if hasattr(self, "last_expense") and p.i == hero and action in bridge.TRACK:
                self.last_expense[action] += 1
            return super().event(p, action, target, value)

        def play(self):
            try:
                return super().play()
            finally:
                p = self.party[hero]
                self.handoff.extend(
                    [
                        [p.stock.get(k, 0) for k in COST],
                        dict(self.last_expense),
                        int(p.hp),
                        self.tick,
                        int(hero in self.recovered),
                        [p.after_arrival[k] for k in COST],
                    ]
                )

    with (
        bridge.apply(name, hero, Counter()) if active else nullcontext(),
        patch.object(play.FIRST, "Delivery", Carry) if active else nullcontext(),
        patch.object(bridge.forms.Member, "debit", pay) if active else nullcontext(),
        patch.object(relay_march.Rest, "rest", mark) if active else nullcontext(),
        pilot.supply.charges(),
    ):
        value = play.trial(args, "prior")
    require(value[0] == prior, "unmatched road")
    t = day.assess(value[0], value[1], hero)
    if value[1]:
        day.contact(value, t, "respond")
    require(
        bool(receipts) == bool(active and t["arrived"])
        and all(t == receipts[0] for t in receipts),
        "lost arrival",
    )
    return [value, receipts[0] if receipts else []]


def group(cfg, j, early):
    deck, opt, panels, cost = cfg
    seed, who, rows = early
    c = pilot.draws()[j]
    crew, slot, bags = pilot.assign(c, opt)
    require(seed == c[0] and slot == who, "wrong crew")
    results = []
    for ix, name, h, choices in rows:
        key, hands = deck[ix]
        require(h == pilot.choice(hands, seed, slot) and name == key[0], "wrong hand")
        crew[slot], _, bags[slot] = hands[h]
        mix = pilot.forge.kits.provision(tuple(bags))
        runs = []
        for k, costs in enumerate(choices):
            lanes = []
            for g, _a, _b, record, _trace, _num in costs[0][1]:
                args = (
                    tuple(crew),
                    slot,
                    seed,
                    g,
                    key,
                    cost,
                    panels[g],
                    mix,
                    "respond",
                )
                try:
                    lanes.append([g, *observe(args, name, bool(k), record)])
                except Exception as ex:
                    raise ValueError((seed, name, g, k, str(ex))) from ex
            runs.append(lanes)
        results.append([ix, h, runs])
    return [seed, slot, results]


if __name__ == "__main__":
    src, first, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "outside"
    )
    if len(sys.argv) == 5:
        out.mkdir()
        require(
            (first / "inputs.txt").read_bytes() == encode(bridge.signature()),
            "different deployment",
        )
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    __file__,
                    str(src),
                    str(first),
                    str(out),
                    str(n),
                    str(i),
                ],
                timeout=4100,
            )
            for i in range(n)
        ]
        errors = []
        for x in run_jobs(jobs, n):
            if x.exitcode or x.error or x.timed_out:
                errors.append(x.stderr.decode()[-1102:])
                if len(errors) == 1:
                    print(errors[0], flush=True)
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        _, config = pilot.supply.deck(src)
        for j in range(int(sys.argv[5]), 572, n):
            prior = json.loads((first / f"{j}.json").read_bytes())
            (out / f"{j}.json").write_bytes(encode(group(config, j, prior)))
