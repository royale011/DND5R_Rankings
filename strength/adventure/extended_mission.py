"""Follow the remaining L13 pairs into the colossus. No acquisition by name alone."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    arsenal_cards,
    choice_battle,
    companion_cards,
    companion_patrol,
    expedition_stock,
    readiness_panel,
    roles_trials,
    second_mission,
    shared_actions_report,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

engine = second_mission.engine
pilot = second_mission.pilot
view = readiness_panel
ROUTES = (
    (expedition_stock, ""),
    (arsenal_cards, "issued"),
    (companion_cards, "ordinary"),
)
AMMO = {
    "Dagger": 6,
    "Light Crossbow": 40,
    "Shortbow": 40,
    "Longbow": 40,
    "Javelin": 6,
    "Revolver": 50,
}
KEYS = (
    "fired",
    "close",
    "disabled",
    "loading",
    "recoil",
    "reload",
    "farMiss",
    "quick",
    "denShots",
    "mouthShots",
    "noBlade",
)


def expected():
    p = {
        v["identity"]: v["parent"]
        for v in data(view.PUBLIC / "new.csv") + data(view.D / "seats.csv")
        if v["sameRecord"] == "1"
    }
    old, _ = second_mission.candidates()
    require(len(p) == 131 and old.items() <= p.items(), "wrong earlier pairs")
    return {k: v for k, v in p.items() if k not in old}


def configuration(source):
    parents = expected()
    wanted = set(parents) | set(parents.values())
    decks = []
    fingerprints = []
    for book, arm in ROUTES:
        _, modes = book.config(source)
        deck, opt, _b, cost = modes[arm] if arm else modes
        for key, hands in deck:
            if key[0] not in wanted:
                continue
            notes = []
            for card, n, bag in hands:
                group = roles_trials.hand_group(
                    card, cost, roles_trials.choose(key[0], card)
                )
                signature = json.loads(
                    json.dumps([group, bag], default=shared_actions_report.freeze)
                )
                require(
                    card.far.name in AMMO
                    and card.close.limit == 5
                    and card.far.limit > 5,
                    "other weapon",
                )
                notes.append(
                    [n, digest(signature), card.close.name, card.far.name, card.attacks]
                )
            fingerprints.append([key[0], arm or "packed", notes])
            decks.append((key, hands, opt, cost))
    maps, decision = engine.base.end.full.verify_geometry()
    require(
        len(decks) == len(wanted) == 48
        and {v[0] for v in fingerprints} == wanted
        and set(maps) == set(second_mission.road.GRIDS)
        and not decision["quarantined"],
        "shape or grid",
    )
    return (decks, maps), fingerprints


def check_load(name, attack_already, long):
    if attack_already:
        if name == "Light Crossbow":
            return "loading"
        if name == "Revolver" and long:
            return "recoil"
    return None


@contextmanager
def costed(actor, slot, trace):
    far = actor.far.name
    gun = far == "Revolver"
    caster = bool(actor.spells or actor.kit.apply().hand.spells)
    rounds = AMMO[far]
    source = engine.FinalRoom
    old = choice_battle.Clash
    harm = Casualty.harm

    # Belongs to this life, so a fork after acquiring the piece copies
    # the already paid use and never shares it with the other plan.
    def hurt(p, damage, *, critical=False):
        if hasattr(p, "cheated") and companion_patrol.eligible(
            p.hp, damage, p.maximum, p.cheated
        ):
            p.hp = 1
            require(p.heal(13) and p.hp == 14, "invalid use")
            p.cheated = True
            return
        return harm(p, damage, critical=critical)

    class Issued(source):
        def __init__(self, *args):
            super().__init__(*args)
            p = self.party[slot]
            require(
                p.card == actor
                and p.awake
                and p.hp == p.life.maximum
                and not p.stock["surge"],
                "different hero",
            )
            p.stock["ammo"] = rounds
            p.rounds_left = 6 if gun else 0
            p.armed = actor.close.name in ("Unarmed Strike", "Brass Knuckles") or (
                far == "Dagger" and not caster
            )
            if gun:
                p.life.cheated = False

        def advantage(self, key, good=False, bad=False, faces=20):
            return super().advantage(
                key, good or (gun and key == f"window/initiative/{slot}"), bad, faces
            )

    class Field(old):
        def __init__(self, *args):
            super().__init__(*args)
            self.last_fire = None

        def advantage(self, key, good=False, bad=False, faces=20):
            if gun and key == f"init/{slot}":
                trace["quick"] += 1
                good = True
            return super().advantage(key, good, bad, faces)

        def opportunity(self, p, q):
            if p.i == slot and not p.armed:
                trace["noBlade"] += 1
                return
            return super().opportunity(p, q)

        def attack(self, p, q, key, hit, n, die, flat, kind, **kw):
            tool = kw.get("tool")
            if p.i == slot and tool:
                require(
                    tool in (actor.far, actor.close)
                    and (hit, n, die, flat)
                    == (tool.hit, tool.count, tool.faces, tool.flat),
                    "unpriced weapon",
                )
                kind = (
                    "bludgeoning"
                    if tool.name in ("Unarmed Strike", "Brass Knuckles")
                    else "piercing"
                )
            return super().attack(p, q, key, hit, n, die, flat, kind, **kw)

        def weapon(self, h, q, tool, key, *, reaction=False):
            if h.i != slot:
                return super().weapon(h, q, tool, key, reaction=reaction)
            melee = tool.limit == 5
            require(
                tool == (actor.close if melee else actor.far)
                and (not reaction or melee and h.armed),
                "impossible weapon",
            )
            d = self.dist(h, q)
            if d > tool.limit or not self.sight(h, q, tool.limit):
                return False
            if melee:
                trace["close"] += 1
                h.armed = not caster
            else:
                require(
                    self.owner == slot and key.startswith("attack/"),
                    "not an attack action",
                )
                reject = check_load(far, self.tick == self.last_fire, d > tool.reach)
                if reject:
                    trace[reject] += 1
                    return False
                if not h.stock["ammo"]:
                    trace["disabled"] += 1
                    return False
                if gun:
                    if not h.rounds_left:
                        if not h.bonus:
                            trace["disabled"] += 1
                            return False
                        h.bonus = False
                        trace["reload"] += 1
                        h.rounds_left = min(6, h.stock["ammo"])
                    h.rounds_left -= 1
                self.last_fire = self.tick
                h.armed = actor.close.name in ("Unarmed Strike", "Brass Knuckles")
                trace["fired"] += 1
                trace[self.site + "Shots"] += 1
            before = h.stock["ammo"]
            result = super().weapon(h, q, tool, key, reaction=reaction)
            require(before - h.stock["ammo"] == int(not melee), "changed payment")
            if not melee and not result:
                trace["farMiss"] += 1
            return result

    with (
        patch.object(engine, "FinalRoom", Issued),
        patch.object(choice_battle, "Clash", Field),
        patch.object(Casualty, "harm", hurt),
    ):
        yield


def one(cfg, j):
    deck, maps = cfg
    c = pilot.draws()[j]
    rows = []
    finish = engine.base.end.full.finish
    for ix, (key, hands, opt, cost) in enumerate(deck):
        team, slot, bags = pilot.assign(c, opt)
        h = pilot.choice(hands, c[0], slot)
        actor, _, bag = hands[h]
        team[slot] = actor
        bags[slot] = bag
        pack = pilot.forge.kits.provision(tuple(bags))
        results = []
        for mode in second_mission.road.GRIDS:
            readings = []
            trace = Counter()

            def end(room, slot=slot, readings=readings):
                p = room.party[slot]
                result = finish(room)
                readings.append(
                    [
                        p.stock["ammo"],
                        p.rounds_left,
                        int(getattr(p.life, "cheated", False)),
                    ]
                )
                return result

            with (
                costed(actor, slot, trace),
                patch.object(engine.base.end.full, "finish", end),
                pilot.supply.charges(),
            ):
                try:
                    attempts = engine.scenario(
                        c,
                        ix,
                        key,
                        tuple(team),
                        slot,
                        cost,
                        maps,
                        mode,
                        pack,
                        survey=True,
                    )
                except Exception as exc:
                    raise ValueError((c[0], key, h, mode)) from exc
            require(
                len(readings) == 2 and readings[0][:2] == readings[1][:2],
                "unmatched approach",
            )
            results.append([attempts, readings, [trace[k] for k in KEYS]])
        rows.append([h, pilot.pack_info(pack), results])
    return [c[0], slot, rows]


def version():
    return [
        sha(Path(__file__).read_bytes()),
        second_mission.stamp(),
        [
            sha(Path(module.__file__).read_bytes())
            for module in (
                choice_battle,
                roles_trials,
                companion_patrol,
                shared_actions_report,
                *(v[0] for v in ROUTES),
            )
        ],
        [sha((view.PUBLIC / p).read_bytes()) for p in ("new.csv", "readiness.csv")],
    ]


def generate(src, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(version()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=3600,
        )
        for i in range(n)
    ]
    errors = [
        x.stderr.decode()[-1430:]
        for x in run_jobs(jobs, n)
        if x.exitcode or x.error or x.timed_out
    ]
    require(not errors, str(errors[:1]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        generate(src, out, n)
    else:
        cfg, manifest = configuration(src)
        child = int(sys.argv[4])
        (out / f"cards{child}.txt").write_bytes(encode(manifest))
        for j in range(child, 572, n):
            (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
