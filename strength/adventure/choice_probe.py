"""Two previously unused pairs of panels. A change in play style is not another vote.

Keep all other choices intact. Test whether the same amount of background
evidence survives a change of grouping, and separately swap a single
ordinary Wizard preparation. Nothing in the intervention alters a default.
"""

import json
import sys
from collections import Counter
from pathlib import Path

from . import choice_catalog as source
from . import choice_continue as follow
from . import choice_people as teams
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

PANELS = (967003, 967013, 967031, 967049)
MAIN = "Synaptic Static"
FOIL = "Web"


def cases():
    t = teams.trial.base.trials
    rows = []
    for b in PANELS:
        for j, trio in enumerate(t.cycle.sequence(b)):
            if j % 24 == 0:
                seats = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"unseen/{j}")
            rows.append((b * 10000 + j, seats[j % 24], trio))
    return rows


def substitutions(*, missile=False):
    proof = source.wizard_growth.select_base(source.inputs.produce("Wizard", 13), 0, 0)
    out = {}
    for k in source.careers():
        if k[0] != "Wizard":
            continue
        q = source.request(k, 13)
        if missile:
            if k[1] == "pressure":
                old = q["growth"][0]
                require("Sleep|XPHB" in old and "Sleep" not in q["prepared"], "different book")
                old[old.index("Sleep|XPHB")] = "Magic Missile|XPHB"
            remove, add = ("Magic Missile", FOIL) if k[1] == "damage" else (FOIL, "Magic Missile")
        elif k[1] == "damage":
            remove, add = MAIN, FOIL
        else:
            require(q["growth"][10][1] == "Globe of Invulnerability|XPHB", "position already used")
            q["growth"][10][1] = MAIN + "|XPHB"
            remove, add = FOIL, MAIN
        require(remove in q["prepared"] and add not in q["prepared"], "unpriced exchange")
        q["prepared"] = sorted(set(q["prepared"]) - {remove} | {add})
        r = proof(**q)
        out["/".join(k)] = {
            "request": q,
            "profile": r["sourcePacket"]["profile"],
            "proof": r["sourcePacketSha256"],
        }
    return out


def one(case, choices, options, panels, cost):
    team, hero = teams.crew(case, options)
    seed = case[0]
    out = []
    for name, body in choices.items():
        team[hero] = body
        for m, paths in sorted(panels.items()):
            game = follow.Remainder(tuple(team), cost, m, seed, paths, hero, "ordinary")
            ready = game.enter()
            before = game.steps["mouth"]
            activation = Counter()
            if before and not ready:
                game.restart(activation)
            row = follow.full.finish(game)
            receipt = dict(zip(follow.full.METRICS, row, strict=True))
            hand = game.party[hero]
            spells = Counter(k for k, n in hand.used)
            require(not spells[MAIN] or MAIN in hand.available, "unowned effect")
            out.append(
                [
                    name,
                    m,
                    before,
                    ready,
                    activation["resumeFour"],
                    activation["shortHanded"],
                    receipt["delivered"],
                    receipt["returned"],
                    receipt["crossed"],
                    receipt["dead"],
                    spells[MAIN],
                    spells["Magic Missile"],
                    spells[FOIL],
                    spells["Disintegrate"],
                ]
            )
    return seed, out


def work(args):
    *folders, health, books, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    choices, options, _, cost = teams.load(folders, health, books)
    panels, _ = follow.full.verify_geometry()
    data = json.loads(out.with_suffix(".json").read_bytes())
    for name, record in data.items():
        choices[name + "/test"] = teams.rebuild(choices[name], record["profile"])
    rows = [one(c, choices, options, panels, cost) for c in cases()[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        missile = sys.argv[1] == "--missile"
        path = Path(sys.argv[-2]).with_suffix(".json")
        require(
            not path.exists() and not path.resolve().is_relative_to(source.ROOT.resolve()), "temporary path"
        )
        data = substitutions(missile=missile)
        path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True))
        print(digest(data), flush=True)
        dispatch("choice_probe", sys.argv[2 if missile else 1 : -1], int(sys.argv[-1]))
