"""Choose approach and point-blank shooting before contact. Separate weapon use from positioning."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import choice_battle
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import reach_replay as control
else:
    import reach_replay as control

mission = control.mission
base = "base:Gunslinger/ValdaGunslinger"
pistol = "Gunslinger/Pistolero/ValdaPlayerPack2"
# Disabling a feature at fixed behavior is a diagnostic, not the predicted choice.
PLANS = (
    (base, "knife"),
    (base, "fire"),
    (pistol, "knife"),
    (pistol, "fire"),
    (pistol, "trained"),
)
KEYS = (
    "shots",
    "pointBlank",
    "knife",
    "trained",
    "heroTargets",
    "allyTargets",
    "heroHits",
    "allyHits",
    "heroHarm",
    "allyHarm",
    "turns",
    "otherTurns",
    "far",
)


@contextmanager
def options(slot, which, log):
    source = choice_battle.Clash

    class Room(source):
        def player_turn(self, p):
            if p.awake:
                log["turns" if p.i == slot else "otherTurns"] += 1
            return super().player_turn(p)

        def strike(self, p, key):
            if (
                p.i == slot
                and which != "knife"
                and p.stock["ammo"]
                and (p.rounds_left or p.bonus)
            ):
                targets = self.order_targets(p)
                if targets and self.sight(p, targets[0], 5):
                    self.weapon(p, targets[0], p.card.far, key)
                    return True
            return super().strike(p, key)

        def close_training(self, p, weapon):
            if (
                p.i == slot
                and which == "trained"
                and weapon == p.card.far
                and getattr(self, "addressing", False)
            ):
                require(p.card.school == "Pistolero", "missing training")
                if any(f.awake and self.sight(f, p, 5) for f in self.live()):
                    log["trained"] += 1
                return True
            return False

        def attack(self, p, q, key, *a, **kw):
            if p.i == slot and kw.get("tool") is not None:
                gun = kw["tool"] == p.card.far
                d = self.dist(p, q)
                log["shots" if gun else "knife"] += 1
                log["far"] += int(gun and d > p.card.far.reach)
                log["pointBlank"] += int(gun and d <= 5)
                previous = getattr(self, "addressing", False)
                self.addressing = gun and d <= p.card.far.reach
                try:
                    return super().attack(p, q, key, *a, **kw)
                finally:
                    self.addressing = previous
            if p.i in self.enemy and q.i in range(4):
                label = "hero" if q.i == slot else "ally"
                log[label + "Targets"] += 1
                hit = super().attack(p, q, key, *a, **kw)
                log[label + "Hits"] += int(bool(hit))
                return hit
            return super().attack(p, q, key, *a, **kw)

        def damage(self, p, amount, source, kind, **kw):
            hp = p.hp
            result = super().damage(p, amount, source, kind, **kw)
            if p.i in range(4):
                log["heroHarm" if p.i == slot else "allyHarm"] += max(0, hp - p.hp)
            return result

    with (
        patch.object(choice_battle, "Clash", Room),
        control.book.close_quarters(Room, Room.close_training),
    ):
        yield


def one(settings, j):
    (deck, opt, boards, cost), _gear, maps = settings
    c = control.pilot.draws()[j]
    seed = c[0]
    party, slot, bags = control.pilot.assign(c, opt)
    rows = []
    for name, policy in PLANS:
        key, hands = next((k, h) for k, h in deck if k[0] == name)
        require(len(hands) == 1, "different growth")
        leader, _, bags[slot] = hands[0]
        party[slot] = leader
        mix = control.pilot.forge.kits.provision(tuple(bags))
        signature = mission.roles_trials.hand_group(
            leader, cost, mission.roles_trials.choose(name, leader)
        )
        kit = digest(
            json.loads(
                json.dumps(
                    [signature, bags[slot]],
                    default=mission.shared_actions_report.freeze,
                )
            )
        )
        result = []
        for grid in mission.second_mission.road.GRIDS:
            args = (
                tuple(party),
                slot,
                seed,
                grid,
                key,
                cost,
                boards[grid],
                mix,
                "respond",
            )
            for style in control.VIEWS:
                trace = Counter()
                moves = Counter()
                with (
                    control.pilot.supply.charges(),
                    control.stance(slot, leader, style, moves),
                    options(slot, policy, trace),
                ):
                    bank = control.vault(args, leader, mix, maps)
                result.append(
                    [bank, [trace[k] for k in KEYS], [moves[k] for k in control.CHECKS]]
                )
        rows.append([kit, result])
    return [seed, slot, rows]


def stamp():
    return [
        control.stamp(),
        sha(Path(__file__).read_bytes()),
        mission.companion_cards.origins()["close"],
    ]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=3800,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1730:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.error or x.timed_out
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = control.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
