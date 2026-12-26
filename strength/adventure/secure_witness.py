"""Selected paired replays. Coverage comes from all rows, not the examples."""

from . import secure_cases as trial
from . import secure_portal as ev
from .chain_catalog import require
from .relay_station import resume
from .roles_loadout import Member, choose
from .secure_people import Status


def shelter(game, crew, hero, seed, panel, depart, policy):
    class Example(ev.Retreat):
        plan = ev.PLANS[policy]

        def player_turn(self, p):
            if p.i < 4 and p.awake:
                self.note("start", p.i, p.pos, p.hp, list(p.slots))
            super().player_turn(p)

        def proposal(self, p):
            before = len(p.used)
            result = super().proposal(p)
            if result:
                source, ids = result
                self.note(
                    "leave",
                    source,
                    ids,
                    p.pos,
                    p.used[before:],
                    [(q.i, q.hp, q.pos, q.life.dead) for q in self.party[:4]],
                )
            return result

        def counter(self, p, key):
            status = super().counter(p, key)
            if key in ("evacuate", "read-scroll"):
                self.note("response", key, status)
            return status

    try:
        data, f = resume(game, crew, hero, seed, panel, depart, controller=Example, trace=True)
        outcome = f.finished
        safe, slots = ev.frame(f, game)
        joined = data["joined"]
    except ev.Travelled as trip:
        f = trip.args[0]
        outcome = f.landing()
        safe, slots = ev.frame(f, game, outcome == "home")
        joined = 0
    return {
        "state": safe.labels(),
        "joined": joined,
        "slots": slots,
        "stop": outcome,
        "owner": f.owner_scroll,
        "atEnd": [[p.i, p.hp, p.life.stable, p.life.dead, list(p.slots)] for p in f.party[:4]],
        "used": [p.used for p in f.party[:4]],
        "trace": [x for x in f.log if x[2] in ("leave", "response", "relief", "audience", "stable-awake")],
        "travel": {
            "slot": f.logbook["slot"],
            "spentScroll": f.logbook["spentScroll"],
            "interrupted": f.logbook["interrupted"],
            **f.logbook,
        },
    }


def receipts(all_rows, cards, cost, maps):
    jobs = {k[0]: opts for k, opts in trial.base.pick(cards, "compare") if k[0] in trial.CANDIDATES}
    options = trial.base.trials.teams.choices(cards)
    found = set()
    for (seed, order, trio), (s, rows) in zip(sorted(trial.base.independent()), all_rows, strict=True):
        require(s == seed, "order")
        hero = order.index(0)
        for name, mode, variants in rows:
            if mode not in maps:
                continue
            z = {k: dict(zip(trial.COLUMNS, v, strict=True)) for k, v in variants.items()}
            for tag in ("both", "keepBoth", "first"):
                base = "keepStay" if tag.startswith("keep") else "stay"
                delta = z[tag]["joined"] - z[base]["joined"]
                label = None
                if tag == "both" and delta and mode == "square":
                    label = "square-change"
                elif z[tag]["switched"] and (seed == 8592110112 and name == trial.SUB[0]):
                    label = "shield"
                elif tag == "first" and delta < 0 and (mode, tag) not in found:
                    label = "early"
                if label is None:
                    continue
                found.add((mode, tag))
                stream = trial.base.Stream(seed)
                crew = tuple(
                    stream.hand(options[trio[ix - 1]] if ix else jobs[name], i) for i, ix in enumerate(order)
                )
                forms = [""] * 4
                forms[hero] = choose(name, crew[hero])
                game, d = trial.path(
                    crew,
                    forms,
                    hero,
                    seed,
                    mode,
                    maps[mode],
                    cost,
                    trial.Reserve if tag.startswith("keep") else Member,
                )
                result = {
                    "case": label,
                    "identity": name,
                    "mode": mode,
                    "seed": seed,
                    "seat": hero,
                    "roster": [p.name for p in game.team],
                }
                for key in (base, tag, *(("quiet",) if tag == "both" else ())):
                    r = shelter(game, crew, hero, seed, maps[mode], d, key)
                    ref = Status.reconcile(15, z[key]["safe"], z[key]["dead"])
                    require(
                        (r["state"], r["joined"], r["slots"])
                        == (ref.labels(), z[key]["joined"], z[key]["slots"]),
                        "unreplayable cast",
                    )
                    result[key] = r
                yield result
