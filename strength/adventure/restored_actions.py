"""Enable already bound hero actions through the broad roster runners without double registration."""

import sys
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import choice_battle as fights
from strength.adventure import roles_loadout as forms
from strength.adventure import secure_features as abilities
from strength.adventure import volunteer_rescue as rescue
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import second_mission as site
else:
    import second_mission as site

pilot = site.pilot
old = fights.Clash
encounter = rescue.talk.Mind
CURRENT = forms.choose
EXISTING = abilities.deception
PROBE = ("unchanged", "eligible")
TRACK = (
    "wolf",
    "tundra",
    "buffer",
    "claw",
    "attune",
    "elementStrike",
    "touchDeath",
    "mastery",
    "agile",
    "deft",
    "ray",
    "insight",
    "read",
    "help",
    "assisted",
    "blade",
    "vex",
    "homing",
    "spentPsi",
    "newSneak",
    "guided",
)


def identify(name, card):
    if name in abilities.PACKAGES:
        require(name not in forms.SUBS and name not in forms.BUILDS, "registered twice")
        return abilities.prepared(name, card)
    return CURRENT(name, card)


def local_deception(uid):
    if uid not in fights.INDEX:
        return EXISTING(uid)
    mob = fights.monster(uid)
    return int(mob.get("skill", {}).get("deception", (mob["cha"] - 10) // 2))


def signature():
    paths = [
        Path(k.__file__)
        for k in (forms, abilities, site, site.engine, fights, pilot, rescue)
    ]
    return {
        "version": 1,
        "programs": {p.name: sha(p.read_bytes()) for p in [*paths, Path(__file__)]},
        "grids": list(site.road.GRIDS),
        "activations": abilities.PACKAGES,
        "enemies": {k: digest(fights.monster(k)) for k in fights.INDEX},
    }


@contextmanager
def apply(name, hero, events):
    # Each worker is isolated. Restore the former dispatch even on a failed activation.
    class Record(abilities.Powers):
        def event(self, p, event, target=None, value=1):
            if p.i == hero and event in TRACK:
                events[event] += 1
            return super().event(p, event, target, value)

        def rolls(self):
            p = self.party[hero]
            require(
                p.form == abilities.PACKAGES[name] and p.card.school == p.form,
                "wrong assignment",
            )
            return super().rolls()

    class Pass(Record, encounter):
        pass

    class Engine(Record, old):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            # L15 is a passing shot before a new initiative. No resource
            # refresh or additional actions, just the local attack notes.
            self.facts = {}
            self.distracted = {}

    with (
        patch.object(forms, "choose", identify),
        patch.object(abilities, "deception", local_deception),
        patch.object(rescue.talk, "Mind", Pass),
        patch.object(fights, "Clash", Engine),
    ):
        yield


def run_one(cfg, j):
    deck, opt, _panels, cost = cfg[0]
    maps = cfg[1]
    case = pilot.draws()[j]
    team, slot, bags = pilot.assign(case, opt)
    result = []
    for i, (key, hands) in enumerate(deck):
        name = key[0]
        if name not in abilities.PACKAGES:
            continue
        h = pilot.choice(hands, case[0], slot)
        hero, _, bag = hands[h]
        team[slot], bags[slot] = hero, bag
        mix = pilot.forge.kits.provision(tuple(bags))
        require(
            hero.far is None or hero.far.name not in site.engine.draw.firing.FOCUS,
            "requires stance",
        )
        stage = []
        for probe in PROBE:
            trace = Counter()
            wall = []
            try:
                with apply(name, slot, trace) if probe == "eligible" else nullcontext():
                    road = pilot.attempt((j, i, h, False, "base"), cfg[0])
                    wall.append([trace.copy(), road[4]])
                    for g in site.road.GRIDS:
                        trace.clear()
                        with pilot.supply.charges():
                            paths = site.engine.scenario(
                                case,
                                i,
                                key,
                                tuple(team),
                                slot,
                                cost,
                                maps,
                                g,
                                mix,
                                survey=True,
                            )
                        wall.append([trace.copy(), paths])
            except Exception as exc:
                raise ValueError((case[0], name, probe, str(exc))) from exc
            stage.append(wall)
        result.append([i, name, h, stage])
    require(len(result) == len(abilities.PACKAGES), "incomplete selection")
    return [case[0], slot, result]


def setup(src):
    _, cfg = pilot.supply.deck(src)
    maps, check = site.engine.base.end.full.verify_geometry()
    require(not check["quarantined"], "recheck geometries")
    return cfg, maps


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(signature()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=3000,
            )
            for i in range(n)
        ]
        errors = []
        for t in run_jobs(jobs, n):
            if t.exitcode or t.error or t.timed_out:
                errors.append(t.stderr.decode()[-1153:])
                if len(errors) == 1:
                    print(errors[0], flush=True)
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        prepared = setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(run_one(prepared, j)))
