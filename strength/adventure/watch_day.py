"""The same road, the same company, then the station with the resources actually left."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import watch_carry as crossing
from . import watch_join as join
from . import watch_panels as panels
from . import watch_teams as teams
from . import watch_track as track
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .pyarados import TRAIL
from .station_trials import dispatch
from .watch_recovery import Care, March
from .watch_signal import observe
from .watch_trail import Ambush

BATCHES = (408937, 408953)
PROBES = ("raw", "treat", "prayer", "spareDice", "fresh", "high")
EVENTS = (
    "trail",
    "trailWindow",
    "fighting",
    "dance",
    "danceFoe",
    "danceTeam",
    "wounds",
    "militia",
    "lostMilitia",
    "party",
    "dead",
    "selfDead",
    "pending",
    "down",
    "selfUp",
    "spent",
    "exhaustedAmmo",
    "split",
    "noWalker",
    "noWalk",
    "continued",
)
AT_STATION = (
    "court",
    "roof",
    "opened",
    "clear",
    "dead",
    "stable",
    "dying",
    "window",
    "fired",
    "stun",
    "feet",
    "norUp",
    "heals",
    "slots",
    "arrival",
    "earlyFly",
    "confirmed",
    "hpBefore",
    "prayer",
    "focus",
    "surge",
    "pact",
    "spentDice",
    "restoredHP",
    "wind",
    "lay",
    "careSlots",
    "delay",
    "metabolism",
)


def junction(game, hero):
    require(game.finished, "ambush still under way")
    r = Counter(
        trail=int(game.finished == "cleared"),
        trailWindow=int(game.finished == "window"),
        fighting=game.record["fighting"],
        dance=game.record["dance"],
        danceFoe=game.record["danceFoe"],
        danceTeam=game.record["danceTeam"],
        wounds=sum(t.life.maximum - t.hp for t in game.team),
        militia=sum(t.hp > 0 for t in game.men),
        lostMilitia=sum(t.life.dead for t in game.men),
        party=sum(t.hp > 0 for t in game.team),
        dead=sum(t.life.dead for t in game.team),
        selfDead=int(game.team[hero].life.dead),
        pending=sum(t.life.dying for t in game.team),
        down=sum(t.life.stable for t in game.team),
        selfUp=int(game.team[hero].hp > 0),
        spent=sum(len(t.used) for t in game.team),
        exhaustedAmmo=sum(t.card.far is not None and t.stock["ammo"] == 0 for t in game.team),
    )
    require(r["party"] + r["dead"] + r["pending"] + r["down"] == 4, "missing adventurer")
    if not r["trail"]:
        return r, None
    if not any(t.awake for t in game.team):
        r["noWalker"] = 1
        return r, None
    if not all(t.awake for t in game.team):
        r["split"] = 1
        return r, None
    travel = crossing.regroup(game)
    if travel is None:
        r["noWalk"] = 1
        return r, None
    r["continued"] = 1
    return r, travel


def arrival(game, crew, mode, panel, seed, travel, arm, *, trace=False, station=March):
    require(arm in PROBES and game.finished == "cleared" and type(travel) is int and travel >= 0, "no entry")
    fresh = arm == "fresh"
    care = Care([crossing.carry(t) for t in game.team], seed, reserve_hd=arm != "spareDice")
    require(
        all(crossing.ledger(q) == crossing.ledger(p) for q, p in zip(game.team, care.crew, strict=True)),
        "replenished in transit",
    )
    care.apply("prayer" if arm == "high" else arm)
    route = observe(
        seed, "mountain" if arm == "high" else "hill", progress=70, turns=game.tick + travel + care.rounds
    )
    f = station(crew, seed, mode, panel, route, metabolism=not fresh, trace=trace)
    if not fresh:
        f.party = care.crew
    f.station.trail_alive = frozenset(TRAIL[i] for i, t in enumerate(game.men) if t.hp or t.life.stable)
    f.station.trail_dead = frozenset(TRAIL[i] for i, t in enumerate(game.men) if t.life.dead)
    require(len(f.station.trail_alive | f.station.trail_dead) == 3, "unknown patrol")
    f.commit()
    if not fresh:
        for p, prior in zip(f.party, game.team, strict=True):
            if prior.focus and prior.focus[0] == "Spirit Guardians":
                duration = prior.focus[3] - f.committed.elapsed
                if duration > 0:
                    p.focus = ("Spirit Guardians", prior.focus[1], (), f.start + duration)
    return f, care


def advance(g, crew, hero, seed, mode, panel, travel, arm, trace=False):
    f, care = arrival(g, crew, mode, panel, seed, travel, arm, trace=trace)
    before = sum(len(t.used) for t in f.party)
    hp = sum(t.hp for t in f.party)
    v = f.metrics(hero)
    counted = Counter({k: v[k] for k in AT_STATION if k in v})
    counted.update(care.count)
    counted["slots"] = v["slots"] - before
    counted["delay"] = care.rounds
    counted["hpBefore"] = hp
    counted["metabolism"] = len(f.recovered)
    counted["arrival"] = f.committed.elapsed
    counted["earlyFly"] = int(f.roofAt is not None and f.committed.elapsed + f.roofAt - f.start < 100)
    counted["confirmed"] = int(v["opened"] and not counted["earlyFly"])
    require(counted["slots"] >= 0, "negative slot use")
    return [counted[k] for k in AT_STATION], f


def case(crew, hero, seed, mode, panel, *, rocks=True, trade=False, trace=False):
    g = Ambush(crew, seed, mode, panel, rocks=rocks, trade=trade, trace=trace)
    g.play()
    row, travel = junction(g, hero)
    test = []
    if travel is not None:
        for arm in PROBES:
            # Exact identity when the branch cannot change state.
            if arm == "prayer" and not any(t.level("Cleric") and t.awake for t in g.team):
                test.append(test[1])
                continue
            if arm == "spareDice" and (
                not any(t.name == "Ref" for t in g.team) or not test[2][AT_STATION.index("prayer")]
            ):
                test.append(test[2])
                continue
            test.append(advance(g, crew, hero, seed, mode, panel, travel, arm, trace)[0])
    return [row[k] for k in EVENTS], test


def schedule(batch):
    require(batch in BATCHES, "wrong road batch")
    larger = panels.cycle(teams.TRIOS, batch, "trios")
    for j, full in enumerate(larger):
        if j % 24 == 0:
            seats = panels.cycle(teams.POSITIONS, batch, f"seat/{j}")
        if j % 26 == 0:
            small = panels.cycle(panels.REDUCED, batch, f"small/{j}")
        yield (
            10000 * batch + j,
            seats[j % 24],
            {"all": full, "balanced": small[j % 26], "A": teams.ORIGINAL[0], "B": teams.ORIGINAL[1]},
        )


def one(seed, order, groups, maps, choices):
    data = {}
    for label, trio in groups.items():
        for mode, panel in maps.items():
            rows = []
            for who in teams.OPTIONS:
                crew, hero = teams.arrange(trio, who, choices, seed, order)
                try:
                    rows.append(case(crew, hero, seed, mode, panel))
                except Exception as exc:
                    raise ValueError((seed, mode, trio, who, order)) from exc
            data[label + "/" + mode] = rows
    return seed, order, groups, data


def fields():
    panels, selection = join.fields()
    _, road = track.verify()
    quarantine = {**selection["quarantined"], **road["quarantined"]}
    require("alternating" not in quarantine, "no verified comparison")
    return {m: v for m, v in panels.items() if m not in quarantine}, {
        "primary": "alternating" if quarantine else "square",
        "quarantined": quarantine,
    }


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = load(paths, SIGNATURE)
    choices = teams.choices(cards)
    maps, _ = fields()
    plans = [plan for batch in BATCHES for plan in schedule(batch)]
    values = [one(*plan, maps, choices) for plan in plans[i::n]]
    (out / f"{i}.json").write_text(json.dumps(values), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("watch_day", sys.argv[1:-1], int(sys.argv[-1]))
