"""Road-only activation controls. A pre-summoned spirit stays behind at the staging area."""

import sys
from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from strength.adventure import opening_review as prior
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

DRUID = "Druid/Circle of Wildfire/TCE"
MIND = prior.probe.forge.day.AIR
ARMS = (
    "plain",
    "trace",
    "cauterize",
    "bond",
    "both",
    "expired",
    "early-fast",
    "second-use",
)
COLUMNS = (
    "paid",
    "actions",
    "remaining",
    "duration",
    "heals",
    "extra",
    "actual",
    "wakes",
    "flat",
    "fire",
    "summonEnd",
    "fallen",
    "entries",
    "trigger",
    "healing",
    "burn",
    "flameDamage",
    "flameHeal",
    "valid",
    "clock",
)
HOUR = 600
# A party can plan to protect the final two miles of a known five-mile
# approach. It does not know where the encounter lies when it decides.
WALK = 264
MAX = 3


@lru_cache(None)
def sources():
    feats = {
        n: read("class/class-druid.json", f"/subclassFeature/{n}")
        for n in (31, 32, 33, 34)
    }
    rows = read("class/class-druid.json", "/class/1/classTableGroups/0")
    spirit = read("bestiary/bestiary-tce.json", "/monster/19")
    require(
        all(x["source"] == "TCE" for x in feats.values())
        and [v["level"] for v in feats.values()] == [2, 6, 10, 14]
        and "one use" in str(feats[31])
        and "1 hour" in str(feats[31])
        and "one damage or healing roll" in str(feats[32])
        and "within 30 feet" in str(feats[33])
        and "proficiency bonus" in str(feats[33])
        and spirit["name"] == "Wildfire Spirit"
        and rows["colLabels"][0] == "Wild Shape"
        and rows["rows"][12][0] == MAX,
        "source changed",
    )
    prefix = "/adventureData/0/data/4/entries/"
    mission = [
        read("adventure/adventure-aud.json", prefix + p)
        for p in (
            "7/entries/4/items/1/entry",
            "7/entries/6/items/3/entry",
            "8/entries/3/entries/0",
        )
    ]
    speeds = read(
        "book/book-xphb.json",
        "/bookData/0/data/1/entries/15/entries/6/entries/3/entries/1/rows",
    )
    require(
        "five miles south" in mission[0]
        and "significant threats near the base" in mission[1]
        and "half mile" in mission[2]
        and [v[1] for v in speeds] == ["400 feet", "300 feet", "200 feet"]
        and [v[2] for v in speeds] == ["4 miles", "3 miles", "2 miles"],
        "approach changed",
    )
    return digest([feats, spirit, rows, mission, speeds])


