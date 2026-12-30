"""Coverage screen only. Each thirteen-level route takes the same 286 trios per batch."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import relay_profile as ledger
from . import relay_trials as study
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .landro_return import Stream, weights
from .relay_rescue import Rescue
from .station_trials import dispatch
from .validation import digest

METRICS = (
    "trail",
    "allWalk",
    "continued",
    "four",
    "partial",
    "court",
    "roof",
    "joined",
    "partialJoined",
    "heroDied",
    "fighterDead",
    "casualties",
    "deployed",
    "patrolLoss",
    "departed",
    "roadSlots",
    "careSlots",
    "slots",
    "prayer",
    "Revivify",
    "Raise Dead",
    "atRisk",
    "trailWindow",
    "window",
    "escape",
    "watch",
    "handoff",
    "atClearDead",
)
BINARY = ("trail", "continued", "court", "roof", "joined", "fighterDead")
STATS = ("heroHd", "heroPact", "late", "slotDebit", "slotRefund")


def jobs(cards):
    return sorted(
        ((k[:3], weights(v)) for k, v in cards.items()), key=lambda row: (row[0][1] != "replacement", row[0])
    )


def wave(crew, i, seed, mode, panel, catalogue):
    game = Rescue(crew, seed, mode, panel)
    for j, card in enumerate(crew):
        game.party[j] = ledger.Adventurer(j, game.party[j].pos, card, catalogue[ledger.key(card)])
    game.team = game.party[:4]
    game.play()
    row, branch = study.settle(game, study.BASE, i)
    row, f = study.transfer(row, branch, crew, i, seed, panel, study.BASE)
    player = f.party[i] if f else branch.team[i]
    row["heroHd"] = len(player.profile.dice)
    row["heroPact"] = player.profile.pact
    row["slotDebit"] = len(player.used)
    row["slotRefund"] = len(player.refilled)
    row["late"] = row["joined"] and row["atRisk"]
    return row


def unique(card, info):
    # Keep every costed property and ability, including the skill sheet.
    # Only the label of a PC subclass is not a combat action. Verify the
    # Guard and Guide special case and never use the label as an estimate.
    require(card.school not in ("Guard", "Guide"), "helper included in PC census")
    return card._replace(school=""), info


def evaluate(seed, order, trio, choices, maps, ids, catalogue, totals):
    stream = Stream(seed)
    fixed = [stream.hand(choices[trio[n - 1]], j) if n else None for j, n in enumerate(order)]
    seat = order.index(0)
    cache = {}
    refs = {}
    b = seed // 10000
    for key, options in ids:
        h = stream.hand(options, seat)
        fixed[seat] = h
        tag = unique(h, catalogue[ledger.key(h)])
        if tag not in cache:
            states = {}
            for mode, panel in maps.items():
                try:
                    states[mode] = wave(tuple(fixed), seat, seed, mode, panel, catalogue)
                except Exception as e:
                    raise ValueError((seed, key, trio, seat, mode)) from e
            cache[tag] = states
        if key[1] == "replacement":
            refs = cache[tag]
        require(bool(refs), "missing reserve")
        for m, r in cache[tag].items():
            amount = totals[key, m, b]
            amount["n"] += 1
            for name in METRICS + STATS:
                amount[name] += r[name]
            for name in BINARY:
                amount[name + "Up"] += int(r[name] > refs[m][name])
                amount[name + "Down"] += int(r[name] < refs[m][name])
                amount[name + "Bits"] |= int(r[name]) << (seed % 10000)
    return len(cache)


def work(args):
    *paths, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = load(paths, SIGNATURE)
    choices = study.teams.choices(cards)
    ids = jobs(cards)
    catalogue = ledger.catalogue(health, cards)
    maps, _ = study.day.fields()
    totals = {(k, m, b): Counter() for k, _ in ids for m in maps for b in study.FRESH}
    samples = []
    for seed, order, trio in list(study.schedule("fresh"))[i::n]:
        amount = evaluate(seed, order, trio, choices, maps, ids, catalogue, totals)
        samples.append([seed, amount])
    data = [[i, samples, [[k, m, b, dict(v)] for (k, m, b), v in totals.items() if v]]]
    (out / f"{i}.json").write_text(json.dumps(data), encoding="utf8")


def merged(data):
    out = {}
    groups = {}
    for _, samples, rows in data:
        for seed, n in samples:
            require(seed not in groups, "repeated encounter")
            groups[seed] = n
        for k, m, b, fields in rows:
            slot = out.setdefault((tuple(k), m, b), Counter())
            for name, v in fields.items():
                if name.endswith("Bits"):
                    require(not (slot[name] & v), "rerolled seed")
                    slot[name] |= v
                else:
                    slot[name] += v
    tree = sorted((k, m, b, dict(v)) for (k, m, b), v in out.items())
    require(
        set(groups) == {j[0] for j in study.schedule("fresh")} and all(1 < k <= 548 for k in groups.values()),
        "missing games",
    )
    return tree, sorted(groups.items())


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_all", sys.argv[1:-1], int(sys.argv[-1]))
        folder = Path(sys.argv[-2])
        rows, count = merged(json.loads((folder / "sums.json").read_bytes()))
        (folder / "whole.json").write_text(json.dumps([rows, count], separators=(",", ":")), encoding="utf8")
        print(len(rows), digest([rows, count]))
