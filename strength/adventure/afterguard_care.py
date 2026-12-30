"""An alternative on the identical post-treatment field. Spend a held resource, or keep waiting."""

import json
import sys
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import afterguard_cases as cases
from . import afterguard_combat as combat
from . import afterguard_finish as finish
from . import afterguard_path as path
from . import afterguard_trace as trace
from .chain_catalog import require
from .roles_loadout import uses
from .station_trials import dispatch
from .timely_review import identity
from .validation import digest


def select(merged, dest):
    require(not dest.exists() and not dest.resolve().is_relative_to(ROOT), "external only")
    dest.mkdir()
    todo = defaultdict(list)
    for s, j, m, *_, r in json.loads((merged / "sums.json").read_bytes()):
        if r.get("rest") and r.get("gate") in ("joined", "no-speaker"):
            todo[s].append([j, m, r, None])
    for s, v in todo.items():
        (dest / f"{s}.json").write_text(json.dumps(v))
    print("post-combat", sum(map(len, todo.values())), flush=True)


def options(g, p):
    if not p.awake or not p.can_move:
        return
    boss = g.party[g.boss]
    route = path.route(g, p, boss.pos)
    if not route:
        return
    # Everyone can lower a weapon out of combat. Allow a separate round
    # for a free hand and a fresh action; no movement outside the fort.
    if p.stock["lay"]:
        yield 0, "lay", 0, route
    if uses(p, "Mercy") and p.stock["focus"]:
        yield 1, "hands", 0, route
    if g.goods.bottles[p.i]:
        yield 2, "potion", 0, route
    if p.silenced or p.rage:
        return
    if p.aid.heal is not None and p.stock["slotless"]:
        yield 3, "initiate", 0, route
    for name, level in (("Healing Word", 1), ("Cure Wounds", 1), ("Heal", 6)):
        if name not in p.available or (name == "Healing Word" and p.aid.heal is None):
            continue
        if name == "Cure Wounds" and len(p.card.training) != 1:
            continue
        rank = next((i + 1 for i, x in enumerate(p.slots) if x and i >= level - 1), None)
        if rank:
            yield 3 + rank, name, rank, route


def spend(g, p, q, source, rank):
    require(g.sight(p, q, 5) and q.life.stable and p.awake, "unreachable casualty")
    g.tick += 1
    g.owner = p.i
    p.main = p.bonus = True
    p.spent = False
    if source == "potion":
        count = sum(g.goods.bottles)
        require(g.potion(p, q) and count == sum(g.goods.bottles) + 1, "unpaid potion")
    else:
        if source in ("lay", "hands", "initiate"):
            p.debit({"lay": "lay", "hands": "focus", "initiate": "slotless"}[source])
        else:
            require(p.pay(source, 6 if source == "Heal" else 1) == rank, "no spell slot")
        if source in ("Healing Word", "initiate"):
            amount = g.total("aftercare/word", 2 * max(rank, 1), 4) + p.aid.heal
        elif source == "Cure Wounds":
            amount = g.total("aftercare/touch", 2 * rank, 8) + p.card.dc - 13
        elif source == "Heal":
            amount = 70 + 10 * (rank - 6)
        elif source == "hands":
            amount = g.roll("aftercare/hands", 10) + p.card.stats[4]
        else:
            amount = 1
        g.heal(p, q, amount, source)
        if source in ("Healing Word", "initiate", "lay"):
            p.bonus = False
        else:
            p.main = False
    require(q.hp > 0 and not q.life.stable, "failed first aid")
    p.check()
    return q.hp


def fits(g, i, route, deadline):
    # Use today's positions and only the people already awake. Do not
    # inspect a future wake, a die, the resulting award or alternative loot.
    if deadline is None:
        return True
    if g.tick + route.turns + 3 > deadline:
        return False
    projected = deepcopy(g)
    path.go(projected, projected.party[i], route)
    projected.tick += 2
    holder = projected.party[projected.courier]
    if not holder.awake:
        pick = path.first(projected, projected.party[:4], holder.pos)
        if not pick:
            return False
        p, leg = pick
        path.go(projected, p, leg)
        projected.tick += 1
    else:
        p = holder
    last = path.route(projected, p, projected.party[projected.boss].pos)
    return last is not None and projected.tick + last.turns + 1 <= deadline