def travel(start):
    require(start in ("fork", "near"), "unknown stage")
    halves = 9 if start == "fork" else 3
    return [
        (start, tag, halves * 2640 * 10 // feet, halves * 300 // miles)
        for tag, feet, miles in zip(
            ("fast", "normal", "slow"), (400, 300, 200), (4, 3, 2), strict=True
        )
    ]


def staging(arm):
    require(arm in ARMS, "invalid setup")
    paid = (
        2
        if arm == "second-use"
        else int(arm in ("bond", "both", "expired", "early-fast"))
    )
    early = travel("fork")
    require(travel("near")[1][2] == WALK, "changed travel")
    since = (
        early[0 if arm == "early-fast" else 1][2]
        if arm in ("expired", "early-fast")
        else WALK
    )
    duration = max(0, HOUR - since) if paid else 0
    return Counter(paid=paid, actions=paid, remaining=MAX - paid, duration=duration)


@contextmanager
def activate(slot, arm, log):
    initial = MIND.play
    end = MIND.record_loss
    enters = MIND.entry_effects
    heals = MIND.heal
    cast = MIND.cast
    burn = MIND.damage
    active = arm in ("cauterize", "both", "second-use")

    def start(g):
        h = g.party[slot]
        require(
            h.level("Druid") == 13 and h.awake and h.card.school == "Wildfire",
            "wrong subject",
        )
        g.fires = staging(arm)
        log.append(g.fires)
        g.sparks = []
        g.saw = set()
        g.initial_tick = g.tick
        return initial(g)

    def in_force(g):
        return (
            0 < g.tick - g.initial_tick <= g.fires["duration"]
            and not g.party[slot].life.dead
            and not g.fires["summonEnd"]
        )

    def spell(g, p, name, *args, **kw):
        price = cast(g, p, name, *args, **kw)
        if p.i == slot and price > 0 and name == "Fireball":
            g.fires["fire"] += 1
            require(not in_force(g), "extend single damage roll")
        return price

    def boost(g, p, q, amount, name):
        if p.i != slot or name not in ("word", "touch", "heal", "mass"):
            return heals(g, p, q, amount, name)
        if name == "heal":
            g.fires["flat"] += 1
            return heals(g, p, q, amount, name)
        require(name in ("word", "touch"), "need shared roll")
        before = q.hp
        extra = g.roll("enhanced-bond/" + name, 8) if in_force(g) else 0
        if extra:
            g.fires["valid"] += 1
            g.fires["clock"] = max(g.fires["clock"], g.tick - g.initial_tick)
        before_cap = min(q.life.maximum, before + max(1, amount))
        heals(g, p, q, amount + extra, name)
        g.fires.update(
            heals=1,
            extra=extra,
            actual=max(0, q.hp - before_cap),
            wakes=int(not before and q.hp > 0),
        )

    def observe(g, p):
        owner = g.party[slot]
        if p.i == slot and p.life.dead:
            if g.fires["duration"]:
                g.fires["summonEnd"] = 1
            return
        if (
            arm not in ("trace", "cauterize", "both", "second-use")
            or not p.life.dead
            or p.i in g.saw
        ):
            return
        g.saw.add(p.i)
        if (
            p.size > 0
            and p.active
            and p.vanish is None
            and owner.awake
            and g.dist(owner, p) <= 30
            and g.sight_at(owner.pos, 1, p.pos, p.size, 30)
        ):
            g.fires["fallen"] += 1
            g.sparks.append((g.tick, frozenset(p.tiles)))

    def death(g, p, *a, **kw):
        v = burn(g, p, *a, **kw)
        if p.life.dead:
            observe(g, p)
        return v

    def record(g):
        end(g)
        for p in g.party:
            if p.life.dead:
                observe(g, p)

    def step(g, p, n, previous=None):
        enters(g, p, n, previous)
        if previous is None or not p.hp or not g.sparks:
            return
        owner = g.party[slot]
        if not owner.awake or not g.sight(owner, p):
            return
        from strength.adventure.fort_map import cells

        for seed in tuple(g.sparks):
            age, cells_now = seed
            # A fresh entry, not remaining in a square or sliding within
            # one Large body's footprint. The tenth round is excluded.
            if (
                g.tick - age >= 10
                or cells_now.isdisjoint(p.tiles)
                or not cells_now.isdisjoint(cells(previous, p.size))
            ):
                continue
            g.fires["entries"] += 1
            if not active or not owner.react or g.fires["trigger"] >= 5:
                continue
            if p.card and p.life.maximum - p.hp < 10:
                continue
            g.sparks.remove(seed)
            owner.react = False
            g.fires["trigger"] += 1
            value = g.total("cauterize/" + str(p.i), 2, 10) + owner.card.stats[4]
            was = p.hp
            if p.card:
                g.heal(owner, p, value, "cauterize")
                g.fires.update(healing=1, flameHeal=p.hp - was)
            else:
                g.damage(p, value, "cauterize", "fire")
                g.fires.update(burn=1, flameDamage=was - p.hp)
            break

    with (
        patch.object(MIND, "play", start),
        patch.object(MIND, "heal", boost),
        patch.object(MIND, "cast", spell),
        patch.object(MIND, "record_loss", record),
        patch.object(MIND, "damage", death),
        patch.object(MIND, "entry_effects", step),
    ):
        yield


def attempt(j, ix, cfg):
    item = prior.probe.draws()[j]
    seed = item[0]
    slot = item[1].index(0)
    rows = []
    for h in range(len(cfg[0][ix][1])):
        for arm in ARMS:
            log = []
            with activate(slot, arm, log):
                row = prior.probe.attempt((j, ix, h, False, "base"), cfg)
            require(len(log) == 2, "unpaired board")
            rows.append(
                [h, arm, [[x[k] for k in COLUMNS] for x in log], row[3], row[4]]
            )
    return [seed, slot, rows]


def setup(src):
    sources()
    stock, cfg = prior.supply.deck(src)
    ix = next(j for j, (k, _) in enumerate(cfg[0]) if k[0] == DRUID)
    return digest(stock), cfg, ix


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    work = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=1800,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(work, n):
        if x.exitcode or x.error or x.timed_out:
            errors.append([x.key, x.stderr.decode()[-721:]])
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        stamp, cfg, ix = setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode([stamp, ix, attempt(j, ix, cfg)]))
