"""Exercise physical L13 loadouts on the same road. Do not use the encounter as a ranked day."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure import expedition_road as previous
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import arsenal_cards as book
else:
    import arsenal_cards as book

FIELD = previous.FIELD
pilot = previous.prior.probe
KEYS = (
    "initial",
    "used",
    "melee",
    "range",
    "loaded",
    "extraDenied",
    "ranOut",
    "offTurn",
    "noBlade",
    "after",
    "piercing",
    "held",
    "spent",
)


def allowed(name, turn, seen):
    return name != "Light Crossbow" or turn not in seen


@contextmanager
def enter(actor, slot, out):
    begin = FIELD.play
    take = FIELD.weapon
    attack = FIELD.attack
    react = FIELD.opportunity
    casting = FIELD.cast
    stamp = None
    thrown = actor.far.name == "Dagger"
    caster = bool(actor.spells or actor.kit.apply().hand.spells)
    initial = 6 if thrown else 40
    single = actor.far.name == "Light Crossbow"
    readied = False
    seen = set()

    def start(g):
        nonlocal stamp, readied
        stamp = Counter(initial=initial)
        out.append(stamp)
        readied = thrown and not caster
        seen.clear()
        p = g.party[slot]
        require(
            p.card == actor
            and p.stock["ammo"] == (1 if thrown else 20)
            and p.ac == actor.kit.apply().hand.armor,
            "different physical opening",
        )
        p.stock["ammo"] = initial
        try:
            return begin(g)
        finally:
            stamp["after"] = p.stock["ammo"]
            stamp["held"] = int(readied)
            require(
                stamp["after"] >= 0
                and initial - stamp["after"] == stamp["range"] == stamp["used"]
                and stamp["loaded"] == len(seen)
                and stamp["piercing"] == stamp["range"] + stamp["melee"],
                "unpaid action",
            )

    def opening(g, p, q):
        if p.i == slot and not readied:
            stamp["noBlade"] += 1
            return
        return react(g, p, q)

    def spend(g, p, *a, **kw):
        if p.i == slot:
            require(not readied or not caster, "spell without a free hand")
            stamp["spent"] += 1
        return casting(g, p, *a, **kw)

    def draw(g, p, q, tool, key, *, reaction=False):
        nonlocal readied
        if p.i != slot:
            return take(g, p, q, tool, key, reaction=reaction)
        melee = tool.limit == 5
        require(
            (melee and tool == actor.close or not melee and tool == actor.far)
            and (not reaction or melee and readied),
            "unavailable tool",
        )
        reachable = g.dist(p, q) <= tool.limit and g.sight(p, q, tool.limit)
        if not reachable:
            return take(g, p, q, tool, key, reaction=reaction)
        if reaction:
            stamp["offTurn"] += 1
        else:
            require(
                g.owner == slot and key.startswith("attack/"),
                "unexpected weapon action " + str(key),
            )
        if not melee:
            if not p.stock["ammo"]:
                return False
            # These cards have neither an extra Attack action nor a feat
            # removing Loading. A second melee attack remains legal.
            if not allowed(tool.name, g.tick, seen):
                stamp["extraDenied"] += 1
                return False
            if single:
                seen.add(g.tick)
                stamp["loaded"] += 1
            # A bow is held with one hand when idle. Before firing, put
            # away the blade. Draw thrown weapons as part of their attacks.
            readied = False
        elif not reaction:
            readied = True
        before = p.stock["ammo"]
        result = take(g, p, q, tool, key, reaction=reaction)
        require(before - p.stock["ammo"] == int(not melee), "wrong weapon debit")
        stamp["used"] += int(not melee)
        stamp["ranOut"] += int(not melee and not p.stock["ammo"])
        stamp["melee" if melee else "range"] += 1
        # Casters reserve their free object interaction for stowing after
        # a close attack. No automatic blade reaction or second free draw.
        if caster:
            readied = False
        return result

    def strike(g, p, q, key, hit, n, die, flat, kind, **kw):
        if p.i == slot and kw.get("tool") in (actor.far, actor.close):
            tool = kw["tool"]
            require(
                (hit, n, die, flat) == (tool.hit, tool.count, tool.faces, tool.flat)
                and kind == "slashing",
                "other attack",
            )
            kind = "piercing"
            stamp["piercing"] += 1
        return attack(g, p, q, key, hit, n, die, flat, kind, **kw)

    with (
        patch.object(FIELD, "play", start),
        patch.object(FIELD, "weapon", draw),
        patch.object(FIELD, "attack", strike),
        patch.object(FIELD, "opportunity", opening),
        patch.object(FIELD, "cast", spend),
    ):
        yield


def act(config, j):
    seed, seats, _ = pilot.draws()[j]
    slot = seats.index(0)
    rows = []
    for ix, (key, hands) in enumerate(config["issued"][0]):
        pick = pilot.choice(hands, seed, slot)
        for arm in book.STYLES:
            full = config[arm]
            second, deck = full[0][ix]
            require(
                second == key and pilot.choice(deck, seed, slot) == pick,
                "changed selection",
            )
            who = deck[pick][0]
            observed = []
            with enter(who, slot, observed):
                try:
                    z = pilot.attempt((j, ix, pick, False, "base"), full)
                except Exception as exc:
                    raise ValueError((seed, key, pick, arm, str(exc))) from exc
            require(len(observed) == 2 and z[1:3] == [seed, slot], "missing condition")
            rows.append(
                [ix, pick, arm, [[v[k] for k in KEYS] for v in observed], z[3], z[4]]
            )
    return [seed, slot, rows]


def signature():
    return {
        p.name: sha(p.read_bytes())
        for p in map(
            Path,
            (
                __file__,
                book.__file__,
                pilot.__file__,
                book.old.__file__,
                previous.__file__,
            ),
        )
    }


def dispatch(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir(exist_ok=True)
    stamp = out / "inputs.txt"
    token = encode(signature())
    if not stamp.exists():
        require(not list(out.glob("*.json")), "unsigned")
        stamp.write_bytes(token)
    require(stamp.read_bytes() == token, "changed script")
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=3600,
        )
        for i in range(n)
    ]
    errors = []
    for result in run_jobs(jobs, n):
        if result.exitcode or result.error or result.timed_out:
            errors.append([result.key, result.stderr.decode()[-1082:]])
            if len(errors) == 1:
                print(errors[0], flush=True)
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "incomplete panel")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        dispatch(src, out, n)
    else:
        raw, cfg = book.config(src)
        pin = digest(raw)
        for j in range(int(sys.argv[4]), 572, n):
            f = out / f"{j}.json"
            if f.exists():
                stamp, done = json.loads(f.read_bytes())
                require(
                    stamp == pin
                    and done[0] == pilot.draws()[j][0]
                    and len(done[2]) == 66,
                    "invalid checkpoint",
                )
                continue
            tmp = f.with_suffix(".temp")
            tmp.write_bytes(encode([pin, act(cfg, j)]))
            tmp.replace(f)
