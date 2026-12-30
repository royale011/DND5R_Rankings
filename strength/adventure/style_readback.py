"""Check each fresh opening against the declared roster and both paid styles."""

import json
import lzma
from collections import Counter, defaultdict
from itertools import product

from strength.adventure import ability_outcomes as study
from strength.adventure import ability_summary
from strength.adventure import longsword_results as bow
from strength.adventure import spear_results as melee
from strength.adventure import style_trials as run
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest

TAPE = "rotations.jsonl.xz"
BATCHES = ("a", "b", "all")
RANGE = ability_summary.REPEATS
ROLES = run.STYLES
LOCATIONS = study.AREAS
CLASSES = run.CLASSES


def resolve(style, name, block, slot, people):
    _, z, paths, logs, history, seals = block
    modes = run.assignment_entry.outcomes(paths)
    run.assignment_entry.check(seals, modes)
    if style == "front" and name in CLASSES[:2]:
        with run.patch.object(
            study.paired, "validate_modes", run.assignment_entry.outcomes
        ):
            return melee.party(
                "enabled" if name == "viking" else "parent", slot, block[1:5], people
            )
    if style == "reserve" or name in CLASSES[:2]:
        if style == "reserve":
            require(
                name == "off" and not logs and all(t[2] is None for t in history),
                "altered control",
            )
        else:
            require(
                style == "archer" and bool(history) == ("station" in logs),
                "invalid deployment",
            )
            list(bow.events("short", logs))
            if history:
                require(history[0][2] == logs["station"], "moved fighter")
                for _, _, entry in history:
                    list(
                        bow.events("short", {"trail": {}, "den": {}, "station": entry})
                    )
        _, scored, seen = study.episodes(
            "reserve", "off", z, {}, slot, [[h, t, None] for h, t, _ in history]
        )
    else:
        opt = study.rules.CARDS[name][2][-1]
        _, scored, seen = study.episodes(name, opt, z, logs, slot, history)
    results = {}
    for n in RANGE:
        row = study.field(scored, n)
        row["active"] = ability_summary.check_sites(seen, "road", n)["firedStart"]
        results["road", n] = row
    for stage, obs, who in zip(LOCATIONS[1:], modes, people, strict=True):
        row = study.colossus(obs, who)
        row["active"] = ability_summary.check_sites(seen, stage, 1)["firedStart"]
        results[stage, 1] = row
    return results


def records(case, raw, labels, alternate=False):
    seed, slot, teams = raw
    wanted = [("reserve", "off"), *product(ROLES, CLASSES)]
    require(
        seed == case[0]
        and slot == case[1].index(0)
        and [(t[0], t[1]) for t in teams] == wanted,
        "lost team or changed opening",
    )
    costs = {}
    profiles = {}
    prior = None
    for style, name, i, gear, trials in teams:
        require(
            labels[i] == (run.NAMES[name] if name != "off" else "Ref")
            and gear[0] >= 0
            and costs.setdefault(style, gear) == gear
            and [x[0] for x in trials] == list(study.GRIDS),
            "wrong assignment",
        )
        if style == "archer" and name == "fighter":
            prior = trials
        if style == "archer" and name == "viking":
            require(
                all(a[:-1] == b[:-1] for a, b in zip(prior, trials, strict=True)),
                "ability without an eligible weapon",
            )
        for block in trials:
            grid = block[0]
            title = "archers" if alternate and style == "archer" else "rotations"
            people = study.exit_confirm.identities(
                title, seed, slot, style, name, grid, block[2]
            )
            for (task, n), result in resolve(style, name, block, slot, people).items():
                require(
                    result["selfSafe"]
                    + result["friends"]
                    + result["open"]
                    + result["dead"]
                    == 4 * n
                    and 0
                    <= result["lower"]
                    <= result["upper"]
                    <= (12 * n if task == "road" else 1),
                    "unverified endpoint",
                )
                profiles[style, name, grid, task, n] = result
                if name not in ("off", "fighter") and not result["active"]:
                    require(
                        result == profiles[style, "fighter", grid, task, n],
                        "different outcomes without activation",
                    )
    require(
        costs["front"][1] - costs["archer"][1] == 8322
        and costs["front"][2:] == costs["archer"][2:],
        "cost mismatch",
    )
    return profiles


def identities():
    with lzma.open(study.PRIOR[1]) as f:
        result = {}
        for i, _, label, _, _ in json.loads(next(f)):
            require(result.setdefault(i, label) == label, "multiple labels")
        return result


def paired_runs(raw, *, alternate=False):
    starts = run.cases()
    labels = identities()
    totals = defaultdict(Counter)
    for_sample = defaultdict(Counter)
    teams = {}
    for j, (case, row) in enumerate(zip(starts, raw, strict=True)):
        batch = BATCHES[int(j >= 286)]
        team = case[2]
        panel = records(case, row, labels, alternate)
        for (style, tag, g, loc, n), value in panel.items():
            for b in (batch, "all"):
                totals[g, b, style, tag, loc, n].update(value)
            if n == (study.N if loc == "road" else 1) and style != "reserve":
                for_sample[team, g, style, tag, loc].update(value)
        teams[team] = teams.get(team, 0) + 1
    require(
        len(teams) == 286 and set(teams.values()) == {2},
        "incomplete rotation",
    )
    keys = {
        k: digest(starts[v])
        for k, v in zip(
            BATCHES, (slice(0, 286), slice(286, None), slice(None)), strict=True
        )
    }
    return totals, for_sample, keys


def read(folder):
    with lzma.open(folder / TAPE) as f:
        return paired_runs(map(json.loads, f))