def proof(state, events, alarm=None, deadline=None):
    boss = state.party[state.boss]
    if not boss.life.stable:
        return None
    start = state.tick
    stop = events[state.boss][2]
    require(not state.room.gate.blocked and not boss.life.dead, "need a different route")
    first = False
    alert = start if alarm is None else max(start, alarm)
    for t in sorted({start, alert, *[due for i, (_, _, due) in events.items() if i < 4]}):
        if t >= stop or (deadline is not None and t >= deadline):
            break
        state.tick = t
        for i, (_, _, at) in events.items():
            if i < 4 and at == t:
                state.party[i].life.heal(1)
        if not any(p.awake for p in state.party[:4]):
            continue
        if t == start:
            first = True
        if t < alert:
            continue
        choices = [
            (cost, route.turns, p.i, spell, rank, route)
            for p in state.party[:4]
            for cost, spell, rank, route in options(state, p)
        ]
        choices = [x for x in sorted(choices) if fits(state, x[2], x[-1], deadline)]
        if not choices:
            continue
        _, _, i, spell, rank, route = min(choices)
        p = state.party[i]
        path.go(state, p, route)
        state.tick += 1
        # Do not pay if the patient has already come round.
        if state.tick + 1 >= stop:
            state.tick = max(stop, state.tick)
            boss.life.heal(1)
            spell, i, health, rank, used = "natural", -1, 0, 0, -1
        else:
            health = spend(state, p, boss, spell, rank)
            used = state.tick
        for j, (_, _, due) in events.items():
            if j < 4 and t < due <= state.tick:
                state.party[j].life.heal(1)
        actor, _, end, paid = finish.deliver(state)
        require(paid and actor in range(4), "lost post-treatment handoff")
        return [int(first), spell, i, rank, health, used, actor, end]
    return [int(first), "wait", -1, 0, 0, -1, -1, -1]


def probe(args, key, expected):
    save = []
    original = trace.before_wait

    def capture(z):
        g, events = original(z)
        if g.soldiers[0].stable:
            save.append((deepcopy(g), events))
        return g, events

    with patch.object(trace, "before_wait", capture):
        r, _ = combat.replay(args, key[1] in cases.trial.more.PACKAGES)
    require(r == expected, "wrong post-treatment state")
    if not save:
        return None
    g, events = save[0]
    clear = trace.cleared_at(g)
    out = []
    for h, lead in [(0, 0), *((h, k) for h in range(1, 5) for k in (0, 10, 20))]:
        deadline = clear + 600 * h if h else None
        alarm = deadline - lead if lead else None
        out.append([h, lead, proof(deepcopy(g), events, alarm, deadline)])
    return out


def part(argv):
    *files, selection, out = map(Path, argv[:-2])
    i, n = map(int, argv[-2:])
    results = []
    for key, tag, inputs, (r, _) in cases.available(files, selection, i, n):
        try:
            info = probe(inputs, key, r)
        except Exception as exc:
            raise ValueError((key, tag)) from exc
        results.append([key[0], tag, key[2], info])
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")))


def report(source, tables):
    rows = json.loads((source / "sums.json").read_bytes())
    pending = {
        (r["seed"], r["identity"], r["variant"], r["mode"]): r
        for r in tables["events"]
        if r["plan"] == "actual" and r["waited"] and r["condition"] in ("joined", "no-speaker")
    }
    for s, k, m, proof in rows:
        r = pending.pop((s, k[0], k[2], m))
        require(bool(proof) == any(x[0] == r["nor"] for x in json.loads(r["timeline"])), "wrong patient list")
        for h, lead, episode in proof or []:
            fields = dict(
                zip(
                    ("awakeFirst", "resource", "medic", "rank", "hp", "cast", "speaker", "handed"),
                    episode,
                    strict=True,
                )
            )
            require(
                fields["cast"] < 0
                or (
                    fields["handed"] > fields["cast"] >= (r["clear"] + 600 * h - lead if lead else r["clear"])
                    and fields["hp"] > 0
                ),
                "failed care timing",
            )
            tables["care"].append(
                {
                    "seed": s,
                    **identity(k),
                    "mode": m,
                    "clear": r["clear"],
                    "without": r["finish"],
                    "hours": h,
                    "lead": lead,
                    **fields,
                }
            )
    require(not pending, "omitted wait")
    return digest(rows)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        *inputs, merged, workspace = map(Path, sys.argv[1:-1])
        select(merged, workspace / "care-cases")
        dispatch(
            "afterguard_care",
            [*map(str, inputs), str(workspace / "care-cases"), str(workspace / "care")],
            int(sys.argv[-1]),
        )
